"""範例契約：籤詩排版（較難）。

把一段籤詩依顯示寬度斷行。中文字寬 2、英數寬 1；收尾標點不能出現在行首，
行尾可以「掛」一個標點在寬度外面。這幾條規則會互相牽動。
"""
from hypothesis import strategies as st

PUNCT = set("。，、！？；：」』）")


def _w(ch):
    return 1 if ord(ch) < 128 else 2


def _width(s):
    return sum(_w(c) for c in s)


def _fits(line):
    """R3：寬度不超過；或只把最後一個收尾標點掛在外面後不超過。"""
    return lambda width: _width(line) <= width or (
        line and line[-1] in PUNCT and _width(line) - _w(line[-1]) <= width)


def _first_unit(line):
    """下一行開頭的字，連同緊跟在它後面的收尾標點。"""
    k = 1
    while k < len(line) and line[k] in PUNCT:
        k += 1
    return line[:k]


def _unit(base, puncts):
    return base + puncts


INPUTS = {
    "text": st.lists(
        st.builds(_unit, st.sampled_from(list("天地人和甲乙丙丁福壽ab1")),
                  st.text(alphabet="。，、！？」』", max_size=2)),
        max_size=20,
    ).map("".join),
    "width": st.integers(min_value=4, max_value=14),
}

NAME = "wrap_poem"
SIGNATURE = "def wrap_poem(text: str, width: int) -> list[str]"
DESCRIPTION = ("把籤詩 text 斷成好幾行，每行顯示寬度以 width 為限，回傳每一行。"
               "中文字和全形標點寬 2，英文字母和數字寬 1。"
               "收尾標點指：。，、！？；：」』）。text 不會以收尾標點開頭，width 至少 4。")

RULES = [
    {"id": "R1", "text": "把每一行接起來，就是原本的 text，一個字都不能少、多或換順序；text 是空字串時回傳空清單",
     "check": lambda i, o: isinstance(o, list) and "".join(o) == i["text"]
     and all(isinstance(x, str) and x for x in o)},
    {"id": "R2", "text": "沒有任何一行以收尾標點開頭",
     "check": lambda i, o: all(line[0] not in PUNCT for line in o)},
    {"id": "R3", "text": "每行顯示寬度不能超過 width；唯一例外是行尾最後一個字若是收尾標點，可以掛在外面不算寬度",
     "check": lambda i, o: all(_fits(line)(i["width"]) for line in o)},
    {"id": "R4", "text": "每行盡量塞滿：除了最後一行，把下一行開頭的字（連同緊跟在它後面的收尾標點）搬上來，這一行就會違反 R3",
     "check": lambda i, o: all(not _fits(a + _first_unit(b))(i["width"]) for a, b in zip(o, o[1:]))},
]

EXAMPLES = [
    ({"text": "天上聖母。保佑平安！", "width": 8}, ["天上聖母。", "保佑平安！"]),
    ({"text": "甲乙。」丙丁", "width": 4}, ["甲", "乙。」", "丙丁"]),
    ({"text": "ab甲，cd", "width": 4}, ["ab甲，", "cd"]),
    ({"text": "", "width": 6}, []),
]
