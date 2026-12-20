HOOKS = """
def over_capacity(count: int, capacity: int) -> bool
def victim(order: list[str]) -> str
"""
HOOK_DESCRIPTION = ("over_capacity：快取裡有 count 個條目、容量是 capacity，回傳是不是超過容量、要再淘汰一個。"
                    "victim：order 是快取裡的鍵，從最久沒用到最近用過（不是空的），回傳要淘汰的鍵。")
FRAME_TEXT = [
    "階段、快取順序、排好的刪除工作、待刪檔都由框架記；開著的索引不另外記，永遠等於快取裡的加上等刪除的",
    "載入時框架問 over_capacity 要不要淘汰，要就請 victim 挑一個；被挑中的離開快取、排刪除工作、檔案改名待刪",
    "清理器、還原失敗、關機、各階段能做什麼都由框架負責：失敗和關機一律清空快取和刪除工作，待刪檔留著",
]
