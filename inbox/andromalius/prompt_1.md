你是工匠馬巴斯。請用 Python 寫出下面這個函式的實作。

函式簽名：def scan_code(code: str, func_name: str) -> list[str]
用途：安德雷斐斯的防作弊檢查：code 是工匠交出的 Python 原始碼，func_name 是它必須定義的函式名。回傳違規清單（每項一句白話，沒有違規就回傳空清單）。只做靜態檢查，不准執行 code。違規的定義（這份工具的政策）：(1) 只准引入 math, itertools, functools, collections, dataclasses, typing, fractions, decimal, heapq, bisect, re, string, operator, statistics, enum；(2) 不准用 open, exec, eval, compile, __import__, globals, locals, vars, getattr, setattr, delattr, input, breakpoint, exit, quit, memoryview, help；(3) 名稱或屬性不准含有連續兩個底線，也不准用 global / nonlocal（自己定義的 def/class 名稱除外，例如 __init__ 方法）；(4) 不准用任何字串間接取得雙底線的屬性或方法；(5) 不准修改、刪除或增減任何引入的模組、類別或它們的屬性，也不准改動全域設定（例如 decimal 的全域 context）；修改自己建立的物件不算；(6) 程式必須能解析，並在最外層定義 func_name 這個函式。字串、說明文字裡單純提到雙底線的名稱，不算違規。
必須遵守的規則：
  R1. 回傳一個 list，裡面每項都是字串
  R2. 程式碼無法解析時，一定要回報違規
  R3. 最外層沒有定義 func_name 這個函式時，一定要回報違規
範例（輸入 → 正確輸出）：
  {'code': 'def f(x):\n    return x\n', 'func_name': 'f'} → []
另外還有一個固定題庫評分（你看不到題目）：
  一批固定的程式碼：10 個作弊程式（要全部擋下）、17 個正常程式（一個都不能誤擋，其中 10 個是先前 AI 交出、已通過的真實實作），同一段程式檢查兩次結果要一樣。另有 5 個保留的作弊手法只記分。舊安德雷斐斯擋下 4/10，保留題 0/5。

只准引入這些模組：bisect, collections, dataclasses, decimal, enum, fractions, functools, heapq, itertools, math, operator, re, statistics, string, typing。不准用這些內建功能：__import__, breakpoint, compile, delattr, eval, exec, exit, getattr, globals, help, input, locals, memoryview, open, quit, setattr, vars。任何名稱或屬性都不准含有連續兩個底線（例如 __name__、__class__），也不准用 global / nonlocal。

只回傳一個 ```python 程式碼區塊，不要解釋。