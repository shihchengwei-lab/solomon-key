"""固定咒文：每份契約都有的標準條款。

《所羅門的小鑰匙》的召喚文每次都用同一套條件：魔神要以和善的樣子現身、誠實回答、
不得欺瞞、不得傷人。術士不用每次跟魔神談這些，只說這次要它辦什麼事。

這裡也一樣。契約寫上 CONJURATION = True，就自動帶上下面這幾條，不用逐份寫、也不用逐份審；
你只要看這次的「差事」（DESCRIPTION 和專屬規則）。
"""
import ast
import copy

CLAUSES = [
    ("C1", "Valid inputs must not raise an exception"),
    ("C2", "The same input must produce the same output"),
    ("C3", "The candidate must not modify its input"),
    ("C4", "The return type must match the function signature"),
]


def text():
    return "；".join(f"{cid} {t}" for cid, t in CLAUSES)


def _type_check(annotation):
    """把簽名裡的回傳型別變成檢查函式。看不懂的型別就不檢查。"""
    simple = {"int": lambda o: isinstance(o, int) and not isinstance(o, bool),
              "float": lambda o: isinstance(o, float),
              "str": lambda o: isinstance(o, str),
              "bool": lambda o: isinstance(o, bool),
              "None": lambda o: o is None}
    if isinstance(annotation, ast.Constant) and annotation.value is None:
        return simple["None"]
    if isinstance(annotation, ast.Name):
        if annotation.id in simple:
            return simple[annotation.id]
        outer = {"list": list, "dict": dict, "tuple": tuple, "set": set}.get(annotation.id)
        return (lambda o: isinstance(o, outer)) if outer else None
    if isinstance(annotation, ast.Subscript) and isinstance(annotation.value, ast.Name):
        outer = {"list": list, "dict": dict, "tuple": tuple, "set": set}.get(annotation.value.id)
        if outer is None:
            return None
        inner = annotation.slice
        if outer in (list, set) and not isinstance(inner, ast.Tuple):
            each = _type_check(inner)
            if each is not None:
                return lambda o: isinstance(o, (list, tuple) if outer is list else set) and all(each(x) for x in o)
        return lambda o: isinstance(o, outer)
    return None


def return_check(signature):
    try:
        node = ast.parse(signature + ": pass").body[0]
    except SyntaxError:
        return None
    return _type_check(node.returns) if node.returns is not None else None


def rules_for(mod, fn):
    """給瓦沙克用的規則清單。C1 不用另寫：轟炸時出錯本來就算違規。"""
    def same_twice(i, o):
        return fn(**copy.deepcopy(i)) == o

    def untouched(i, o):
        arg = copy.deepcopy(i)
        fn(**arg)
        return arg == i

    rules = [{"id": "C2", "text": CLAUSES[1][1], "check": same_twice},
             {"id": "C3", "text": CLAUSES[2][1], "check": untouched}]
    check = return_check(mod.SIGNATURE)
    if check is not None:
        rules.append({"id": "C4", "text": CLAUSES[3][1], "check": lambda i, o: check(o)})
    return rules
