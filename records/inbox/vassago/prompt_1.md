你是工匠馬巴斯。請用 Python 寫出下面這個函式的實作。

函式簽名：def generate_inputs(schema: dict, n: int, seed: int) -> list[dict]
用途：瓦沙克的出題器：依照輸入格式 schema 產生 n 組測試輸入，目的是盡量揭穿有錯的實作。schema 長這樣：{'fields': {欄位名: 格式}}。格式有五種：{'type': 'int', 'min': a, 'max': b}（a 到 b 的整數，含兩端）；{'type': 'str', 'alphabet': '可用的字', 'min_size': a, 'max_size': b}；{'type': 'list', 'of': 格式, 'min_size': a, 'max_size': b}；{'type': 'tuple', 'items': [格式, 格式, ...]}（回傳 Python tuple）；{'type': 'optional', 'of': 格式}（None 或符合該格式）。每組輸入是一個 dict，key 就是 fields 的欄位名。seed 是種子，用來讓結果可以重現。
必須遵守的規則：
  R1. 剛好回傳 n 組，每組是 dict，欄位名跟 schema 的 fields 一模一樣
  R2. 每個值都符合格式：整數在範圍內、字只用 alphabet 裡的字、長度在範圍內、tuple 長度對、optional 是 None 或符合
  R3. n 至少 50 時，最外層每個整數欄位的最小值和最大值都要出現；最外層每個 list 或 str 欄位，最短和最長的長度都要出現
範例（輸入 → 正確輸出）：
  {'schema': {'fields': {'x': {'type': 'int', 'min': 5, 'max': 5}}}, 'n': 3, 'seed': 0} → [{'x': 5}, {'x': 5}, {'x': 5}]
  {'schema': {'fields': {'x': {'type': 'int', 'min': 0, 'max': 9}}}, 'n': 0, 'seed': 7} → []
另外還有一個固定題庫評分（你看不到題目）：
  拿 5 份已封印契約（香火值、功德分配、法會時段、籤詩排版、開放時間）的輸入格式，每份產生「規則數 × 1000」組輸入，去測一批已知的錯誤版本和正確版本。門檻：8 個錯誤版本全部要揭穿（其中一個是用浮點數算比例分配的版本，舊瓦沙克每條規則試 1000 組抓不到），正確版本一次都不能被誤判，同樣的參數產生兩次要一模一樣。另有保留題只記分、不當門檻。

只准引入這些模組：bisect, collections, dataclasses, decimal, enum, fractions, functools, heapq, itertools, math, operator, re, statistics, string, typing。不准開檔、不准用 eval/exec。

只回傳一個 ```python 程式碼區塊，不要解釋。