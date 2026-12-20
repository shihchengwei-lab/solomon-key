這段需求有兩種合理讀法，差在「按比例分完之後剩下的零頭元要給誰」：

- 讀法一（最大餘數法）：每間廟先拿自己比例份的整數部分，剩下的零頭一元一元給小數部分最大的廟；小數部分一樣大時，排在前面的廟先拿。
- 讀法二（零頭歸大廟）：每間廟拿自己比例份的整數部分，剩下的零頭全部給信徒最多的那間廟；信徒一樣多時，給排在前面的那間。

```python
"""契約一：香油錢按信徒比例分，零頭用最大餘數法分。"""
from hypothesis import strategies as st

NAME = "split_by_believers"
SIGNATURE = "def split_by_believers(total: int, believers: list[int]) -> list[int]"
DESCRIPTION = (
    "把 total 元香油錢按每間廟的信徒人數 believers 比例分成整數元，總額不變。"
    "讀法一：每間廟先拿比例份的整數部分，剩下的零頭一元一元給小數部分最大的廟，"
    "小數部分一樣大時排在前面的廟先拿。"
)
CONJURATION = True

INPUTS = {
    "total": st.integers(min_value=0, max_value=1_000_000),
    "believers": st.lists(st.integers(min_value=1, max_value=10_000), min_size=1, max_size=30),
}


def shape_ok(i, o):
    return (
        isinstance(o, list)
        and len(o) == len(i["believers"])
        and all(type(x) is int for x in o)
    )


def floor_shares(i):
    whole = sum(i["believers"])
    return [(i["total"] * b) // whole for b in i["believers"]]


def remainders(i):
    whole = sum(i["believers"])
    return [(i["total"] * b) % whole for b in i["believers"]]


def floor_or_one_more(i, o):
    if not shape_ok(i, o):
        return False
    fl = floor_shares(i)
    rm = remainders(i)
    return all(x == f or (x == f + 1 and r != 0) for x, f, r in zip(o, fl, rm))


def extras_go_to_largest_remainder(i, o):
    if not shape_ok(i, o):
        return False
    fl = floor_shares(i)
    rm = remainders(i)
    n = len(o)
    got = [k for k in range(n) if o[k] > fl[k]]
    missed = [k for k in range(n) if o[k] <= fl[k]]
    return all(
        rm[a] > rm[b] or (rm[a] == rm[b] and a < b)
        for a in got
        for b in missed
    )


RULES = [
    {"id": "R1", "text": "每間廟都要有一份（回傳的份數等於廟的數量）",
     "check": lambda i, o: isinstance(o, list) and len(o) == len(i["believers"])},
    {"id": "R2", "text": "每份都是整數元，而且不能是負的",
     "check": lambda i, o: isinstance(o, list) and all(type(x) is int and x >= 0 for x in o)},
    {"id": "R3", "text": "分出去的總和等於原本的香油錢，一元都不能消失或多出來",
     "check": lambda i, o: shape_ok(i, o) and sum(o) == i["total"]},
    {"id": "R4", "text": "每間廟拿到的，是它按信徒比例該分的錢的整數部分，或者再多一元；比例份剛好是整數的廟，就只能拿剛好那麼多",
     "check": floor_or_one_more},
    {"id": "R5", "text": "多拿一元的廟，比例份的小數部分一定比沒多拿的廟大；小數部分一樣大時，多拿的廟排在沒多拿的廟前面",
     "check": extras_go_to_largest_remainder},
]

EXAMPLES = [
    ({"total": 10, "believers": [1, 1, 2, 3]}, [2, 1, 3, 4]),
    ({"total": 0, "believers": [5, 2]}, [0, 0]),
    ({"total": 7, "believers": [1, 1, 1, 1, 1, 1, 1, 1, 1, 1]}, [1, 1, 1, 1, 1, 1, 1, 0, 0, 0]),
    ({"total": 100, "believers": [3, 3, 4]}, [30, 30, 40]),
    ({"total": 11, "believers": [2, 5, 5]}, [2, 5, 4]),
]


def REFERENCE(total, believers):
    whole = sum(believers)
    shares = [(total * b) // whole for b in believers]
    left = total - sum(shares)
    order = sorted(
        range(len(believers)),
        key=lambda k: (-((total * believers[k]) % whole), k),
    )
    for k in order[:left]:
        shares[k] += 1
    return shares
```

```python
"""契約二：香油錢按信徒比例分，零頭全部歸信徒最多的廟。"""
from hypothesis import strategies as st

NAME = "split_by_believers"
SIGNATURE = "def split_by_believers(total: int, believers: list[int]) -> list[int]"
DESCRIPTION = (
    "把 total 元香油錢按每間廟的信徒人數 believers 比例分成整數元，總額不變。"
    "讀法二：每間廟拿比例份的整數部分，剩下的零頭全部給信徒最多的那間廟，"
    "信徒一樣多時給排在前面的那間。"
)
CONJURATION = True

INPUTS = {
    "total": st.integers(min_value=0, max_value=1_000_000),
    "believers": st.lists(st.integers(min_value=1, max_value=10_000), min_size=1, max_size=30),
}


def shape_ok(i, o):
    return (
        isinstance(o, list)
        and len(o) == len(i["believers"])
        and all(type(x) is int for x in o)
    )


def floor_shares(i):
    whole = sum(i["believers"])
    return [(i["total"] * b) // whole for b in i["believers"]]


def biggest_temple(i):
    b = i["believers"]
    return min(range(len(b)), key=lambda k: (-b[k], k))


def others_get_floor(i, o):
    if not shape_ok(i, o):
        return False
    fl = floor_shares(i)
    big = biggest_temple(i)
    return all(o[k] == fl[k] for k in range(len(o)) if k != big)


def biggest_gets_all_leftover(i, o):
    if not shape_ok(i, o):
        return False
    fl = floor_shares(i)
    big = biggest_temple(i)
    return o[big] == fl[big] + (i["total"] - sum(fl))


RULES = [
    {"id": "R1", "text": "每間廟都要有一份（回傳的份數等於廟的數量）",
     "check": lambda i, o: isinstance(o, list) and len(o) == len(i["believers"])},
    {"id": "R2", "text": "每份都是整數元，而且不能是負的",
     "check": lambda i, o: isinstance(o, list) and all(type(x) is int and x >= 0 for x in o)},
    {"id": "R3", "text": "分出去的總和等於原本的香油錢，一元都不能消失或多出來",
     "check": lambda i, o: shape_ok(i, o) and sum(o) == i["total"]},
    {"id": "R4", "text": "除了信徒最多的那間廟（一樣多時取排在最前面的），每間廟剛好拿到它按信徒比例該分的錢的整數部分",
     "check": others_get_floor},
    {"id": "R5", "text": "信徒最多的那間廟拿到自己比例份的整數部分，再加上所有廟分完剩下的全部零頭",
     "check": biggest_gets_all_leftover},
]

EXAMPLES = [
    ({"total": 10, "believers": [1, 1, 2, 3]}, [1, 1, 2, 6]),
    ({"total": 0, "believers": [5, 2]}, [0, 0]),
    ({"total": 7, "believers": [1, 1, 1, 1, 1, 1, 1, 1, 1, 1]}, [7, 0, 0, 0, 0, 0, 0, 0, 0, 0]),
    ({"total": 100, "believers": [3, 3, 4]}, [30, 30, 40]),
    ({"total": 11, "believers": [2, 5, 5]}, [1, 6, 4]),
]


def REFERENCE(total, believers):
    whole = sum(believers)
    shares = [(total * b) // whole for b in believers]
    big = min(range(len(believers)), key=lambda k: (-believers[k], k))
    shares[big] += total - sum(shares)
    return shares
```
