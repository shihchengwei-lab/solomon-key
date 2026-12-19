"""範例契約：廟宇開放時間（較難）。

每天的開放時段可能跨過午夜、可能整天開、可能公休；
前一天跨夜的時段會延伸到今天凌晨，星期日跨夜會延伸到星期一。
"""
from hypothesis import strategies as st

DAY = 1440


def _entry():
    return st.one_of(
        st.none(),
        st.tuples(st.integers(0, DAY - 1), st.integers(0, DAY - 1)),
        st.integers(0, DAY - 1).map(lambda t: (t, t)),
        st.sampled_from([(1320, 120), (0, 0), (1200, 0), (360, 1320), (300, 1439)]),
    )


def _today(i):
    return i["hours"][i["day"]]


def _yesterday(i):
    return i["hours"][(i["day"] - 1) % 7]


def _r2(i):
    e = _today(i)
    return e is not None and e[0] < e[1] and e[0] <= i["minute"] < e[1]


def _r3(i):
    t, y = _today(i), _yesterday(i)
    return ((t is not None and t[0] > t[1] and i["minute"] >= t[0])
            or (y is not None and y[0] > y[1] and i["minute"] < y[1]))


def _r4(i):
    e = _today(i)
    return e is not None and e[0] == e[1]


INPUTS = {
    "hours": st.lists(_entry(), min_size=7, max_size=7),
    "day": st.integers(0, 6),
    "minute": st.one_of(st.integers(0, DAY - 1), st.sampled_from([0, 1, 119, 120, 1199, 1200, 1319, 1320, 1439])),
}

NAME = "is_open"
SIGNATURE = "def is_open(hours: list, day: int, minute: int) -> bool"
DESCRIPTION = ("hours 有 7 項，依序是星期一到星期日（day 0 = 星期一，day 6 = 星期日）的開放時段。"
               "每項是 None（公休），或 (開門, 關門)，單位是從當天 0 點起算的分鐘（0 到 1439）。"
               "minute 是 day 那天的第幾分鐘。回傳那一分鐘廟有沒有開。")

RULES = [
    {"id": "R1", "text": "回傳 True 或 False",
     "check": lambda i, o: isinstance(o, bool)},
    {"id": "R2", "text": "開門早於關門時：當天從開門那一分鐘起有開，到關門那一分鐘就沒開了",
     "check": lambda i, o: (not _r2(i)) or o is True},
    {"id": "R3", "text": "開門晚於關門代表跨夜：當天從開門開到午夜，隔天凌晨開到關門那一分鐘前；星期日跨夜會延伸到星期一",
     "check": lambda i, o: (not _r3(i)) or o is True},
    {"id": "R4", "text": "開門等於關門代表當天 24 小時都開，但不延伸到隔天",
     "check": lambda i, o: (not _r4(i)) or o is True},
    {"id": "R5", "text": "不在 R2、R3、R4 所說的時段內，就是沒開（公休那天也可能因為前一天跨夜而凌晨有開）",
     "check": lambda i, o: (_r2(i) or _r3(i) or _r4(i)) or o is False},
]

EXAMPLES = [
    ({"hours": [(360, 1320)] * 7, "day": 2, "minute": 600}, True),
    ({"hours": [(360, 1320)] * 7, "day": 2, "minute": 1320}, False),
    ({"hours": [None, None, None, None, None, None, (1320, 120)], "day": 0, "minute": 60}, True),
    ({"hours": [(0, 0), None, None, None, None, None, None], "day": 1, "minute": 30}, False),
    ({"hours": [None, (1200, 0), None, None, None, None, None], "day": 2, "minute": 0}, False),
]
