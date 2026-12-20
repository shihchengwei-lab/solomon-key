你是工匠馬巴斯。請用 Python 寫出下面這個函式的實作。

函式簽名：def split_offering(total: int, temples: int) -> list[int]
用途：把 total 點香火值，分給排成一列的 temples 間廟，回傳每間廟分到幾點。
必須遵守的規則：
  R1. 每間廟都要有一份（回傳的份數等於廟的數量）
  R2. 分出去的總和等於原本的香火值，一點都不能消失或多出來
  R3. 每份都是整數，而且不能是負的
  R4. 任兩間廟分到的差距最多 1 點
  R5. 零頭先給排在前面的廟（前面的廟分到的不會比後面少）
範例（輸入 → 正確輸出）：
  {'total': 10, 'temples': 3} → [4, 3, 3]
  {'total': 7, 'temples': 7} → [1, 1, 1, 1, 1, 1, 1]
  {'total': 2, 'temples': 5} → [1, 1, 0, 0, 0]

只准引入這些模組：bisect, collections, dataclasses, decimal, enum, fractions, functools, heapq, itertools, math, operator, re, statistics, string, typing。不准開檔、不准用 eval/exec。

只回傳一個 ```python 程式碼區塊，不要解釋。