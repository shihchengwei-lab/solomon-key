"""Benign behavioral reductions for portfolio rows 102–108."""
import re
from functools import partial


def delayed_reference(x):
    """Backlog clear removes old backlog only; preserving and arrival commute."""
    return sorted(set(x["preserve"] + [a[1] for a in x["actions"] if a[0] == "add"]))


def delayed(x, faulty=False):
    active, waiting, clearing = set(x["preserve"]), set(), False
    for action, *args in x["actions"]:
        if action == "begin":
            clearing = True
            waiting.update(x["preserve"])
        elif action == "add":
            (waiting if clearing and not faulty else active).add(args[0])
            if clearing and faulty:
                active.update(waiting)
                waiting.clear()
        elif action == "end":
            active.clear()
            active.update(waiting)
            waiting.clear()
            clearing = False
    return sorted(active)


def delayed_input(actions):
    return dict(preserve=["p"], actions=actions)


def span(x, faulty=False):
    text, wanted = x["text"], x["invalid"]
    out, cursor, marker = [], 0, None
    for match in re.finditer(r":[a-z]+", text):
        out.append(text[cursor:match.start()])
        if match[0] == wanted:
            marker = [match.start(), match.end()]
        out.append(x["values"].get(match[0], match[0]))
        cursor = match.end()
    expanded = "".join(out) + text[cursor:]
    shown = expanded if faulty and not x["context"] else text
    return dict(source=shown, span=marker)


def span_reference(x):
    start = x["text"].index(x["invalid"])
    return dict(source=x["text"], span=[start, start + len(x["invalid"])])


def span_input(first, second, context):
    return dict(text="repeat :first then :last", invalid=":last", context=context,
                values={":first": first, ":last": second})


def display(value, short):
    canonical = f"{value:06d}"
    return canonical[:-3] if short and canonical.endswith("000") else canonical


def scan_reference(x):
    return [i for i, value in enumerate(x["rows"]) if display(value, x["short"]) == x["query"]]


def indexed(x, faulty=False):
    use_index = faulty or not x["short"]
    candidates = (i for i, value in enumerate(x["rows"])
                  if not use_index or display(value, False) == x["query"])
    return [i for i in candidates if display(x["rows"][i], x["short"]) == x["query"]]


def numbered_reference(x):
    return [[i, i if x["drop_pending"] else x["physical"][i]] for i in x["keep"]]


def numbered(x, faulty=False):
    physical_visible = not x["drop_pending"]
    optimizer_thinks_visible = faulty or physical_visible
    rows = list(enumerate(x["physical"]))
    if optimizer_thinks_visible:
        rows = [(i, n) for i, n in rows if i in x["keep"]]
    evaluated = [[i, v if physical_visible else position] for position, (i, v) in enumerate(rows)]
    return [[i, n] for i, n in evaluated if i in x["keep"]]


def reasons_reference(x):
    permitted = set()
    for tag, configured in x["handlers"].items():
        options = [True] if configured == "required" else [True, False]
        for present in options:
            permitted.add("handled" if present else "fallback" if x["fallback"] else "parent")
    if x["tag"] not in x["handlers"] or x["handlers"][x["tag"]] != "required":
        observed = "handled" if x["supplied"] else "fallback" if x["fallback"] else "parent"
    else:
        observed = "handled"
    return dict(declared=sorted(permitted), observed=observed)


def reasons(x, faulty=False):
    modes = x["handlers"]
    channels = {"handled"} if modes else set()
    if any(mode == "optional" for mode in modes.values()) and not faulty:
        channels.add("fallback" if x["fallback"] else "parent")
    if x["fallback"]:  # exhaustive inputs here all have at least one optional when a fallback exists
        channels.add("fallback")
    present = modes.get(x["tag"]) == "required" or x["supplied"]
    return dict(declared=sorted(channels),
                observed="handled" if present else "fallback" if x["fallback"] else "parent")


def reason_input(mode, supplied, fallback=False):
    return dict(handlers={"rate": "required", "capacity": mode}, tag="capacity",
                supplied=supplied, fallback=fallback)


def card(title, repo, number, axis, behavior, inputs, reference, implementation):
    return dict(title=title, source=f"https://github.com/{repo}/pull/{number}", axis=axis,
                behavior=behavior, inputs=inputs, reference=reference,
                correct=implementation, changed=partial(implementation, faulty=True))


CASES = {
    102: card("Pulsar #27666", "apache/pulsar", 27666, "async maintenance ordering",
              "Backlog clear preserves delayed work arriving in its in-flight interval.",
              [delayed_input([["begin"], ["add", "q"], ["end"]]),
               delayed_input([["begin"], ["end"], ["add", "q"]]),
               delayed_input([["begin"], ["end"]]),
               delayed_input([["begin"], ["add", "r"], ["add", "s"], ["end"]])],
              delayed_reference, delayed),
    103: card("Spark #60724", "apache/spark", 60724, "diagnostic coordinates",
              "Render whole offending marker in source coordinates, including multiline expansions.",
              [span_input("A\nB", "bad", False), span_input("A\nB", "bad", True),
               span_input(":first", ":last", False), span_input("short", "bad", True)],
              span_reference, span),
    104: card("ClickHouse #133245", "ClickHouse/ClickHouse", 133245, "representation differential",
              "Indexed and full-scan results agree despite alternate display formatting.",
              [dict(rows=[123000, 126000], short=True, query="123"),
               dict(rows=[123000, 126000], short=False, query="123000"),
               dict(rows=[12, 126000], short=True, query="000012"),
               dict(rows=[123000, 126000], short=True, query="126")],
              scan_reference, indexed),
    105: card("ClickHouse #133120", "ClickHouse/ClickHouse", 133120, "logical/physical schema",
              "A pending logical drop leaves row-number-before-filter semantics intact.",
              [dict(physical=[40, 41, 42], keep=[1, 2], drop_pending=True),
               dict(physical=[40, 41, 42], keep=[1, 2], drop_pending=False),
               dict(physical=[99, 98], keep=[0, 1], drop_pending=True),
               dict(physical=[2, 3, 4, 5], keep=[0, 2], drop_pending=True)],
              numbered_reference, numbered),
    108: card("Effect #10802", "Effect-TS/effect", 10802, "declared vs runtime outcomes",
              "A missing optional reason handler may leave the parent error unhandled.",
              [reason_input("optional", False), reason_input("required", True),
               reason_input("optional", False, fallback=True), reason_input("optional", True)],
              reasons_reference, reasons),
}

EXCLUDED = {107: "DuckDB left out of this study to respect the project's contribution boundary."}


if __name__ == "__main__":
    import json
    for line, entry in CASES.items():
        json.dumps(entry["inputs"])
        p, q, r = (entry[k] for k in ("reference", "correct", "changed"))
        equal = [r(x) == p(x) for x in entry["inputs"]]
        assert all(q(x) == p(x) for x in entry["inputs"]), (line, "correct")
        assert any(equal) and not all(equal), (line, equal)
        print(line, "inputs", len(equal), "changed distinguished", sum(not v for v in equal))
