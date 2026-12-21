"""Bounded opt-in planner. The sealed machine rules, not the model, judge the code."""
from collections import deque
from copy import deepcopy

VERSION = 1
DEFAULT_DEPTH = 40
DEFAULT_EXTRA_OPS = 64
MAX_DEPTH = 64
MAX_EXTRA_OPS = 256
MAX_STATES = 4096
MAX_ACTIONS = 64


def bounds(max_steps, extra_ops):
    if type(max_steps) is not int or not 1 <= max_steps <= MAX_DEPTH:
        raise ValueError(f"--max-steps must be between 1 and {MAX_DEPTH}")
    if type(extra_ops) is not int or not 1 <= extra_ops <= MAX_EXTRA_OPS:
        raise ValueError(f"--extra-ops must be between 1 and {MAX_EXTRA_OPS}")


def _atoms(model, state, action):
    guards = model["guards"](state, deepcopy(action))
    if not isinstance(guards, dict) or not all(
        isinstance(k, str) and k and type(v) is bool for k, v in guards.items()
    ):
        raise ValueError("DEEP_MODEL guards must return {name: bool}")
    return guards


def _next(model, state, action, guards):
    other = model["step"](state, deepcopy(action))
    hash(other)
    if not all(guards.values()) and other != state:
        raise ValueError("a denied action must leave the model state unchanged")
    return other


def _closure(model, state, actions, slots):
    """Take at most two admitted, state-changing post-acceptance operations."""
    queue = [(state, (), frozenset())]
    best = ((), frozenset())
    for current, suffix, kinds in queue:
        if len(suffix) >= min(2, slots):
            continue
        for i, action in enumerate(actions):
            guards = _atoms(model, current, action)
            if not all(guards.values()):
                continue
            other = _next(model, current, action, guards)
            if other == current:
                continue
            new_suffix = suffix + (i,)
            new_kinds = kinds | {action[0]}
            key = (-len(new_kinds), len(new_suffix), new_suffix)
            if key < (-len(best[1]), len(best[0]), best[0]):
                best = (new_suffix, new_kinds)
            queue.append((other, new_suffix, new_kinds))
    return best[0]


def plan(model, pool, *, max_steps, extra_ops):
    """Return shortest isolated guards above the normal horizon and up to two routes."""
    bounds(max_steps, extra_ops)
    required = {"version", "init", "start", "actions", "guards", "step"}
    if not isinstance(model, dict) or not required <= model.keys() or type(model["version"]) is not int or model["version"] != VERSION:
        raise ValueError("missing or unsupported DEEP_MODEL version 1")
    for name in ("guards", "step"):
        if not callable(model[name]):
            raise ValueError(f"DEEP_MODEL {name} must be callable")
    if model["init"] not in pool["init"]:
        raise ValueError("DEEP_MODEL init is not in the machine input pool")
    actions = model["actions"]
    if not isinstance(actions, (tuple, list)) or not 1 <= len(actions) <= MAX_ACTIONS:
        raise ValueError(f"DEEP_MODEL requires between 1 and {MAX_ACTIONS} actions")
    checked = []
    for action in actions:
        if not isinstance(action, (tuple, list)) or len(action) != 2:
            raise ValueError("DEEP_MODEL action must be (command, args)")
        name, args = action
        if not isinstance(name, str) or not isinstance(args, dict) or args not in pool["commands"].get(name, ()):
            raise ValueError(f"DEEP_MODEL action is not in the machine input pool: {name!r}")
        item = (name, deepcopy(args))
        if item not in checked:
            checked.append(item)
    actions = checked
    normal_steps = pool["max_steps"]
    if max_steps <= normal_steps:
        raise ValueError("deep --max-steps must exceed the contract's normal MAX_STEPS")

    initial = model["start"]
    queue = deque([(initial, ())])
    seen = {initial}
    first = {}
    shapes = {}
    truncated = False
    while queue:
        state, path = queue.popleft()
        for i, action in enumerate(actions):
            guards = _atoms(model, state, action)
            names = frozenset(guards)
            if shapes.setdefault(i, names) != names:
                raise ValueError("guard names must be stable for each concrete action")
            other = _next(model, state, action, guards)
            attempted = path + (i,)
            if other not in seen:
                if len(attempted) < max_steps:
                    if len(seen) >= MAX_STATES:
                        raise ValueError(f"DEEP_MODEL exceeded {MAX_STATES} reachable states")
                    seen.add(other)
                    queue.append((other, attempted))
                else:
                    truncated = True
            failed = [k for k, value in guards.items() if not value]
            if len(failed) == 1:
                first.setdefault((i, failed[0], "deny"), (attempted, other))
            elif not failed:
                for name in sorted(guards):
                    first.setdefault((i, name, "allow"), (attempted, other))

    def row(key, item):
        i, guard, outcome = key
        path, after = item
        name, args = actions[i]
        family = {"command": name, "args": args, "guard": guard, "outcome": outcome, "minimum_steps": len(path)}
        return family, path, after

    late = [row(k, v) for k, v in first.items() if len(v[0]) > normal_steps]
    deny = sorted((x for x in late if x[0]["outcome"] == "deny"), key=lambda x: (-len(x[1]), x[1], x[0]["guard"]))
    allow = sorted((x for x in late if x[0]["outcome"] == "allow"), key=lambda x: (len(x[1]), x[1], x[0]["guard"]))
    chosen = deny[:1] + allow[:1]
    mandatory = sum(len(path) for _, path, _ in chosen)
    report = {"status": "no-targets", "model_version": VERSION, "states": len(seen),
              "normal_steps": normal_steps, "max_steps": max_steps, "extra_ops_budget": extra_ops,
              "frontier_truncated": truncated, "late_targets": [f for f, _, _ in late],
              "minimum_selected_ops": mandatory, "extra_ops": 0, "plans": []}
    if not chosen:
        return report
    if mandatory > extra_ops:
        report["status"] = "budget-exhausted"
        return report
    left = extra_ops - mandatory
    for family, path, after in chosen:
        if family["outcome"] == "allow":
            suffix = _closure(model, after, actions, min(left, max_steps - len(path)))
            path += suffix
            left -= len(suffix)
        report["plans"].append({"target": family, "input":
                                {"init": deepcopy(model["init"]), "ops": [deepcopy(actions[i]) for i in path]}})
    report["extra_ops"] = sum(len(p["input"]["ops"]) for p in report["plans"])
    report["status"] = "planned"
    return report
