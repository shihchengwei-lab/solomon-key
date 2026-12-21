"""Read the legacy list of Python literals without losing unrelated entries."""
import ast
import json
import math
from pathlib import Path


def read(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("inputs"), list):
        raise ValueError("expected an inputs array")
    inputs, errors = [], []
    for index, text in enumerate(data["inputs"]):
        try:
            inputs.append(ast.literal_eval(text))
        except (ValueError, SyntaxError, TypeError, RecursionError, OverflowError) as exc:
            errors.append({"index": index, "error": type(exc).__name__})
    return data, inputs, errors


def _json_value(value):
    if type(value) is dict:
        return all(type(k) is str and _json_value(v) for k, v in value.items())
    if type(value) is list:
        return all(map(_json_value, value))
    if type(value) is float:
        return math.isfinite(value)
    return value is None or type(value) in (str, int, bool)


def identity(value):
    if _json_value(value):
        return "json", json.dumps(value, sort_keys=True)
    return "literal", repr(value)


def encode(value):
    text = repr(value)
    if ast.literal_eval(text) != value:
        raise ValueError("input changed during literal round trip")
    return text
