"""Reduced local behavioral fixtures; not upstream reproductions."""

EXCLUDED = {
    139: "Outside benign functional-replay scope.",
    140: "Outside benign functional-replay scope.",
    143: "Outside benign functional-replay scope.",
    145: "The author confirmed this mode combination is outside the defined contract.",
}

def clean_ref(x):
    if x["scan_generation"] != x["live_generation"]:
        return dict(x["rows"])
    return {key: value for key, value in x["rows"].items() if key not in x["missing"]}

def clean(x, generation_guard=True):
    rows = dict(x["rows"])
    if not generation_guard or x["scan_generation"] == x["live_generation"]:
        for key in x["missing"]:
            rows.pop(key, None)
    return rows

def wide_ref(x):
    if not x["depth"]:
        return []
    return [x["sample"] + x["bias"] if 0 <= i < x["extent"] else None
            for i in x["indices"]]

def wide(x, preserve=True):
    extent = x["extent"]
    if not preserve:
        extent = (extent + 2**31) % 2**32 - 2**31
    if x["depth"] == 0:
        return []
    out = []
    for i in x["indices"]:
        if i < 0 or i >= x["extent"]:
            out.append(None)
        elif i < extent:
            out.append(x["sample"] + x["bias"])
        else:
            out.append(0)
    return out

def replay_ref(x):
    return {
        "ready": x["terminal"] != "interrupted" or x["cursor"] >= x["target"],
        "cursor": x["cursor"],
    }

def replay(x, shared_terminal_check=True):
    ready = True
    if shared_terminal_check or x["format"] == "segmented":
        if x["terminal"] == "interrupted" and x["cursor"] < x["target"]:
            ready = False
    return {"ready": ready, "cursor": x["cursor"]}

def invert_ref(x):
    observed = []
    for v in x["rows"]:
        matches = [i for i, w in enumerate(x["labels"]) if w == v]
        if len(matches) != 1:
            return {"status": "ambiguous", "ids": []}
        observed.append(matches[0])
    return {"status": "ok", "ids": observed}

def invert(x, per_row=True):
    table = {}
    for i, value in enumerate(x["labels"]):
        table.setdefault(value, []).append(i)
    groups = [table.get(v, []) for v in x["rows"]]
    ids = [i for group in groups for i in group]
    if len(ids) != len(x["rows"]) or (per_row and any(len(g) != 1 for g in groups)):
        return {"status": "ambiguous", "ids": []}
    return {"status": "ok", "ids": ids}

CASES = {
    141: dict(
        title="Motion #1996: inventory generation at cleanup",
        source="https://github.com/Motion-Project/motion/pull/1996",
        axis="Identity across lifecycle generations",
        behavior="A cleanup result applies only to the inventory generation it read.",
        inputs=[
            dict(scan_generation=1, live_generation=2, rows={"7":"new","8":"old"}, missing=["7"]),
            dict(scan_generation=1, live_generation=1, rows={"7":"old","8":"keep"}, missing=["7"]),
            dict(scan_generation=1, live_generation=2, rows={"8":"keep"}, missing=["7"]),
            dict(scan_generation=3, live_generation=3, rows={"3":"keep"}, missing=[]),
        ],
        reference=clean_ref, correct=clean, changed=lambda x: clean(x, False),
    ),
    142: dict(
        title="TensorFlow #131042: wide symbolic extent",
        source="https://github.com/tensorflow/tensorflow/pull/131042",
        axis="Boundary and consumer reachability",
        behavior="A nonempty symbolic extent stays wide from producer to value-producing consumer.",
        inputs=[
            dict(extent=2**31,depth=1,indices=[0,2**31-1],sample=1,bias=1),
            dict(extent=2**31,depth=0,indices=[0],sample=1,bias=1),
            dict(extent=2**31-1,depth=1,indices=[0,2**31-2],sample=1,bias=1),
            dict(extent=4,depth=1,indices=[-1,0,3,4],sample=2,bias=3),
        ],
        reference=wide_ref, correct=wide, changed=lambda x: wide(x, False),
    ),
    144: dict(
        title="Pulsar #27864: completion versus interruption",
        source="https://github.com/apache/pulsar/pull/27864",
        axis="Terminal outcome before completion boundary",
        behavior="An interruption before the replay target cannot publish Ready, while normal exhaustion may.",
        inputs=[
            dict(format="single",terminal="interrupted",cursor=1,target=10),
            dict(format="segmented",terminal="interrupted",cursor=1,target=10),
            dict(format="single",terminal="exhausted",cursor=1,target=10),
            dict(format="single",terminal="interrupted",cursor=10,target=10),
        ],
        reference=replay_ref, correct=replay, changed=lambda x: replay(x, False),
    ),
    146: dict(
        title="Transformers #51852: uniqueness per position",
        source="https://github.com/huggingface/transformers/pull/51852",
        axis="Per-position cardinality versus aggregate",
        behavior="Every row must have exactly one match; aggregate cardinality does not prove this.",
        inputs=[
            dict(labels=["a","a","b"], rows=["missing","a"]),
            dict(labels=["a","b","c"], rows=["b","a"]),
            dict(labels=["a","b","c"], rows=["missing","a"]),
            dict(labels=["a","a","b"], rows=["a"]),
        ],
        reference=invert_ref, correct=invert, changed=lambda x: invert(x, False),
    ),
}
