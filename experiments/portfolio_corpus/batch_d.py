"""Portfolio rows 119-128. Pure local toy models, not upstream reproductions."""
from fractions import Fraction

CASES = {}
EXCLUDED = {}


def add(line, title, repo, pr, axis, behavior, vectors, correct, changed):
    inputs = [x for x, _ in vectors]

    def reference(x):
        for candidate, expected in vectors:
            if x == candidate:
                return expected
        raise ValueError("input outside frozen case vectors")

    CASES[line] = dict(title=title, source=f"https://github.com/{repo}/pull/{pr}",
                       axis=axis, behavior=behavior, inputs=inputs, reference=reference,
                       correct=correct, changed=changed)


def decimal_scale(x, narrow=False):
    combined = x["left"] + x["right"]
    if narrow:
        combined = (combined + 128) % 256 - 128
    d = combined - x["requested"]
    if d < 0:
        return "invalid scale"
    return x["product"] // 10**d


add(119, "Arrow Rust #12459", "apache/arrow-rs", 12459, "numeric validation",
    "Reject a target above the true product scale before applying a rounding shortcut.",
    [({"left": -80, "right": -80, "requested": -100, "product": 15}, "invalid scale"),
     ({"left": 2, "right": 1, "requested": 2, "product": 120}, 12),
     ({"left": 2, "right": 4, "requested": 2, "product": 1}, 0)],
    decimal_scale, lambda x: decimal_scale(x, True))


def order(x, forget=False):
    use_required_order = not (forget and x["strip"] and x["rewrite"])
    return sorted(x["keys"], key=lambda k: ((k is None) if use_required_order
                                           else (k is not None), k or 0))


add(120, "DataFusion #27772", "apache/datafusion", 27772, "optimizer boundary",
    "The final output honors the declared nulls-last order despite a late rewrite.",
    [({"keys": [None, 2, 1], "strip": True, "rewrite": True}, [1, 2, None]),
     ({"keys": [None, 2, 1], "strip": False, "rewrite": True}, [1, 2, None]),
     ({"keys": [2, 1], "strip": True, "rewrite": True}, [1, 2]),
     ({"keys": [None, 2, 1], "strip": True, "rewrite": False}, [1, 2, None])],
    order, lambda x: order(x, True))


def logical_not(x, forget=False):
    v = x["value"]
    search = v is not None and 0 <= v <= 100
    if v is None and forget and x["expand"]:
        search = None
    return None if search is None else not search


add(121, "Calcite #5435", "apache/calcite", 5435, "semantic rewrite",
    "An expansion under NOT preserves the inner search's null-as-false semantics.",
    [({"value": None, "expand": True}, True), ({"value": 0, "expand": True}, False),
     ({"value": 101, "expand": True}, True), ({"value": None, "expand": False}, True)],
    logical_not, lambda x: logical_not(x, True))


def variance(x, unstable=False):
    a, b = x["values"]
    if unstable:
        mean = float(a)
        b = float(b)
        delta = b - mean
        return delta * (b - (mean + delta/2)) / 2
    return float(Fraction(a - b) ** 2 / 4)


add(123, "Flink #30202", "apache/flink", 30202, "numerical stability",
    "The population variance of a pair does not change after a common translation.",
    [({"values": [9007199254740994, 9007199254740996]}, 1.0),
     ({"values": [1, 3]}, 1.0), ({"values": [4, 4]}, 0.0),
     ({"values": [0, 4]}, 4.0)],
    variance, lambda x: variance(x, True))


def project(x, lose_position=False):
    fields = x["fields"]
    if lose_position:
        return [fields[i][1] for i in range(len(x["project"]))]
    return [dict(fields)[name] for name in x["project"]]


add(124, "Spark #60984", "apache/spark", 60984, "stable identity",
    "Pruning nested positional fields preserves the original field selected.",
    [({"fields": [["first", 11], ["second", 22]], "project": ["second"]}, [22]),
     ({"fields": [["first", 11], ["second", 22]], "project": ["first"]}, [11]),
     ({"fields": [["first", 11], ["second", 22]], "project": ["first", "second"]}, [11, 22])],
    project, lambda x: project(x, True))


def view(x, trust_position=False):
    if trust_position:
        slot = x["columns"][x["ordinal"]]
        return slot[2] if slot[1] == x["name"] else "stale"
    found = [(column_id, value) for column_id, _, value in x["columns"] if column_id == x["bound"]]
    return found[0][1] if len(found) == 1 else "stale"


add(125, "Iceberg #19277", "apache/iceberg", 19277, "stable identity",
    "A stored view must return its originally bound field or report staleness.",
    [({"columns": [["left:a", "x", 10], ["left:b", "y", 30], ["right:b", "y", 20]],
       "ordinal": 1, "name": "y", "bound": "right:b"}, 20),
     ({"columns": [["left:a", "x", 10], ["right:b", "y", 20]],
       "ordinal": 1, "name": "y", "bound": "right:b"}, 20),
     ({"columns": [["left:a", "x", 10], ["left:b", "z", 30]],
       "ordinal": 1, "name": "y", "bound": "right:b"}, "stale")],
    view, lambda x: view(x, True))


def identifiers(x, use_last_leaf=False):
    fields = dict(x["fields"])
    field_id = next(i for i,p in fields.items() if p == x["bind"])
    parent, leaf = x["bind"].split(".")
    final_parent = x["parents"].get(parent, parent)
    final = {}
    for i, path in fields.items():
        p, l = path.split(".")
        final[i] = x["parents"].get(p,p) + "." + x["leaves"].get(path,l)
    if use_last_leaf:
        stale_slot = final_parent + "." + leaf
        field_id = next((i for i,p in final.items() if p == stale_slot), field_id)
    return {"id": field_id, "path": final[field_id]}


add(126, "Iceberg #19288", "apache/iceberg", 19288, "stable identity",
    "An identifier keeps its field ID through staged parent, leaf and sibling renames.",
    [({"fields": [[4, "s.id"], [5, "s.group"]], "bind": "s.id", "parents": {"s": "r"},
       "leaves": {"s.id": "old_id", "s.group": "id"}}, {"id": 4, "path": "r.old_id"}),
     ({"fields": [[4, "s.id"], [5, "s.group"]], "bind": "s.id", "parents": {"s": "r"},
       "leaves": {}}, {"id": 4, "path": "r.id"}),
     ({"fields": [[4, "s.id"], [5, "s.group"]], "bind": "s.group", "parents": {},
       "leaves": {}}, {"id": 5, "path": "s.group"})],
    identifiers, lambda x: identifiers(x, True))


def validate(x, skip_unknown=False):
    n = x["count"]
    inspect = n > 0 if skip_unknown else n != 0
    return "missing required value" if inspect and any(v is None for v in x["items"]) else list(x["items"])


add(127, "Iceberg Go #2782", "apache/iceberg-go", 2782, "unknown metadata",
    "An unknown null count requires checking the list elements, not accepting by default.",
    [({"count": -1, "items": [1, None]}, "missing required value"),
     ({"count": 1, "items": [None]}, "missing required value"),
     ({"count": -1, "items": [1, 2]}, [1, 2]),
     ({"count": 0, "items": [1]}, [1])],
    validate, lambda x: validate(x, True))


def reconstruct(x, forget=False):
    marker = 0 if forget and x["path"] == "copy" else x["marker"]
    return [v for ident, v in x["records"] if ident > marker]


add(128, "Prometheus #20685", "prometheus/prometheus", 20685, "persistence parity",
    "Toy compaction cutoff has the same effect when both copies are reconstructed.",
    [({"marker": 3, "records": [[1, "old"], [4, "live"]], "path": "copy"}, ["live"]),
     ({"marker": 3, "records": [[1, "old"], [4, "live"]], "path": "original"}, ["live"]),
     ({"marker": 0, "records": [[1, "a"], [4, "b"]], "path": "copy"}, ["a", "b"])],
    reconstruct, lambda x: reconstruct(x, True))
