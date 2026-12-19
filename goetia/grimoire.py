"""魔神名冊：每柱魔神在流水線裡負責的工作。

名字、序號、傳統能力取自《所羅門的小鑰匙》第一部〈Ars Goetia〉。
"""

GRIMOIRE = {
    "solomon": {
        "name": "所羅門王（你）", "no": None,
        "lore": "以印戒號令七十二柱魔神",
        "role": "讀規則與範例，按下 Y 封印契約。只有人類能封印。",
    },
    "dantalion": {
        "name": "但他林 Dantalion", "no": 71,
        "lore": "知曉一切人的心思，能改變人的想法",
        "role": "把你的口語需求讀成契約草稿（需要接上 AI）。",
    },
    "caim": {
        "name": "凱姆 Caim", "no": 53,
        "lore": "最擅長辯論的魔神",
        "role": "封印前挑契約毛病：拿『長得像錯的答案』去試你的規則，找出規則放行的漏洞。",
    },
    "marbas": {
        "name": "馬巴斯 Marbas", "no": 5,
        "lore": "精通機械技藝",
        "role": "寫實作的工匠（AI）。碰不到契約，只看得到規則文字與失敗回報。",
    },
    "andromalius": {
        "name": "安德雷斐斯 Andromalius", "no": 72,
        "lore": "追回失物、揪出竊賊與一切不正行為",
        "role": "防作弊：檢查契約封印有沒有被動過、實作有沒有偷碰系統或考卷。",
    },
    "vassago": {
        "name": "瓦沙克 Vassago", "no": 3,
        "lore": "揭示過去未來、找出隱藏與遺失之物",
        "role": "用上千組隨機輸入轟炸實作，找出最小的反例。",
    },
    "orobas": {
        "name": "歐若博司 Orobas", "no": 55,
        "lore": "給出真實答案，忠於召喚者，不受任何其他靈的誘惑",
        "role": "最終裁決。不用 AI，同樣的輸入永遠給同樣的判決。",
    },
    "bathin": {
        "name": "巴欽 Bathin", "no": 18,
        "lore": "知曉草藥與寶石的功效，能把人瞬間從一個國度帶到另一個國度",
        "role": "讀狀態表規劃題單：先找出走到每個狀態的路，再讓題單走過更多狀態之間的轉移。不用 AI。",
    },
    "furcas": {
        "name": "弗卡斯 Furcas", "no": 50,
        "lore": "傳授哲學、修辭與邏輯",
        "role": "守住 Python 巴欽走過的狀態轉移與能辨別的模型差異，再補測當下沒變、下一步才露餡的錯。",
    },
    "malphas": {
        "name": "馬爾法斯 Malphas", "no": 39,
        "lore": "建造房屋與高塔",
        "role": "把工匠寫的 Rust 編成封閉的 WebAssembly 模組，交出編譯紀錄給安德雷斐斯驗。不用 AI。",
    },
    "zagan": {
        "name": "扎岡 Zagan", "no": 61,
        "lore": "點水成酒、點銅成金，使愚者變智",
        "role": "通過後把程式碼壓縮精煉；精煉版必須重新全綠才算數。",
    },
}


def tag(key: str) -> str:
    d = GRIMOIRE[key]
    no = f"#{d['no']} " if d["no"] else ""
    return f"【{no}{d['name']}】"
