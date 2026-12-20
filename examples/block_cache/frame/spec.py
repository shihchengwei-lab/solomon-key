HOOKS = """
def fits(others: int, size: int, capacity: int) -> bool
def victim(order: list[str]) -> str
"""
HOOK_DESCRIPTION = ("fits：快取裡其他區塊加起來是 others，新區塊大小是 size，容量是 capacity，回傳收不收得下。"
                    "victim：order 是所有鍵從最久沒用到最近用過的順序（不是空的），回傳要淘汰的鍵。")
FRAME_TEXT = [
    "區塊、使用順序、選中的鍵都由框架記；大小、個數、資料區塊數每次都從現有區塊現算，不另外記帳",
    "放入時框架算好其他區塊的總大小，問 fits 收不收；收下就整個換掉那個鍵的區塊，並移到最近用過",
    "取用命中時移到最近用過；選中時把順序交給 victim 挑；淘汰和直接移除都移除那個鍵現在的區塊、回傳它的大小",
]
