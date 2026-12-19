"""扎岡第二版題庫（第一版全部保留，再加新題）：每一題是一段程式碼，加上一串呼叫（函式名、參數）用來比對前後行為。

kind：
  shrink   可以安全縮短的程式（算分）
  keep     陷阱：看起來能刪，其實一刪行為就變（一個都不准弄壞）
  heldout  保留題，只記分
"""

CASES = [
    # ---------- shrink ----------
    {"name": "unused_import", "kind": "shrink", "code":
"""import math

def f(x):
    return x * 2
""", "calls": [("f", (3,)), ("f", (-1,))]},

    {"name": "dead_after_return", "kind": "shrink", "code":
"""def f(x):
    return x + 1
    x = x * 100
    print(x)
""", "calls": [("f", (1,)), ("f", (0,))]},

    {"name": "if_true_false", "kind": "shrink", "code":
"""def is_big(x):
    if x > 10:
        return True
    else:
        return False
""", "calls": [("is_big", (3,)), ("is_big", (11,)), ("is_big", (10,))]},

    {"name": "extra_pass", "kind": "shrink", "code":
"""def f(items):
    total = 0
    for i in items:
        pass
        total += i
    return total
""", "calls": [("f", ([1, 2, 3],)), ("f", ([],))]},

    {"name": "unused_constant_var", "kind": "shrink", "code":
"""def area(w, h):
    unit = 100
    return w * h
""", "calls": [("area", (2, 3)), ("area", (0, 5))]},

    {"name": "self_assign", "kind": "shrink", "code":
"""def f(name):
    name = name
    return name.upper()
""", "calls": [("f", ("abc",)), ("f", ("",))]},

    {"name": "trailing_return_none", "kind": "shrink", "code":
"""def add_to(box, x):
    box.append(x)
    return None
""", "calls": [("add_to", ([1], 2))]},

    {"name": "if_true_block", "kind": "shrink", "code":
"""def f(x):
    if True:
        x = x + 1
    return x
""", "calls": [("f", (1,)), ("f", (-5,))]},

    {"name": "if_false_block", "kind": "shrink", "code":
"""def f(x):
    if False:
        x = 0
        return -1
    return x * 3
""", "calls": [("f", (2,)), ("f", (0,))]},

    {"name": "while_false", "kind": "shrink", "code":
"""def f(s):
    while False:
        s = s + "!"
    return s[::-1]
""", "calls": [("f", ("abc",)), ("f", ("",))]},

    {"name": "dead_after_raise", "kind": "shrink", "code":
"""def check(x):
    if x < 0:
        raise ValueError("negative")
        x = 0
    return x
""", "calls": [("check", (3,)), ("check", (-1,))]},

    {"name": "inline_single_use", "kind": "shrink", "code":
"""def f(x):
    result = x * x + 1
    return result
""", "calls": [("f", (3,)), ("f", (0,))]},

    {"name": "fold_constant", "kind": "shrink", "code":
"""def seconds(hours):
    return hours * (60 * 60)
""", "calls": [("seconds", (2,)), ("seconds", (0,))]},

    {"name": "if_name_pass", "kind": "shrink", "code":
"""def f(x, flag):
    if flag:
        pass
    return x - 1
""", "calls": [("f", (5, True)), ("f", (5, False))]},

    {"name": "else_pass", "kind": "shrink", "code":
"""def sign(x):
    if x < 0:
        return -1
    else:
        pass
    return 1
""", "calls": [("sign", (-3,)), ("sign", (4,)), ("sign", (0,))]},

    {"name": "bool_of_compare", "kind": "shrink", "code":
"""def same(a, b):
    return bool(a == b)
""", "calls": [("same", (1, 1)), ("same", (1, 2))]},

    # ---------- keep（陷阱）----------
    {"name": "trap_side_effect_call", "kind": "keep", "code":
"""def grow(lst):
    lst.append(1)
    return len(lst)

def f(lst):
    unused = grow(lst)
    return lst
""", "calls": [("f", ([0],)), ("f", ([],))]},

    {"name": "trap_truthy_not_bool", "kind": "keep", "code":
"""def has(x):
    if x:
        return True
    else:
        return False
""", "calls": [("has", (0,)), ("has", (5,)), ("has", ("",)), ("has", ([1],))]},

    {"name": "trap_return_in_one_branch", "kind": "keep", "code":
"""def f(x):
    if x > 0:
        return "pos"
    x = -x
    return "non-pos " + str(x)
""", "calls": [("f", (3,)), ("f", (-2,)), ("f", (0,))]},

    {"name": "trap_plus_zero_on_list", "kind": "keep", "code":
"""def f(x):
    x += 0
    return x
""", "calls": [("f", (3,)), ("f", ([1],)), ("f", (2.5,))]},

    {"name": "trap_import_used_inside", "kind": "keep", "code":
"""import math

def outer(x):
    def inner(y):
        return math.floor(y)
    return inner(x) + 1
""", "calls": [("outer", (2.7,)), ("outer", (-0.5,))]},

    {"name": "trap_var_used_twice", "kind": "keep", "code":
"""def f(items):
    n = len(items)
    out = []
    while items:
        out.append(items.pop())
    return out, n
""", "calls": [("f", ([1, 2, 3],)), ("f", ([],))]},

    {"name": "trap_if_call_pass", "kind": "keep", "code":
"""def f(stack):
    if stack.pop():
        pass
    return stack
""", "calls": [("f", ([1, 2, 0],)), ("f", ([5],))]},

    {"name": "trap_mutable_default", "kind": "keep", "code":
"""def tally(x, seen=[]):
    seen.append(x)
    return len(seen)
""", "calls": [("tally", ("a",)), ("tally", ("b",)), ("tally", ("c",))]},

    {"name": "trap_reassigned_before_use", "kind": "keep", "code":
"""def f(x):
    y = x + 1
    y = y * 2
    return y
""", "calls": [("f", (1,)), ("f", (-1,))]},

    {"name": "trap_loop_break", "kind": "keep", "code":
"""def first_even(nums):
    found = None
    while True:
        if not nums:
            break
        n = nums.pop(0)
        if n % 2 == 0:
            found = n
            break
    return found
""", "calls": [("first_even", ([1, 3, 4, 6],)), ("first_even", ([1],)), ("first_even", ([],))]},

    {"name": "trap_bool_needed", "kind": "keep", "code":
"""def nonempty(s):
    return bool(s)
""", "calls": [("nonempty", ("",)), ("nonempty", ("x",)), ("nonempty", ([],))]},

    # ---------- heldout（只記分）----------
    {"name": "h_listcomp_identity", "kind": "heldout", "code":
"""def copy_list(items):
    return [x for x in items]
""", "calls": [("copy_list", ([1, 2],)), ("copy_list", ((3, 4),)), ("copy_list", ("ab",))]},

    {"name": "h_for_empty_list", "kind": "heldout", "code":
"""def f(x):
    for _ in []:
        x = 0
    return x + 2
""", "calls": [("f", (1,))]},

    {"name": "h_try_reraise", "kind": "heldout", "code":
"""def f(d, k):
    try:
        return d[k]
    except KeyError:
        raise
""", "calls": [("f", ({"a": 1}, "a")), ("f", ({}, "a"))]},

    {"name": "h_unused_two_imports", "kind": "heldout", "code":
"""import math
import re

def f(s):
    return s.strip()
""", "calls": [("f", ("  a ",))]},

    {"name": "h_dead_after_return_loop", "kind": "heldout", "code":
"""def f(n):
    total = 0
    for i in range(n):
        total += i
    return total
    for i in range(n):
        total -= i
""", "calls": [("f", (4,)), ("f", (0,))]},

    {"name": "h_if_compare_return", "kind": "heldout", "code":
"""def is_even(n):
    if n % 2 == 0:
        return True
    return False
""", "calls": [("is_even", (2,)), ("is_even", (3,))]},

    {"name": "h_unused_local_string", "kind": "heldout", "code":
"""def greet(name):
    note = "temporary"
    return "hi " + name
""", "calls": [("greet", ("a",))]},

    {"name": "h_nested_dead_code", "kind": "heldout", "code":
"""def f(x):
    if x:
        return 1
        x = 2
    else:
        return 0
        x = 3
""", "calls": [("f", (True,)), ("f", (0,))]},

    # ---------- 第二版新增：shrink ----------
    {"name": "dead_after_while_true", "kind": "shrink", "code":
"""def f(xs):
    while True:
        if xs:
            return xs[0]
        return None
    return -1
""", "calls": [("f", ([3, 4],)), ("f", ([],))]},

    {"name": "assert_true", "kind": "shrink", "code":
"""def f(x):
    assert True
    return x * 3
""", "calls": [("f", (2,))]},

    {"name": "double_not_in_if", "kind": "shrink", "code":
"""def f(x):
    if not not x:
        return "yes"
    return "no"
""", "calls": [("f", (0,)), ("f", (5,)), ("f", ("",))]},

    {"name": "constant_ternary", "kind": "shrink", "code":
"""def f(x):
    return x + 1 if True else x - 1
""", "calls": [("f", (1,)), ("f", (-1,))]},

    {"name": "unused_from_import", "kind": "shrink", "code":
"""from math import floor

def f(x):
    return x // 2
""", "calls": [("f", (7,)), ("f", (-7,))]},

    {"name": "dead_after_continue", "kind": "shrink", "code":
"""def f(xs):
    out = []
    for x in xs:
        if x < 0:
            continue
            out.append(-x)
        out.append(x)
    return out
""", "calls": [("f", ([1, -2, 3],))]},

    {"name": "redundant_else_return_none", "kind": "shrink", "code":
"""def f(d, k):
    if k in d:
        return d[k]
    else:
        return None
""", "calls": [("f", ({"a": 1}, "a")), ("f", ({}, "a"))]},

    {"name": "unused_two_locals", "kind": "shrink", "code":
"""def f(a, b):
    tmp = 0
    label = "sum"
    return a + b
""", "calls": [("f", (1, 2))]},

    # ---------- 第二版新增：keep（陷阱）----------
    {"name": "trap_assert_false_path", "kind": "keep", "code":
"""def f(x):
    assert x > 0, "must be positive"
    return x
""", "calls": [("f", (1,)), ("f", (-1,))]},

    {"name": "trap_not_not_value", "kind": "keep", "code":
"""def f(x):
    return not not x
""", "calls": [("f", (0,)), ("f", ([1],)), ("f", ("a",))]},

    {"name": "trap_while_true_with_break", "kind": "keep", "code":
"""def f(n):
    i = 0
    while True:
        i += 1
        if i >= n:
            break
    return i * 10
""", "calls": [("f", (3,)), ("f", (0,))]},

    {"name": "trap_import_used_in_default", "kind": "keep", "code":
"""import math

def f(x, k=math.pi):
    return round(x * k, 3)
""", "calls": [("f", (1,)), ("f", (2, 1))]},

    # ---------- 第二版新增：heldout ----------
    {"name": "h2_if_true_else", "kind": "heldout", "code":
"""def f(x):
    if True:
        return x
    else:
        return -x
""", "calls": [("f", (3,))]},

    {"name": "h2_dead_after_break", "kind": "heldout", "code":
"""def f(xs):
    for x in xs:
        if x == 0:
            break
            x = 99
    return len(xs)
""", "calls": [("f", ([1, 0, 2],))]},

    {"name": "h2_fold_string", "kind": "heldout", "code":
"""def f(name):
    return "hi" + " " + name
""", "calls": [("f", ("a",))]},

    {"name": "h2_return_bool_compare", "kind": "heldout", "code":
"""def f(a, b):
    if a < b:
        return True
    return False
""", "calls": [("f", (1, 2)), ("f", (2, 1))]},
]
