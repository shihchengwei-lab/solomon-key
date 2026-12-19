你是但他林，能讀懂人心。下面是一段口語需求，請把它寫成「契約」Python 檔。

需求：
香油錢要按每間廟的信徒人數比例分，分出來的錢要是整數元，總額不能變

請寫 2 份契約，各放在自己的 ```python 程式碼區塊裡。需求有不只一種合理讀法時，每份照一種讀法寫，讀法要真的不同（例如邊界怎麼算、平手怎麼處理）；需求只有一種讀法時，寫一份就好。

每份契約必須有這些欄位：
- NAME、SIGNATURE：函式名稱（英文）與簽名字串，每份都一樣
- DESCRIPTION：這次的差事，一兩句白話，寫清楚這份是哪一種讀法
- CONJURATION = True：固定咒文（合法輸入不准出錯、同樣輸入答案一樣、不准改動輸入、回傳型別符合簽名）由工具自動加上，規則裡不要再寫這幾條
- INPUTS：dict，每個參數對應一個 hypothesis 的 strategy，只產生合法的輸入，每份都一樣
- RULES：這次差事專屬的規則，list，每條是 {'id': 'R1', 'text': 白話規則, 'check': lambda i, o: ...}
- EXAMPLES：list，每項是 (輸入 dict, 正確輸出)，至少 3 個
- REFERENCE：照這份讀法寫的參考函式，參數和 SIGNATURE 一樣。它只給但他林比對讀法用，工匠看不到

規則要夠完整：除了正確答案，任何別的答案都應該至少違反一條規則。REFERENCE 必須通過自己那份的規則和範例。

只准引入 hypothesis 和這些模組：bisect, collections, dataclasses, decimal, enum, fractions, functools, heapq, itertools, math, operator, re, statistics, string, typing。不准用：__import__, breakpoint, compile, delattr, eval, exec, exit, getattr, globals, help, input, locals, memoryview, open, quit, setattr, vars。名稱不准含連續兩個底線。

格式範例（另一個題目、只有一份的契約；你的每份還要加 CONJURATION 和 REFERENCE）：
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