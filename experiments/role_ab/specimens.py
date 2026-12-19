"""Three pure-function contracts for the role-only pilot."""
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Specimen:
    name: str
    arg: str
    brief: str
    strategy: str
    examples: tuple
    reference: Callable


def stock(ops):
    answer = []
    for item in sorted({code for _, code, _ in ops}):
        stock = 0
        times = sorted({t for t, code, _ in ops if code == item})
        for minute in times:
            stock = max(0, stock + sum(q for t, code, q in ops if t == minute and code == item))
        if stock > 0:
            answer.append((item, stock))
    return answer


def bay(bookings):
    valid = [(s, e, n) for s, e, n in bookings if s < e and n > 0]
    if not valid:
        return 0, None
    return max((sum(n for s, e, n in valid if s <= t < e), -t) for t, _, _ in valid)[0], min(
        (t for t, _, _ in valid),
        key=lambda t: (-sum(n for s, e, n in valid if s <= t < e), t),
    )


def rehearsal(events):
    result = []
    for code in sorted({item for _, item, _ in events}):
        state = "idle"
        for minute in sorted({t for t, item, _ in events if item == code}):
            actions = [act for t, item, act in events if (t, item) == (minute, code)]
            if "cancel" in actions:
                state = "cancelled"
                continue
            for action in actions:
                if action == "start" and state in ("idle", "finished", "cancelled"):
                    state = "running"
                elif action == "pause" and state == "running":
                    state = "paused"
                elif action == "resume" and state == "paused":
                    state = "running"
                elif action == "finish" and state == "running":
                    state = "finished"
        result.append((code, state))
    return result


SPECIMENS = (
    Specimen("stock_levels", "ops",
             "def stock_levels(ops: list[tuple[int, str, int]]) -> list[tuple[str, int]]\n"
             "每筆輸入是 (分鐘、品項、增減量)，可以亂序，也可以完全重複；重複筆要算。每個品項初始有 0 件。依分鐘遞增處理，同一分鐘同一品項的所有增減量先相加，再對當前存量加上淨變動，若為負則歸零。不同分鐘的短缺不累積。最後依品項字串遞增回傳 (品項、存量)，只包含正存量，不得修改輸入。輸入全部合法，最多 200 筆。例：[(2,'x',1),(1,'x',-4),(1,'x',2)] 應為 [('x',1)]。空輸入應為 []。不使用外部套件。",
             "st.lists(st.tuples(st.integers(-5, 8), st.sampled_from(['x','x0','甲','']), st.integers(-30,30)), max_size=30)",
             ([], [(2,"x",1),(1,"x",-4),(1,"x",2)], [(0,"A",-1),(0,"A",4),(0,"A",4)],
              [(2,"甲",8),(3,"甲",-9),(4,"甲",1)], [(0,"a",2),(0,"b",1),(0,"b",-1)],
              [(0,"x",2)] * 200, [(t,"x", -3 if t < 0 else 2) for t in range(-40,30)]), stock),
    Specimen("bay_load", "bookings",
             "def bay_load(bookings: list[tuple[int, int, int]]) -> tuple[int, int | None]\n"
             "每筆是 (開始、結束、車位數)，整數；有效時段須開始 < 結束且車位數 > 0，否則忽略。所有有效時段為左閉右開；任一整數時間的負載為當下所有有效訂單的車位數總和。回傳 (最高負載、最早達到該負載的整數時間)。若無有效訂單，回傳 (0, None)。可含負時間、重複訂單和很大的時間間隔，最多 200 筆，不得修改輸入。例：[(0,2,2),(2,4,2),(1,2,1)] 應為 (3,1)。不使用外部套件。",
             "st.lists(st.tuples(st.integers(-10,10),st.integers(-10,10),st.integers(-2,12)), max_size=35)",
             ([], [(0,2,2),(2,4,2),(1,2,1)], [(2,2,3),(3,-1,1),(0,10,0)],
              [(3,4,2),(-9,-8,2)], [(-10**15,10**15,2),(0,1,3)],
              [(0,3,1),(3,6,1)], [(0,9,4)] * 200), bay),
    Specimen("rehearsal_status", "events",
             "def rehearsal_status(events: list[tuple[int, str, str]]) -> list[tuple[str, str]]\n"
             "每筆是 (時間、節目 ID、動作)，動作只有 start、pause、resume、finish、cancel。按時間遞增處理，時間相同依原輸入次序，但同一 ID 只要該時間有 cancel，就忽略該 ID 在同一時間的所有其他動作，直接設為 cancelled。未出現的 ID 初始為 idle。start 只可從 idle、finished 或 cancelled 轉 running；pause 只可從 running 轉 paused；resume 只可從 paused 轉 running；finish 只可從 running 轉 finished；其餘動作不影響狀態。回傳所有曾出現 ID 的最終狀態，按 ID 遞增；輸入合法、最多 200 筆，不得修改輸入。例：[(1,'x','pause'),(0,'x','start'),(1,'x','finish')] 回傳 [('x','paused')]。不使用外部套件。",
             "st.lists(st.tuples(st.integers(-3,4),st.sampled_from(['x','y','甲','']),st.sampled_from(['start','pause','resume','finish','cancel'])), max_size=35)",
             ([], [(1,"x","pause"),(0,"x","start"),(1,"x","finish")],
              [(0,"x","cancel"),(0,"x","start"),(0,"y","start"),(0,"x","resume")],
              [(0,"x","start"),(1,"x","finish"),(1,"x","start")],
              [(0,"x","resume"),(0,"y","finish")],
              [(2,"x","start"),(1,"x","cancel"),(2,"x","pause"),(2,"x","resume")],
              [(0,"x","start"),(0,"x","pause")] * 100), rehearsal),
)
