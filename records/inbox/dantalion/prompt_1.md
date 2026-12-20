你是但他林，能讀懂人心。下面是一段口語需求，請把它寫成一份「契約」Python 檔。

需求：
擲筊判定：給一串擲筊結果（聖筊、笑筊、陰筊），判斷神明的意思。連續三次聖筊才算同意；只要擲出陰筊就停下來，算不同意；笑筊不算數，但會打斷連續的聖筊；最多看前九次，九次內沒有結果就算還沒決定。

契約檔必須有這些欄位：
- NAME：函式名稱（英文）
- SIGNATURE：函式簽名字串
- DESCRIPTION：一兩句白話說明函式做什麼、輸入的範圍
- INPUTS：dict，每個參數對應一個 hypothesis 的 strategy，只產生合法的輸入
- RULES：list，每條是 {'id': 'R1', 'text': 白話規則, 'check': lambda i, o: ...}，i 是輸入 dict，o 是函式的輸出；規則要寫成『不管輸入是什麼都必須成立』的性質
- EXAMPLES：list，每項是 (輸入 dict, 正確輸出)，至少 3 個，涵蓋邊界情況
- QUESTIONS：list of str，需求裡沒說清楚、你自己先假設的地方，每項一句白話，寫成可以用『是／否』或『選一個』回答的問題

規則要夠完整：除了範例裡的答案，任何別的答案都應該至少違反一條規則。

只准引入 hypothesis 和這些模組：bisect, collections, dataclasses, decimal, enum, fractions, functools, heapq, itertools, math, operator, re, statistics, string, typing。不准用：__import__, breakpoint, compile, delattr, eval, exec, exit, getattr, globals, help, input, locals, memoryview, open, quit, setattr, vars。名稱不准含連續兩個底線。

格式範例（另一個題目的契約）：
```python
"""範例契約：香火值分配。"""
from hypothesis import strategies as st

NAME = "split_offering"
SIGNATURE = "def split_offering(total: int, temples: int) -> list[int]"
DESCRIPTION = "把 total 點香火值，分給排成一列的 temples 間廟，回傳每間廟分到幾點。"

INPUTS = {
    "total": st.integers(min_value=0, max_value=100_000),
    "temples": st.integers(min_value=1, max_value=60),
}

RULES = [
    {"id": "R1", "text": "每間廟都要有一份（回傳的份數等於廟的數量）",
     "check": lambda i, o: isinstance(o, list) and len(o) == i["temples"]},
    {"id": "R2", "text": "分出去的總和等於原本的香火值，一點都不能消失或多出來",
     "check": lambda i, o: sum(o) == i["total"]},
    {"id": "R3", "text": "每份都是整數，而且不能是負的",
     "check": lambda i, o: all(isinstance(x, int) and x >= 0 for x in o)},
    {"id": "R4", "text": "任兩間廟分到的差距最多 1 點",
     "check": lambda i, o: max(o) - min(o) <= 1},
    {"id": "R5", "text": "零頭先給排在前面的廟（前面的廟分到的不會比後面少）",
     "check": lambda i, o: all(a >= b for a, b in zip(o, o[1:]))},
]

EXAMPLES = [
    ({"total": 10, "temples": 3}, [4, 3, 3]),
    ({"total": 7, "temples": 7}, [1, 1, 1, 1, 1, 1, 1]),
    ({"total": 2, "temples": 5}, [1, 1, 0, 0, 0]),
]
```

只回傳一個 ```python 程式碼區塊。