你是工匠馬巴斯。請用 Python 寫出下面這個函式的實作。

函式簽名：def shrink_code(code: str) -> str
用途：扎岡的精煉器，不用 AI：code 是一段已經通過檢查的 Python 程式碼（一個或幾個函式，可能有 import）。回傳一段行為完全一樣、但語法節點更少的程式碼。只做保證安全的刪減，例如：刪掉沒用到的 import、刪掉 return 或 raise 後面永遠跑不到的程式、刪掉多餘的 pass、把 if True / if False / while False 化簡、把只用一次的暫存變數代回去、把常數算式先算好。凡是可能改變結果、例外或副作用的改寫都不准做（例如有呼叫函式的那一行不能因為結果沒用到就刪掉）。沒有能安全刪減的地方時，原樣回傳輸入的字串。
必須遵守的規則：
  R1. 回傳的是語法正確的 Python 程式碼字串
  R2. 語法節點數不會比原本多
  R3. 原本最外層的每個函式都還在，名稱和參數都沒變，也沒有多出新的
  R4. 不引入原本沒有的模組
  R5. 行為不變：用同一串呼叫去跑原本和新的程式碼，每次的回傳值和例外種類都一樣
  R6. 節點數沒有變少時，要原樣回傳輸入的字串，一個字都不改
範例（輸入 → 正確輸出）：
  {'code': 'def f(x):\n    return x + 1\n'} → 'def f(x):\n    return x + 1\n'
  {'code': 'def g(a, b):\n    return a * b\n'} → 'def g(a, b):\n    return a * b\n'
另外還有一個固定題庫評分（你看不到題目）：
  固定題庫有三種程式：16 段有多餘部分、可以安全縮短的程式；11 個陷阱，看起來能刪，其實刪了回傳值或例外就會變；8 段保留題只記分。每一段都會用一串固定的呼叫比對前後行為。門檻：全部 35 段一段都不准弄壞（行為、函式名稱與參數都要一樣，沒變短就要原樣回傳），而且 16 段可縮短的程式裡至少要真的縮短 12 段。同一段程式精煉兩次結果要一模一樣。

只准引入這些模組：bisect, collections, dataclasses, decimal, enum, fractions, functools, heapq, itertools, math, operator, re, statistics, string, typing。不准用這些內建功能：__import__, breakpoint, compile, delattr, eval, exec, exit, getattr, globals, help, input, locals, memoryview, open, quit, setattr, vars。任何名稱或屬性都不准含有連續兩個底線（例如 __name__、__class__），也不准用 global / nonlocal。

只回傳一個 ```python 程式碼區塊，不要解釋。