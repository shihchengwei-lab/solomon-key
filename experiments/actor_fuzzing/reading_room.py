"""Public development workflow: two seats, three readers, no real services."""

import json

SEEDS = (389, 457, 509)
EVENTS = "ABCabc"
ACTORS = {event: event.upper() for event in EVENTS}
ACTIONS = {event: ("sit" if event.isupper() else "leave") for event in EVENTS}
START = ("", "")
WITNESS = "ABaC"
OWNERSHIP_FAULT = "departure-clears-other-seat"


def step(seats, event):
    actor = ACTORS[event]
    if ACTIONS[event] == "sit":
        if actor in seats or "" not in seats:
            return seats
        i = seats.index("")
        return seats[:i] + (actor,) + seats[i + 1:]
    if actor not in seats:
        return seats
    i = seats.index(actor)
    return seats[:i] + ("",) + seats[i + 1:]


def machine(transition):
    states, names, edges, observe = [START], {START: "s0"}, {}, {}
    for seats in states:
        label = names[seats]
        observe[label] = json.dumps(seats, separators=(",", ":"))
        edges[label] = {}
        for event in EVENTS:
            nxt = transition(seats, event)
            if nxt not in names:
                names[nxt] = f"s{len(states)}"
                states.append(nxt)
            edges[label][event] = names[nxt]
    return {"start": "s0", "edges": edges, "observe": observe}


def rename(model):
    return {
        "start": "r" + model["start"],
        "observe": {"r" + key: value for key, value in model["observe"].items()},
        "edges": {"r" + key: {e: "r" + nxt for e, nxt in row.items()}
                  for key, row in model["edges"].items()},
    }


def fixtures():
    ref = machine(step)
    example = {"alphabet": EVENTS, "model": ref, "actors": ACTORS, "actions": ACTIONS}
    faults = [
        (OWNERSHIP_FAULT, ("A", "B"), "a", ("A", "")),
        ("opposite-seat-on-arrival", ("", ""), "B", ("", "B")),
        ("duplicate-arrival-fills-second-seat", ("C", ""), "C", ("C", "C")),
    ]
    panel = [{"id": "renamed-correct", "family": None, "model": rename(ref)}]
    for family, context, event, wrong in faults:
        def variant(seats, action, context=context, event=event, wrong=wrong):
            return wrong if (seats, action) == (context, event) else step(seats, action)
        panel.append({"id": family, "family": family, "model": machine(variant)})
    return {"reading-room": example}, {"reading-room": panel}
