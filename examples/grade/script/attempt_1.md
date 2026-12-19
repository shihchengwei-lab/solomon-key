這份需求有一個地方能讀成兩種：剛好 .5 分時要往上進位，還是照 Python 的 round 進到偶數。

```python
"""成績取整：剛好 .5 往上進位（一般說的四捨五入）。"""
from hypothesis import strategies as st

NAME = "round_score"
SIGNATURE = "def round_score(score: float) -> int"
DESCRIPTION = "把 0 到 100 分、最多一位小數的成績取成整數；小數點後是 5 以上就進位（2.5 變 3）。"
CONJURATION = True

INPUTS = {"score": st.integers(min_value=0, max_value=1000).map(lambda x: x / 10)}

RULES = [
    {"id": "R1", "text": "結果和原本的分數差距不超過 0.5",
     "check": lambda i, o: abs(o - i["score"]) <= 0.5},
    {"id": "R2", "text": "剛好差 0.5 時取比較大的那個整數",
     "check": lambda i, o: abs(o - i["score"]) < 0.5 or o > i["score"]},
]

EXAMPLES = [
    ({"score": 59.5}, 60),
    ({"score": 72.4}, 72),
    ({"score": 0.0}, 0),
]


def REFERENCE(score):
    return int(score * 10 + 5) // 10
```

```python
"""成績取整：照 Python 的 round，剛好 .5 進到偶數。"""
from hypothesis import strategies as st

NAME = "round_score"
SIGNATURE = "def round_score(score: float) -> int"
DESCRIPTION = "把 0 到 100 分、最多一位小數的成績取成整數；剛好 .5 時取偶數（2.5 變 2，3.5 變 4）。"
CONJURATION = True

INPUTS = {"score": st.integers(min_value=0, max_value=1000).map(lambda x: x / 10)}

RULES = [
    {"id": "R1", "text": "結果和原本的分數差距不超過 0.5",
     "check": lambda i, o: abs(o - i["score"]) <= 0.5},
    {"id": "R2", "text": "剛好差 0.5 時取偶數",
     "check": lambda i, o: abs(o - i["score"]) < 0.5 or o % 2 == 0},
]

EXAMPLES = [
    ({"score": 59.5}, 60),
    ({"score": 72.4}, 72),
    ({"score": 0.0}, 0),
]


def REFERENCE(score):
    return round(score)
```
