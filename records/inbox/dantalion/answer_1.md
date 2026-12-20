```python
"""契約：擲筊判定。"""
from hypothesis import strategies as st

NAME = "read_divination"
SIGNATURE = "def read_divination(tosses: list[str]) -> str"
DESCRIPTION = (
    "給一串依序擲出的筊（每個是「聖筊」「笑筊」「陰筊」其中之一，長度 0 到 15），"
    "只看前九次，回傳神明的意思：「同意」「不同意」或「未決定」。"
)

SHENG = "聖筊"
XIAO = "笑筊"
YIN = "陰筊"
LIMIT = 9


def first_triple_sheng(tosses):
    """前九次裡，第一次出現連續三個聖筊時，第三個聖筊的位置；沒有就回傳 None。"""
    run = 0
    for k, t in enumerate(tosses[:LIMIT]):
        if t == SHENG:
            run += 1
            if run == 3:
                return k
        else:
            run = 0
    return None


def first_yin(tosses):
    """前九次裡，第一個陰筊的位置；沒有就回傳 None。"""
    for k, t in enumerate(tosses[:LIMIT]):
        if t == YIN:
            return k
    return None


def agree_first(tosses):
    a = first_triple_sheng(tosses)
    y = first_yin(tosses)
    return a is not None and (y is None or a < y)


def yin_first(tosses):
    a = first_triple_sheng(tosses)
    y = first_yin(tosses)
    return y is not None and (a is None or y < a)


def nothing_happens(tosses):
    return first_triple_sheng(tosses) is None and first_yin(tosses) is None


INPUTS = {
    "tosses": st.lists(st.sampled_from([SHENG, XIAO, YIN]), min_size=0, max_size=15),
}

RULES = [
    {"id": "R1", "text": "回傳值只能是「同意」「不同意」「未決定」三個字串其中之一",
     "check": lambda i, o: isinstance(o, str) and o in ("同意", "不同意", "未決定")},
    {"id": "R2", "text": "前九次內先湊滿連續三個聖筊（中間沒有笑筊、陰筊打斷），而且在這之前沒出現陰筊，就必須是「同意」",
     "check": lambda i, o: (not agree_first(i["tosses"])) or o == "同意"},
    {"id": "R3", "text": "前九次內出現陰筊，而且在這之前還沒湊滿連續三個聖筊，就必須是「不同意」",
     "check": lambda i, o: (not yin_first(i["tosses"])) or o == "不同意"},
    {"id": "R4", "text": "前九次內既沒湊滿連續三個聖筊、也沒出現陰筊，就必須是「未決定」",
     "check": lambda i, o: (not nothing_happens(i["tosses"])) or o == "未決定"},
    {"id": "R5", "text": "第九次之後擲出的結果完全不影響答案（只看前九次的判定結果一致）",
     "check": lambda i, o: (
         (agree_first(i["tosses"][:LIMIT]) and o == "同意")
         or (yin_first(i["tosses"][:LIMIT]) and o == "不同意")
         or (nothing_happens(i["tosses"][:LIMIT]) and o == "未決定")
     )},
    {"id": "R6", "text": "回答「同意」時，前九次裡一定有連續三個聖筊；回答「不同意」時，前九次裡一定有陰筊",
     "check": lambda i, o: (
         (o != "同意" or first_triple_sheng(i["tosses"]) is not None)
         and (o != "不同意" or first_yin(i["tosses"]) is not None)
     )},
]

EXAMPLES = [
    ({"tosses": ["聖筊", "聖筊", "聖筊"]}, "同意"),
    ({"tosses": ["聖筊", "聖筊", "笑筊", "聖筊", "聖筊", "聖筊"]}, "同意"),
    ({"tosses": ["聖筊", "聖筊", "陰筊", "聖筊", "聖筊", "聖筊"]}, "不同意"),
    ({"tosses": ["聖筊", "聖筊", "聖筊", "陰筊"]}, "同意"),
    ({"tosses": ["陰筊"]}, "不同意"),
    ({"tosses": []}, "未決定"),
    ({"tosses": ["笑筊", "聖筊", "聖筊"]}, "未決定"),
    ({"tosses": ["笑筊", "笑筊", "笑筊", "笑筊", "笑筊", "笑筊", "聖筊", "聖筊", "聖筊"]}, "同意"),
    ({"tosses": ["笑筊", "笑筊", "笑筊", "笑筊", "笑筊", "笑筊", "笑筊", "聖筊", "聖筊", "聖筊"]}, "未決定"),
    ({"tosses": ["笑筊", "笑筊", "笑筊", "笑筊", "笑筊", "笑筊", "笑筊", "笑筊", "笑筊", "陰筊"]}, "未決定"),
]

QUESTIONS = [
    "第三個聖筊剛好是第九次擲出時，算「同意」嗎？（我先假設算）",
    "已經連續兩個聖筊之後擲出陰筊，是不是也直接算「不同意」？（我先假設是）",
    "回傳值用中文字串「同意／不同意／未決定」可以嗎，還是要改用英文或其他代碼？",
    "超過九次的擲筊結果是直接忽略嗎？（我先假設忽略）",
    "完全沒有擲筊（空串列）算「未決定」嗎？（我先假設是）",
    "輸入只會有「聖筊」「笑筊」「陰筊」三種字串，不用處理寫錯或其他寫法（例如「允筊」「蓋筊」）嗎？",
    "湊滿三個聖筊之後就停下來，後面就算出現陰筊也不改變答案，對嗎？（我先假設對）",
]
```
