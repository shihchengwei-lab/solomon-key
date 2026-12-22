"""What the function-input generator is told about a contract's inputs.

A contract describes its inputs once, as Hypothesis strategies in INPUTS. The generator wants a plain
description instead: types, bounds, sizes. This module reads that description out of INPUTS, so the
contract stays the only place the inputs are defined.

Only strategies with an exact plain description are read. Anything else (map, builds, sampled_from,
an open-ended range) raises NotDerivable with the field and the reason; the caller then skips the
generator and says why. A contract whose INPUTS cannot be read may declare INPUT_SCHEMA and
INPUT_VALID itself.

Every generated record must satisfy the returned check before it is used, so a filter in INPUTS is
honoured and the generator never tests an input the contract does not allow.

This reads Hypothesis's own strategy objects, which are not a public interface. Unrecognised objects
raise NotDerivable, so a Hypothesis release that renames them turns the generator off; it cannot
make it produce inputs outside the contract.
"""

MAX_ALPHABET = 512


class NotDerivable(Exception):
    """INPUTS has no exact plain description; the message names the field and the reason."""


def _kind(strategy):
    cls = type(strategy)
    return cls.__name__ if cls.__module__.startswith("hypothesis.") else None


def _unwrap(strategy):
    while _kind(strategy) == "LazyStrategy":
        strategy = strategy.wrapped_strategy
    return strategy


def _is_none(strategy):
    s = _unwrap(strategy)
    return _kind(s) == "JustStrategy" and len(s.elements) == 1 and s.elements[0] is None


def _sizes(s, where):
    if s.max_size is None or s.max_size == float("inf"):
        raise NotDerivable(f"{where}: no max_size")
    return {"min_size": int(s.min_size), "max_size": int(s.max_size)}


def _node(strategy, where):
    """Return (schema, check) for one strategy; check(value) applies the filters found inside it."""
    s = _unwrap(strategy)
    kind = _kind(s)
    if kind == "FilteredStrategy":
        schema, inner = _node(s.filtered_strategy, where)
        conditions = tuple(s.flat_conditions)
        return schema, lambda v: inner(v) and all(c(v) for c in conditions)
    if kind == "IntegersStrategy":
        if s.start is None or s.end is None:
            raise NotDerivable(f"{where}: integers() needs both min_value and max_value")
        return {"type": "int", "min": s.start, "max": s.end}, lambda v: True
    if kind == "ListStrategy":
        of, inner = _node(s.element_strategy, f"{where}[]")
        return {"type": "list", "of": of, **_sizes(s, where)}, lambda v: all(inner(x) for x in v)
    if kind == "TupleStrategy":
        parts = [_node(e, f"{where}[{n}]") for n, e in enumerate(s.element_strategies)]
        return ({"type": "tuple", "items": [p[0] for p in parts]},
                lambda v: all(p[1](x) for p, x in zip(parts, v)))
    if kind == "OneOfStrategy":
        branches = list(s.original_strategies)
        rest = [b for b in branches if not _is_none(b)]
        if len(branches) == 2 and len(rest) == 1:
            of, inner = _node(rest[0], where)
            return {"type": "optional", "of": of}, lambda v: v is None or inner(v)
        raise NotDerivable(f"{where}: one_of() other than none() | something")
    if kind == "TextStrategy":
        chars = _unwrap(s.element_strategy)
        if _kind(chars) != "OneCharStringStrategy" or chars.intervals.size > MAX_ALPHABET:
            raise NotDerivable(f"{where}: text() needs an explicit alphabet of at most {MAX_ALPHABET} characters")
        return {"type": "str", "alphabet": "".join(map(chr, chars.intervals)), **_sizes(s, where)}, lambda v: True
    raise NotDerivable(f"{where}: cannot read bounds from {kind or type(s).__name__}")


def derive(inputs):
    """Return (schema, valid) for a contract's INPUTS, or raise NotDerivable."""
    fields = {name: _node(strategy, name) for name, strategy in inputs.items()}
    schema = {"fields": {name: node[0] for name, node in fields.items()}}
    return schema, lambda record: all(node[1](record[name]) for name, node in fields.items())


def for_contract(contract):
    """Return (schema, valid): what the contract declares, else what its INPUTS says."""
    declared = getattr(contract, "INPUT_SCHEMA", None)
    if declared is not None:
        return declared, getattr(contract, "INPUT_VALID", lambda record: True)
    return derive(contract.INPUTS)
