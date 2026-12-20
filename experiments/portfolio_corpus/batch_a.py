"""Five standalone local reductions for portfolio rows 89–98."""
from collections import Counter
from datetime import date


def spec(title, repo, pr, axis, behavior, inputs, reference, correct, changed):
    return dict(title=title, source=f"https://github.com/{repo}/pull/{pr}", axis=axis,
                behavior=behavior, inputs=inputs, reference=reference, correct=correct, changed=changed)


NOTICE = "Interrupted by user"


def log_ref(x):
    # Reserve exactly one retained slot for a fresh diagnostic on stop.
    n = x["limit"] - int(x["stopped"])
    out = [["output", line] for line in x["lines"][:n]]
    if x["stopped"]:
        out.append(["notice", NOTICE])
    return out


def reduce_log(x, text_as_provenance=False):
    result = [["output", line] for line in x["lines"][:x["limit"]]]
    if not x["stopped"]:
        return result
    present = any(line[1] == NOTICE and (text_as_provenance or line[0] == "notice")
                  for line in result)
    if not present:
        result = result[:x["limit"]-1] + [["notice", NOTICE]]
    return result


def groups_ref(x):
    totals = Counter(x["rows"])
    top = max(totals, key=totals.__getitem__)
    others = len(x["rows"]) - totals[top]
    result = {"top": totals[top]}
    if others:
        result["others"] = others
    return result


def reduce_groups(x, nonnull_is_match=False):
    rows = x["rows"]
    top = max(dict.fromkeys(rows), key=rows.count)
    joined = ((k, 1 if k == top else x["unmatched"]) for k in rows)
    out = Counter()
    for k, marker in joined:
        match = marker is not None if nonnull_is_match else marker == 1
        out["top" if match and k == top else f"group:{k}" if match else "others"] += 1
    return dict(out)


def array_ref(x):
    index = x["source"] if x["prefer_column"] else x["alias"]
    return [x["alias"], x["values"][index]]


def resolve_array(x, ignore_compat=False):
    # Candidate's namespace walk returns the first binding named 'n'.
    priority = [x["source"], x["alias"]]
    if not (x["prefer_column"] or (ignore_compat and x["tentative"])):
        priority.reverse()
    return [x["alias"], x["values"][priority[0]]]


def scanner_ref(x):
    # This is the documented universal guarantee, not a predicted clock order.
    return {"waits_for_plan": {"plan": True, "sink_conversion": False, "end": True}[x["origin"]]}


def scanner_contract(x, blanket_error_claim=False):
    path = ["drain"]
    if x["origin"] != "sink_conversion":
        path.append("await_plan")
    if blanket_error_claim:
        path.append("await_plan")  # models the old documentation claim only
    path.append("return")
    return {"waits_for_plan": path.index("await_plan") < path.index("return") if "await_plan" in path else False}


def ts_ref(x):
    if x["operand"] is None:
        return {"value": x["clock"]}
    return {"value": (date.fromisoformat(x["operand"]) - date(1970, 1, 1)).days * 86400}


def restore_call(x, name_only=False):
    args = [] if x["operand"] is None else [x["operand"]]
    token = {"name": "timestamp", "args": args}
    functions = {0: lambda: x["clock"],
                 1: lambda day: (date.fromisoformat(day).toordinal() - date(1970, 1, 1).toordinal()) * 86400}
    registration = [(token["name"], n, functions[n]) for n in x["order"]]
    _, nargs, op = next((label, n, fn) for label, n, fn in registration
                         if label == token["name"] and (name_only or n == len(token["args"])))
    if nargs != len(token["args"]):
        return {"error": "arity"}
    return {"value": op(*token["args"])}


CASES = {
    89: spec("Kimi Code #6629", "moonshotai/kimi-code", 6629,
             "event-provenance", "Output that happens to match a stop notice does not substitute for the current notice.",
             [{"limit": 2, "lines": [NOTICE, "tail"], "stopped": True},
              {"limit": 3, "lines": ["ready", "finished"], "stopped": True},
              {"limit": 2, "lines": [NOTICE, "tail"], "stopped": False},
              {"limit": 1, "lines": [], "stopped": True}],
             log_ref, reduce_log, lambda x: reduce_log(x, text_as_provenance=True)),
    92: spec("Superset #47600", "apache/superset", 47600,
             "sentinel-representation", "Unmatched groups aggregate into Others whether the join default is null or zero.",
             [{"rows": list("AAABBC"), "unmatched": 0},
              {"rows": list("AAABBC"), "unmatched": None},
              {"rows": [None, None, "B"], "unmatched": 0},
              {"rows": ["A", "A"], "unmatched": 0}],
             groups_ref, reduce_groups, lambda x: reduce_groups(x, nonnull_is_match=True)),
    93: spec("Spark #61289", "apache/spark", 61289,
             "configuration-aware-resolution", "Tentative analysis honors configured precedence for a conflicting array index name.",
             [{"source": 0, "alias": 1, "values": [1, 2], "prefer_column": False, "tentative": True},
              {"source": 0, "alias": 1, "values": [1, 2], "prefer_column": True, "tentative": True},
              {"source": 0, "alias": 1, "values": [1, 2], "prefer_column": False, "tentative": False},
              {"source": 1, "alias": 1, "values": [1, 2], "prefer_column": False, "tentative": True}],
             array_ref, resolve_array, lambda x: resolve_array(x, ignore_compat=True)),
    95: spec("Arrow #55660", "apache/arrow", 55660,
             "guarantee-scope", "An in-plan error waits for completion; a post-sink conversion error is outside that guarantee.",
             [{"origin": origin} for origin in ("plan", "sink_conversion", "end")],
             scanner_ref, scanner_contract,
             lambda x: scanner_contract(x, blanket_error_claim=True)),
    97: spec("Flink #30080", "apache/flink", 30080,
             "roundtrip-operator-identity", "An operation restored from a plan uses the overload matching its serialized arguments.",
             [{"operand": "2020-01-01", "clock": 31, "order": [0, 1]},
              {"operand": None, "clock": 31, "order": [0, 1]},
              {"operand": "1969-12-31", "clock": 31, "order": [1, 0]},
              {"operand": None, "clock": 97, "order": [1, 0]}],
             ts_ref, restore_call, lambda x: restore_call(x, name_only=True)),
}
EXCLUDED = {}
