"""範例契約：合併法會時段。

廟方排了很多場法會，時間可能互相重疊或剛好接在一起。
要整理成「這座廟哪些時段有在辦法會」的乾淨清單。
時段用 (開始, 結束) 表示，單位是分鐘，結束那一分鐘不算在內。
"""
from hypothesis import strategies as st


def _minutes(spans):
    covered = set()
    for s, e in spans:
        covered.update(range(s, e))
    return covered


def _span(draw_start, length):
    return (draw_start, draw_start + length)


INPUTS = {
    "sessions": st.lists(
        st.builds(_span, st.integers(min_value=0, max_value=300), st.integers(min_value=1, max_value=60)),
        max_size=25,
    ),
}

NAME = "merge_rituals"
SIGNATURE = "def merge_rituals(sessions: list[tuple[int, int]]) -> list[tuple[int, int]]"
DESCRIPTION = ("sessions 是很多場法會的 (開始, 結束) 時段，可能重疊或相接、順序是亂的。"
               "回傳合併後的時段清單。")

RULES = [
    {"id": "R1", "text": "每個時段都是 (開始, 結束) 這種兩個整數的組合，而且開始早於結束",
     "check": lambda i, o: isinstance(o, list) and all(
         isinstance(x, tuple) and len(x) == 2 and all(isinstance(v, int) for v in x) and x[0] < x[1]
         for x in o)},
    {"id": "R2", "text": "時段照開始時間由早到晚排好",
     "check": lambda i, o: all(a[0] < b[0] for a, b in zip(o, o[1:]))},
    {"id": "R3", "text": "合併後的時段彼此不重疊、也不相接（前一段結束之後，下一段才開始）",
     "check": lambda i, o: all(a[1] < b[0] for a, b in zip(o, o[1:]))},
    {"id": "R4", "text": "有辦法會的每一分鐘都要被涵蓋，沒辦法會的分鐘一分鐘都不能多算",
     "check": lambda i, o: _minutes(o) == _minutes(i["sessions"])},
]

EXAMPLES = [
    ({"sessions": [(60, 120), (90, 150), (200, 230), (230, 260)]}, [(60, 150), (200, 260)]),
    ({"sessions": [(300, 330), (10, 20)]}, [(10, 20), (300, 330)]),
    ({"sessions": []}, []),
    ({"sessions": [(0, 100), (20, 30)]}, [(0, 100)]),
]
