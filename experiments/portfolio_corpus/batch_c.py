"""Six small functional reductions from portfolio rows 109–118.

No upstream code, services, malformed network inputs, or OS resources.
"""
from functools import partial


def packet(title, source, axis, behavior, examples, simulate):
    """Keep explicit example expectations apart from both implementations."""
    inputs = [x for x, _ in examples]

    def reference(x):
        return next(expected for case, expected in examples if case == x)

    return dict(title=title, source=source, axis=axis, behavior=behavior,
                inputs=inputs, reference=reference,
                correct=partial(simulate, changed=False),
                changed=partial(simulate, changed=True))


def scanner(x, changed):
    workers, directory, cleaning = set(), True, False
    for event, value in x["events"]:
        if event == "start":
            workers.add(value)
        elif event == "close":
            cleaning = True
        elif event == "interrupt" and cleaning and changed:
            directory, cleaning = False, False
        elif event == "finish" and value in workers:
            workers.remove(value)
            directory = True
        if cleaning and not workers:
            directory, cleaning = False, False
    return {"staging_exists": directory, "active": sorted(workers)}


def fluss(events, exists, active=()):
    return {"events": events}, {"staging_exists": exists, "active": list(active)}


def parquet(x, changed):
    record = {k: v for k, v in x["record"].items() if k in x["project"]}
    needed = x["read_fields"]
    for key, fallback in needed.items():
        if key not in record and fallback == "required":
            if changed and x["legacy"] and len(record) == 1:
                return {"status": "invalid_wrapper"}
            return {"status": "ok", "rows": None}
        if key not in record:
            record[key] = fallback
    return {"status": "ok", "rows": [{k: record[k] for k in needed}]}


def projection(record, project, fields, legacy, outcome):
    return {"record": record, "project": project, "read_fields": fields, "legacy": legacy}, outcome


def replay(x, changed):
    boundary = x["retry_snapshot_end"] if changed else x["initial_snapshot_end"]
    return [row["pos"] for row in x["retained"]
            if row["pos"] > x["delivered_through"]
            and (row["pos"] > boundary or row["time"] >= x["started_at"])]


def watcher(old, new, done, retained, sent):
    return {"initial_snapshot_end": old, "retry_snapshot_end": new,
            "delivered_through": done, "started_at": 10,
            "retained": [{"pos": pos, "time": time} for pos, time in retained]}, sent


def tika(x, changed):
    out = ""
    artifact_had_space = False
    for kind, value in x["chunks"]:
        if kind == "artifact":
            artifact_had_space = " " in value
            continue
        # Markup mode can separate a literal trailing space into its own chunk.
        if out.endswith(" ") and value.startswith(" "):
            value = value.lstrip(" ")
        if changed and artifact_had_space and not x["scripts"] and out.endswith(" "):
            out += " "
        artifact_had_space = False
        if kind == "script" and x["scripts"]:
            out += value.rstrip(" ")
            if value.endswith(" "):
                out += " "
        else:
            out += value
    return out


def table(x, changed):
    query = dict(x["query"])
    expected = x["catalog"]
    written = list(query.values()) if changed else [query[k] for k in expected]
    return dict(zip(expected, written))


def mapping(catalog, query, values):
    return {"catalog": catalog, "query": query}, values


def reset(x, changed):
    repair_pending = True
    snapshot = list(x["snapshot"])
    wal = list(x["wal"])
    for fail_snapshot in x["opens"]:
        if not repair_pending:
            continue
        if changed:
            wal, repair_pending = [], False
        if fail_snapshot:
            continue
        snapshot, wal, repair_pending = [], [], False
    return {"samples": None if x["opens"][-1] else snapshot + wal}


CASES = {
    109: packet(
        "Apache Fluss #5289", "https://github.com/apache/fluss/pull/5289",
        "interrupted resource drain", "Cancelled download staging stays absent after every worker finishes.",
        [fluss([["start", "a"], ["close", ""], ["interrupt", ""], ["finish", "a"]], False),
         fluss([["start", "a"], ["finish", "a"], ["close", ""]], False),
         fluss([["start", "a"], ["close", ""]], True, ["a"]),
         fluss([["start", "a"], ["start", "b"], ["close", ""], ["interrupt", ""],
                ["finish", "b"], ["finish", "a"]], False)], scanner),
    110: packet(
        "Apache Parquet Java #3971", "https://github.com/apache/parquet-java/pull/3971",
        "projection context", "Legacy list element classification preserves read-schema defaults and null results.",
        [projection({"x": 1, "y": 2}, ["x"], {"x": "required", "y": "required"}, True,
                    {"status": "ok", "rows": None}),
         projection({"x": 1, "y": 2}, ["x"], {"x": "required", "y": 7}, True,
                    {"status": "ok", "rows": [{"x": 1, "y": 7}]}),
         projection({"x": 1, "y": 2}, ["x"], {"x": "required"}, True,
                    {"status": "ok", "rows": [{"x": 1}]}),
         projection({"x": 1, "y": 2}, ["x", "y"], {"x": "required", "y": "required"}, True,
                    {"status": "ok", "rows": [{"x": 1, "y": 2}]})], parquet),
    111: packet(
        "Prometheus #20561", "https://github.com/prometheus/prometheus/pull/20561",
        "checkpoint identity", "A retry preserves the original read boundary for retained, unread live samples.",
        [watcher(2, 4, 2, [(3, 4), (4, 20)], [3, 4]),
         watcher(2, 4, 3, [(3, 4), (4, 20)], [4]),
         watcher(2, 2, 2, [(3, 4)], [3]),
         watcher(4, 4, 2, [(3, 4), (4, 20)], [4])], replay),
    113: packet(
        "Apache Tika #3654", "https://github.com/apache/tika/pull/3654",
        "representation invariance", "Script markup changes structure but not neighboring extracted text.",
        [({"chunks": [["text", "Article "], ["script", "1 "], ["artifact", "x y"],
                      ["text", "B"]], "scripts": False}, "Article 1 B"),
         ({"chunks": [["text", "Article "], ["script", "1 "], ["artifact", "x y"],
                      ["text", "B"]], "scripts": True}, "Article 1 B"),
         ({"chunks": [["text", "Article "], ["script", "1 "], ["artifact", "12"],
                      ["text", "B"]], "scripts": False}, "Article 1 B"),
         ({"chunks": [["text", "Article "], ["script", "1"], ["text", " B"]],
           "scripts": True}, "Article 1 B")], tika),
    114: packet(
        "Apache Flink #30075", "https://github.com/apache/flink/pull/30075",
        "stable field identity", "A refresh row's values are aligned to catalog names, not to query positions.",
        [mapping(["b", "x", "y", "a"], [["x", 202], ["b", 203], ["y", 9], ["a", 101]],
                 {"b": 203, "x": 202, "y": 9, "a": 101}),
         mapping(["a", "b"], [["a", 1], ["b", 2]], {"a": 1, "b": 2}),
         mapping(["b", "a"], [["a", 8], ["b", 8]], {"a": 8, "b": 8}),
         mapping(["a", "x", "b"], [["x", 2], ["b", 3], ["a", 1]], {"a": 1, "x": 2, "b": 3})],
        table),
    115: packet(
        "Prometheus #20597", "https://github.com/prometheus/prometheus/pull/20597",
        "interrupted reset", "Retrying an interrupted reset cannot make retired snapshot-only samples visible.",
        [({"snapshot": ["stale"], "wal": [], "opens": [True, False]}, {"samples": []}),
         ({"snapshot": ["stale"], "wal": [], "opens": [False]}, {"samples": []}),
         ({"snapshot": [], "wal": ["old"], "opens": [True, False]}, {"samples": []}),
         ({"snapshot": ["stale"], "wal": ["old"], "opens": [True]}, {"samples": None})],
        reset),
}

EXCLUDED = {112: "Security-sensitive availability report; excluded from functional replay."}
