HOOKS = """
def stage_index(thresholds: tuple[int, ...], value: int) -> int
def may_switch(deities: tuple[str, ...], current: str, target: str, switched_today: bool) -> bool
"""

HOOK_DESCRIPTION = (
    "工匠只寫兩個小函式，都是純函式，只能用傳進來的參數。"
    "stage_index：thresholds 是四個由小到大的門檻（依序聞願、收契、虔信、同行），value 是一位神明的虔誠度；"
    "回傳 value 到達（大於或等於）了幾個門檻，是 0 到 4 的整數。0 是初應，4 是同行。"
    "may_switch：deities 是玩家有的神明（依名單順序），current 是目前的隨行，target 是想換成的神明，"
    "switched_today 表示今天是否已經成功換過一次；回傳這次換隨行能不能成功（True 或 False）。"
    "能成功的條件是：今天還沒換過、target 在名單上、target 不是目前的隨行；三個都成立才回傳 True。"
    "不要定義名稱是 start、walk、switch、new_day、companion、devotion、stages 或以 _frame 開頭的東西，"
    "那些是框架的，會被框架蓋掉。"
)

FRAME_TEXT = [
    "框架決定狀態只記五樣東西：門檻、神明名單、目前隨行、每位神明的虔誠度（一個數字）、今天換過隨行了沒。不記日數、次數、陪伴紀錄、階段快取。",
    "開始時：隨行是名單第一位，每位神明虔誠度 0，今天還沒換過。",
    "走路：步數小於 0 丟 ValueError，什麼都不變；否則把步數整個加到目前隨行，回傳加完後的虔誠度。其他神明、隨行都不動。",
    "換隨行：問工匠的 may_switch 能不能換；不能就丟 ValueError，什麼都不變；能就只把隨行換掉、記下今天換過了，回傳新隨行，虔誠度不動。",
    "過一天：只把「今天換過了」清掉，隨行和虔誠度都不動。",
    "查詢：隨行和虔誠度直接照狀態回答；階段每次查都用工匠的 stage_index 現算，再換成階段名稱（初應、聞願、收契、虔信、同行）。",
    "每一步都產生新的狀態，不改舊的；工匠的小函式只拿到門檻、名單這類不能改的複本。",
    "工匠的小函式回傳格式不對（stage_index 不是 0 到 4 的整數、may_switch 不是 True/False）時，框架直接報錯，不會默默接受。",
]
