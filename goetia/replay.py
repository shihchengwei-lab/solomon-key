"""Read the legacy list of Python literals without losing unrelated entries."""
import ast
import json
import math
import tempfile
from pathlib import Path


def publish(path, text):
    """Replace a complete snapshot only after the new file has closed."""
    staging = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temporary = Path(staging.name)
    try:
        with staging:
            staging.write(text.encode("utf-8"))
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def read(path, prepare):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("inputs"), list):
        raise ValueError("expected an inputs array")
    inputs, errors = [], []
    for index, text in enumerate(data["inputs"]):
        try:
            value = ast.literal_eval(text)
            # The report and the legacy archive must both be able to render it.
            repr(value)
            inputs.append(prepare(value))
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


def identity(value, unordered):
    if unordered and _json_value(value):
        return "json", json.dumps(value, sort_keys=True)
    return "literal", repr(value)


def _literal_types(value):
    """Python equality alone accepts e.g. a list subclass restored as a list."""
    if type(value) is dict:
        return all(_literal_types(k) and _literal_types(v) for k, v in value.items())
    if type(value) in (list, tuple, set):
        return all(map(_literal_types, value))
    return (value is None or value is Ellipsis
            or type(value) in (bool, int, float, complex, str, bytes))


def encode(value):
    if not _literal_types(value):
        raise ValueError("input contains a non-literal type")
    text = repr(value)
    if ast.literal_eval(text) != value:
        raise ValueError("input changed during literal round trip")
    return text


def report(result, machine):
    """Serialize a snapshot without modifying the confirmed inputs."""
    rules = []
    for entry in result["rules"]:
        ce = entry.get("counterexample")
        if ce and ce["input"] is not None:
            ce = ce.copy()
            report_input(ce, machine)
            entry = {**entry, "counterexample": ce}
        rules.append(entry)
    return json.dumps({**result, "rules": rules}, default=repr)


def report_input(ce, machine):
    """Keep the literal alongside the JSON view when JSON would erase types."""
    value = ce["input"]
    if machine:
        # Operation pairs are protocol framing. Only their arguments are user data.
        value = {"init": value["init"], "ops": [list(op) for op in value["ops"]]}
    try:
        # Test the actual wire format, including the interpreter's size limits.
        try:
            json.dumps(value, allow_nan=False)
        except (TypeError, ValueError, OverflowError, RecursionError):
            ce["input"] = ce["input_literal"] = encode(value)
        else:
            if not _json_value(value):
                ce["input_literal"] = encode(value)
    except Exception:
        # One non-literal (including a cycle) must not break the whole verdict.
        ce["input_literal"] = None
        ce["input"] = "<unserializable input>"


def saved_value(ce):
    if "input_literal" in ce:
        return ast.literal_eval(ce["input_literal"])
    return ce["input"]
