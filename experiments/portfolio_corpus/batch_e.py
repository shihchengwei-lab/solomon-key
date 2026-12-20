"""Five deterministic, benign reductions of portfolio cases (not upstream tests)."""
from collections import Counter
from fractions import Fraction
from heapq import heapify, heappop
from struct import pack, unpack


def frac(total, count):
    if not count:
        return None
    value = Fraction(total, count)
    return [value.numerator, value.denominator]


def avg_ref(x):
    samples = [v for chunk in x["chunks"] for v in chunk if v is not None]
    return frac(sum(samples), len(samples))


def avg_impl(x, narrow=False):
    total = count = 0
    for chunk in x["chunks"]:
        present = [v for v in chunk if v is not None]
        total += sum(present)
        count += len(present)
        if narrow:
            total = ((total + 128) % 256) - 128
    return frac(total, count)


def page_ref(x):
    flat = [key for chunk in x["keys"] for key in chunk]
    eligible = [k for k in sorted(set(flat)) if flat.count(k) == x["having"]]
    return eligible[x["offset"]:x["offset"] + x["limit"]]


def page_impl(x, pretrim=False):
    merged = Counter()
    for chunk in x["keys"]:
        merged.update(chunk)
    ordered = sorted(merged)
    if pretrim:
        ordered = ordered[:x["trim"]]
    ordered = [k for k in ordered if merged[k] == x["having"]]
    return ordered[x["offset"]:x["offset"] + x["limit"]]


def binary32(value):
    return unpack("!f", pack("!f", value))[0]


def upsert_ref(x):
    # Incoming values in this fixture are already representable as binary32.
    changed = Fraction(x["incoming"]) != Fraction(x["stored"])
    return {"updates": int(changed), "value": x["incoming"] if changed else x["stored"]}


def upsert_impl(x, narrow=False):
    incoming = binary32(x["incoming"])
    comparison = binary32(x["stored"]) if narrow else x["stored"]
    if comparison == incoming:
        return {"updates": 0, "value": x["stored"]}
    return {"updates": 1, "value": incoming}


def priority(row):
    return (row[1], row[2], row[3]) # priority, partition, observed time


def evict_ref(x):
    remaining = sum(row[4] for row in x["rows"])
    degraded = []
    for region, _, _, _, cost in sorted(x["rows"], key=lambda r: (*priority(r), r[0])):
        if remaining <= x["cap"]:
            break
        remaining -= cost
        degraded.append(region)
    return {"remaining": remaining, "degraded": sorted(degraded)}


def evict_impl(x, collapse=False):
    heap = [(*priority(row), row[0], row[4]) for row in x["rows"]]
    total = sum(e[-1] for e in heap)
    if collapse:
        heap = list({e[:3]: e for e in heap}.values())
    heapify(heap)
    degraded = []
    while total > x["cap"] and heap:
        _, _, _, region, cost = heappop(heap)
        total -= cost
        degraded.append(region)
    return {"remaining": total, "degraded": sorted(degraded)}


def memo_ref(x):
    if x["effect"] == "write" and x["accepted"]:
        return None
    return x["cached"]


def memo_impl(x, by_membership=False):
    cache = {"slot": x["cached"]}
    changes_value = x["command"] not in {"lookup"} if by_membership else x["effect"] == "write"
    if changes_value and x["accepted"]:
        cache.pop("slot", None)
    return cache.get("slot")


CASES = {
    131: dict(title="Apache DataFusion #27796", source="https://github.com/apache/datafusion/pull/27796",
              axis="intermediate_precision",
              behavior="A representable average stays correct when the running or merged sum exceeds the output width.",
              inputs=[{"chunks": [[80], [80]]}, {"chunks": [[-100], [-100, None]]},
                      {"chunks": [[40], [10, None]]}, {"chunks": [[None], []]},
                      {"chunks": [[72, 73], []]}],
              reference=avg_ref, correct=avg_impl, changed=lambda x: avg_impl(x, narrow=True)),
    132: dict(title="Apache Pinot #20401", source="https://github.com/apache/pinot/pull/20401",
              axis="filter_then_paginate",
              behavior="Compute merged HAVING eligibility before candidate loss and pagination.",
              inputs=[{"keys": [["a", "b", "c"], ["a", "b", "d"]], "having": 1, "offset": 1, "limit": 1, "trim": 3},
                      {"keys": [["a", "b"], ["a", "b", "c", "d"]], "having": 1, "offset": 0, "limit": 2, "trim": 2},
                      {"keys": [["a", "b"], ["a", "b", "c", "d"]], "having": 1, "offset": 1, "limit": 1, "trim": 4},
                      {"keys": [["a", "b"], ["a", "b"]], "having": 2, "offset": 1, "limit": 1, "trim": 2}],
              reference=page_ref, correct=page_impl, changed=lambda x: page_impl(x, pretrim=True)),
    133: dict(title="PyIceberg #4551", source="https://github.com/apache/iceberg-python/pull/4551",
              axis="mixed_precision_equality",
              behavior="Name-aligned column comparison must not narrow the stored value and erase a real change.",
              inputs=[{"stored": 16777217.0, "incoming": 16777216.0},
                      {"stored": -16777217.0, "incoming": -16777216.0},
                      {"stored": 16777216.0, "incoming": 16777216.0},
                      {"stored": 36.25, "incoming": 36.5},
                      {"stored": 36.5, "incoming": 36.5}],
              reference=upsert_ref, correct=upsert_impl, changed=lambda x: upsert_impl(x, narrow=True)),
    136: dict(title="Apache IoTDB #19545", source="https://github.com/apache/iotdb/pull/19545",
              axis="ordering_key_identity",
              behavior="Tied eviction priority must not merge distinct recovered region entries.",
              inputs=[{"rows": [["east", 0, 7, 100, 3], ["west", 0, 7, 100, 3]], "cap": 2},
                      {"rows": [["west", 0, 7, 100, 3], ["east", 0, 7, 100, 3]], "cap": 4},
                      {"rows": [["east", 0, 7, 100, 3], ["west", 0, 7, 101, 3]], "cap": 2},
                      {"rows": [["east", 0, 7, 100, 3], ["west", 0, 7, 100, 3]], "cap": 6}],
              reference=evict_ref, correct=evict_impl, changed=lambda x: evict_impl(x, collapse=True)),
    137: dict(title="Apache Traffic Server #14267", source="https://github.com/apache/trafficserver/pull/14267",
              axis="declared_operation_effect",
              behavior="Read-only operations preserve a memo entry; successful mutations invalidate it.",
              inputs=[{"cached": 42, "command": "inspect_extra", "effect": "read", "accepted": True},
                      {"cached": 42, "command": "inspect_extra", "effect": "read", "accepted": False},
                      {"cached": 42, "command": "update", "effect": "write", "accepted": True},
                      {"cached": 42, "command": "lookup", "effect": "read", "accepted": True},
                      {"cached": 42, "command": "update", "effect": "write", "accepted": False}],
              reference=memo_ref, correct=memo_impl, changed=lambda x: memo_impl(x, by_membership=True)),
}

EXCLUDED = {
    134: "Security-sensitive authentication case",
    135: "Security-sensitive validation case",
    138: "Security-sensitive authorization/cache isolation case",
}
