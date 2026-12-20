你是工匠馬巴斯。請用 Python 寫出下面這個函式的實作。

函式簽名：def propose_alternatives(value) -> list
用途：凱姆的提案器：value 是某份契約範例裡的「正確答案」（可能是整數、布林、字串、None、或由它們組成的 list / tuple，可以巢狀）。回傳一批『看起來像、但不一樣』的別的答案。凱姆會拿這些答案去試契約的規則：如果某個別的答案也能通過全部規則，就代表契約少寫了規則。所以提案要盡量涵蓋各種『規則可能沒想到』的變化。
必須遵守的規則：
  R1. 回傳一個 list
  R2. 最多 500 個提案
  R3. 每個提案都和原本的 value 不同（用 == 比較）
範例（輸入 → 正確輸出）：
另外還有一個固定題庫評分（你看不到題目）：
  從香火值、功德分配、法會時段、籤號格式化、拆疏文名單五份契約，每次拿掉一條規則，用你的提案去試範例：只要某個提案和範例答案不同、卻能通過剩下的規則，就算揭穿漏洞。五份契約共 22 個「拿掉一條規則」的情況，門檻是至少揭穿 19 個（第三代凱姆揭穿 18 個）。同一個 value 提案兩次要一模一樣。另有兩份契約當保留題，只記分。

只准引入這些模組：bisect, collections, dataclasses, decimal, enum, fractions, functools, heapq, itertools, math, operator, re, statistics, string, typing。不准用這些內建功能：__import__, breakpoint, compile, delattr, eval, exec, exit, getattr, globals, help, input, locals, memoryview, open, quit, setattr, vars。任何名稱或屬性都不准含有連續兩個底線（例如 __name__、__class__），也不准用 global / nonlocal。

只回傳一個 ```python 程式碼區塊，不要解釋。

上一版沒有通過，原因如下：
- 題庫：只揭穿 17 個漏洞，門檻是 19 個

更早幾次也被擋過的原因（別再犯）：
- 題庫：只揭穿 16 個漏洞，門檻是 19 個