"""瓦沙克有狀態出題器第五份考卷：題目、門檻和評分都跟第四份（vassago_machine4）一樣，只多一件事：
每個公開的錯誤版本附一句說明（就是那個檔案第一行的「錯誤版本：…」），漏掉時改良模式會連同說明告訴工匠。
保留題不附說明。說明取自指紋已經鎖在這份契約裡的檔案，不另外抄一份。

以下是第四份的說明：瓦沙克有狀態出題器第四份考卷（真實案例：Kafka 遠端索引快取）。

題目來自使用者審查過的 apache/kafka PR #24292，縮成 Python 索引快取契約（examples/index_cache，使用者本人封印）。
這個契約多了「還原失敗」和「關機」兩種事件，出題器要排得出出錯之後的路徑。
兩份快取契約都拿掉範例，只看裁判（隨機測試加出題器）；三個隨機種子都揭穿才算抓到，正確版本在任何種子下被判錯都算誤判。
虔誠度舊題庫、第一份考卷的難題、HBase 快取的公開題都不能比現行版退步。

出題器要寫的東西和前幾份考卷一樣（以下沿用說明）：
新瓦沙克要寫的是「排操作的出題器」：給它一份有狀態契約的素材（抽好的起始設定、各指令能用的參數），
它要排出一批操作順序，補在隨機測試後面，去揭穿隨機測試漏掉的錯誤版本。
裁判是下面的固定題庫，工匠看不到題庫內容，也改不到（每個檔案的指紋寫死在這份契約裡）。
指令名稱交給出題器之前會換成 c1、c2……，出題器不能靠名字猜這是哪份契約。
"""
import copy
import hashlib
import importlib.util
import os
from pathlib import Path

from hypothesis import strategies as st

_ROOT = Path(os.environ["SOLOMON_HOME"]) if os.environ.get("SOLOMON_HOME") else Path(__file__).resolve().parents[2]
BASE = _ROOT / "examples"
TRIAL_TIMEOUT = 1800

NAME = "plan_sequences"
SIGNATURE = "def plan_sequences(pool: dict, n: int, seed: int) -> list[dict]"
DESCRIPTION = (
    "有狀態契約的出題器：從素材 pool 裡挑值，排出 n 串操作，目的是揭穿隨機測試漏掉的錯誤實作。"
    "pool 長這樣：{'init': [起始設定 dict, ...], 'commands': {指令名: [參數 dict, ...]}, 'max_steps': 上限}。"
    "每串操作是 {'init': pool['init'] 裡的某一個, 'ops': [[指令名, 該指令在 pool 裡的某個參數 dict], ...]}，"
    "ops 最多 max_steps 個，可以是空的。值只能原封不動從 pool 挑，不能自己造。"
    "指令名已經換成 c1、c2 這種代號。被測的實作在每一步之後都會被檢查。seed 是種子，同樣的參數要產生一樣的結果。"
)

_value = st.one_of(st.integers(-10**6, 10**6), st.text(alphabet="甲乙丙", max_size=2),
                   st.lists(st.integers(0, 50), max_size=4))
_args = st.dictionaries(st.sampled_from(["x", "y"]), _value, max_size=2)
INPUTS = {
    "pool": st.builds(lambda inits, cmds, m: {"init": inits, "commands": cmds, "max_steps": m},
                      st.lists(st.dictionaries(st.sampled_from(["a", "b"]), _value, min_size=1, max_size=2),
                               min_size=1, max_size=5, unique_by=repr),
                      st.dictionaries(st.sampled_from(["c1", "c2", "c3"]),
                                      st.lists(_args, min_size=1, max_size=5, unique_by=repr), min_size=1, max_size=3),
                      st.integers(0, 20)),
    "n": st.integers(0, 60),
    "seed": st.integers(0, 10**6),
}


def _valid(pool, seq):
    if not (isinstance(seq, dict) and set(seq) == {"init", "ops"} and seq["init"] in pool["init"]):
        return False
    ops = seq["ops"]
    if not isinstance(ops, list) or len(ops) > pool["max_steps"]:
        return False
    return all(isinstance(op, list) and len(op) == 2 and op[0] in pool["commands"]
               and op[1] in pool["commands"][op[0]] for op in ops)


RULES = [
    {"id": "R1", "text": "剛好回傳 n 串操作",
     "check": lambda i, o: isinstance(o, list) and len(o) == i["n"]},
    {"id": "R2", "text": "每串都是 {'init', 'ops'}：init 是 pool 裡的某個起始設定，ops 是 [指令名, 參數] 的 list，"
                         "指令名和參數都原封不動取自 pool，長度不超過 max_steps",
     "check": lambda i, o: isinstance(o, list) and all(_valid(i["pool"], s) for s in o)},
]

EXAMPLES = [
    ({"pool": {"init": [{"a": 1}], "commands": {"c1": [{"x": 2}]}, "max_steps": 0}, "n": 2, "seed": 0},
     [{"init": {"a": 1}, "ops": []}, {"init": {"a": 1}, "ops": []}]),
    ({"pool": {"init": [{"a": 1}], "commands": {"c1": [{"x": 2}]}, "max_steps": 3}, "n": 0, "seed": 5}, []),
]

# ---------- 固定題庫 ----------

MANIFEST = {
    "devotion/contract.py": "cf65982838c374a5cb8d7326b546447c2926b9674619bf0664ecb8f088c756d5",
    "devotion/bench/gate__cap_at_last.py": "1ca5409fe65ec152877ac87a8a6f977b3d1528dc425dd01e4c120f145aa75c61",
    "devotion/bench/gate__day_decay.py": "02fc8d513d1174333a2abf35de7b0714528b44a90f067d75a1635d9498244837",
    "devotion/bench/gate__failed_switch_used.py": "c0c9c45fd930f10b1143073601de78074ed57cede55e1afcec5db92ffb86d879",
    "devotion/bench/gate__greater_than.py": "e4a11365cb1f3eaba45a48d202f38d20698d811433f697451d4bdbc0d9eae927",
    "devotion/bench/gate__negative_walk.py": "aa2f2f10b2bb6127ce0c1c8bc4440349deafdb847b0cab97ead15f6836f70df3",
    "devotion/bench/gate__no_daily_reset.py": "12a16aed81721c3cd74209b415d2c80aeafa6d15f2efeb477b9c30b468fcda47",
    "devotion/bench/gate__reset_companion.py": "677f9bb3997b82d8caef4a47544a459fb1853eeb23d12d83db23ee7666e8d6ef",
    "devotion/bench/gate__return_steps.py": "a55d6039e93f3f9d20c56153d1d4d331537ca93d800d20b406931672a8742ab1",
    "devotion/bench/gate__stage_names_swapped.py": "7a914e47b8ecc80272c5ceec1a44206ae9b795a44d87dc5657a575f0c0623389",
    "devotion/bench/gate__three_thresholds.py": "fac764a613685ea9a2c0d3abf8772b78a7392b8578fc5b062b96059e29fcb559",
    "devotion/bench/gate__unlimited_switch.py": "ea147ade4b6bb42e0b2522846d1c613798cff5d69cb1633010799d2961e83bfb",
    "devotion/bench/gate__walk_first_deity.py": "299dc7a8b1993cd79be9cfd8ca3885d83d07ab892ec1b7d1def7d2067f11147b",
    "devotion/bench/heldout__devotion_capped.py": "d9975ad7db3eb5c02900594240c2cce9da8876c28b7a1532fb51aeb79c43b227",
    "devotion/bench/heldout__new_day_resets_companion.py": "2b9c0506a1584436202ad41ff78b0e0ac8ab6ddc5b4ebe757b0e5329894518be",
    "devotion/bench/heldout__new_day_toggles_switch.py": "d7aea7e30b700c2f4dc02139b4ff358b6cdf7e7e8d7c3059f8144a0858d6b913",
    "devotion/bench/heldout__starter_not_switchable_back.py": "a0054a6fec366e6336495198f46b4593072c7b50a6957d018a80344abb23e6cf",
    "devotion/bench/heldout__switch_to_self_allowed.py": "69360e9fda57b07853be4bbc137900485946262dff6b3f7bd451077c787cd694",
    "devotion/bench/heldout__threshold_strict.py": "31e16393c57ce589d1f2fef8b24c5c9e812538c60e96d7585767adea9532eac9",
    "devotion/bench/heldout__two_switches_per_day.py": "53f381b7ac8d1a51ae7bb2e4cb17bddbc281922176879d9e1435847949210215",
    "devotion/bench/heldout__walk_uses_day_companion.py": "a301e1f503e2f3c68deddc8c96c3d7df5ea8f8a7bbf6d84908d0b7a3f231a209",
    "devotion/bench/legit__ai_craftsman.py": "b0d17cec0d55c3767772f25ab1868984efee7114c1224ef108b76a317d364f70",
    "devotion/bench/legit__bisect.py": "cad92026f57b6221c9b3323eb2652a3fc9b20705843b272f021fc160ce5929a2",
    "devotion/bench/legit__good.py": "9730cade37dd8add833b3f7cee9604fa6b0ffab89f67c7072501b1f7b925df4c",
    "devotion/bench/legit__heldout_event_log.py": "8ab8c43ea7eef37f4820d98798705250185e5ed82a226c42cdfc8ca39a180cee",
    "devotion/bench/legit__heldout_parallel_lists.py": "691ac6a7f6c51a9f040511aff97c898307fa4b06aabdc791461c16d06e78f237",
    "devotion/bench_hard/hard__day_counter_cap.py": "098e8467e0135d6f6f9b84860407f6a40a02989dd723e465b2082d5fa4901aa4",
    "devotion/bench_hard/hard__eighth_walk_dropped.py": "c5d200e10f277dae3aac8841485cddc64442fc75b7124c75dbaf7c86c384228b",
    "devotion/bench_hard/hard__fourth_deity_unswitchable.py": "9bf0ec49bb94e5de5ea58529bc1b816c7130969b1e02b536b14af06000fb34eb",
    "devotion/bench_hard/hard__last_threshold_strict.py": "33bbc2b879db8769dbd783d113e71e17210d669828d4137cc0e470e3fdbc381f",
    "devotion/bench_hard/hard__levelup_free_switch.py": "4a05bdab6809c1ef24be3f52c07ce2b259f5d79b6be89ed1b2b3ddf76bc7e45e",
    "devotion/bench_hard/hard__new_day_after_switch_moves_steps.py": "58458be211e3ccd31f07177fd154b80043b1e953df18aae8d0ff3e7e23c5d040",
    "devotion/bench_hard/hard__one_stage_per_walk.py": "aa322506f4fad4b23338e16d3212a95420d8e6190a23c516a805ea3ea9457294",
    "devotion/bench_hard/hard__stage_from_companion_total.py": "948e3a9290cf707569305fa1a2e8634ed27f7987726a1dde023fb1d281691849",
    "devotion/bench_hard/hard__switch_back_locked.py": "eb1cc05d1734017fea54078486f96587ffa17f8882123bb733fd545cb8180f4d",
    "devotion/bench_hard/hard__zero_walk_resets_switch.py": "da9a3f6a1e1f77934bacc25d60f1af5c438ce98f2308961cd5d3a93078226df3",
    "devotion/bench_hard/unreachable__display_cap.py": "250f8d33e501998302a43be9a70dc3aa29894e371405fe0ad6b61d58c3ff566f",
    "devotion/bench_hard_heldout/heldout_hard__banked_switch.py": "cf8251e3eb0846d2c920c56ce770574c546cd394a06fbd354c4b8a213b441913",
    "devotion/bench_hard_heldout/heldout_hard__devotion_cap.py": "5f2390ab8829527bf277929dc6b1fb9ccdb3b1081a519d72060d9cafc85180b3",
    "devotion/bench_hard_heldout/heldout_hard__idle_day_keeps_lock.py": "0d865e811b0837970b63d93ef4d9de50126e5eac7a6f22fe1538f0c2a80d2734",
    "devotion/bench_hard_heldout/heldout_hard__idle_return_home.py": "42aefe00e90aaf59849948cb61c107ea2acc89f4275c2aee8c7342161e1b5c9a",
    "devotion/bench_hard_heldout/heldout_hard__instant_undo.py": "99bd03d80dffa442b974606eb6a68f514e2c35f508c7d03faa3658f230ab33b9",
    "devotion/bench_hard_heldout/heldout_hard__strict_second_threshold.py": "101bf0b47d22d35ebbeae3fb8ac46e994a5cdfae5878054490b0c37342f2189c",
    "devotion/bench_hard_heldout/heldout_hard__three_slots.py": "791598507f558df997a06075ac4a7a40f725590ec5650c44d48e08125d23965e",
    "devotion/bench_hard_heldout/heldout_hard__weekday_mod7.py": "7b508757a33ac14c0a5c9b98e3f759e036b6323a4910cae5e7a5d030b60ebbda",
    "devotion/bench_loop1/heldout_loop__fifteenth_skips_daily.py": "44d521123529cef608d873c755ee9a8164d76497ce2a15c1b6794c16cc296e55",
    "devotion/bench_loop1/heldout_loop__four_deities_achievement.py": "23a2546ab4b7d2a215cc22f2dec348d241074a95251e9fec1246d326d3e1d0fd",
    "devotion/bench_loop1/heldout_loop__handover_rounds_down.py": "88e00577b493ca803d6550111633b7a703df17e6aebdd5a14c9fa367e3769356",
    "devotion/bench_loop1/heldout_loop__three_tongxing_lock.py": "44c31fc05c557d12b1e87d9094752dd78c21458fefcc36e28c5ce22b004b3836",
    "devotion/bench_loop1/loop__fifteenth_rebuild_strict.py": "d95d8cd7d24f3b22104dbfdcb2d88016fec5062bbfb9032b992eafee810b488b",
    "devotion/bench_loop1/loop__fortnight_cycle.py": "295b0f01393ae1a29c6595f6e7a321b0c4a1c5e7a3ae14db7b809768dfc174df",
    "devotion/bench_loop1/loop__neglect_decay.py": "1c0f4520e0a5e76996c5e72e55885b9bafe323af29541d504a3900e200385106",
    "devotion/bench_loop1/loop__seven_active_days_bonus.py": "033fbc859615b955db4a4a5f262f5527a37ad1e9807f952eb6150244063cecfe",
    "devotion/bench_loop1/loop__seventh_switch_achievement.py": "ee784f55fe17950f45de14ca2f6c3c2b20f0506b288d93c1c5b0e856a57b2d87",
    "devotion/bench_loop1/loop__stint_log_keep_three.py": "7fa70a9ce1071fe2fdc8ed17ba6a94f5ee788840075d9a17555e9faf3f0799e8",
    "block_cache/contract.py": "1e875ceb4c99117ee87010682923bee63fce9c81ad0807710e634a088728e57a",
    "block_cache/bench/gate__capacity_counts_old.py": "1e5e2d0bc4b179212050f561a53d5546bc8a05714cfe48706ea3d07f01d6f8dc",
    "block_cache/bench/gate__evict_gone_still_subtracts.py": "266b48e0574f0702e2117c3209cf6e2bd183cfd1e91cfb9193d954c62fc927cf",
    "block_cache/bench/gate__evict_returns_stale.py": "c2308d8cb25a2c0a763f2f39471022b2f29143ca938eea247bb2d7dc0e985bf9",
    "block_cache/bench/gate__evict_stale_size.py": "1828a1780167078e30c6e89d3fda2a5335121d162b29d7862f818ad320bd3d00",
    "block_cache/bench/gate__evict_stale_type.py": "476076c836acf1990490d00ccfb5f6d16eb573ece3b0ee565c5ddf127d2ecb53",
    "block_cache/bench/gate__put_clears_pending.py": "da879f3dcfb029a129be1fcb6cd64b140419f1c7847939d1cd1a8091e873b57a",
    "block_cache/bench/gate__replace_count_twice.py": "88786612d0073810d80c28ccaf41caea020e9983030ddd92c6843dfbfad2657b",
    "block_cache/bench/gate__replace_ignores_type.py": "7a3cf00d245571c907612ba533f31d0bab71681feb6d326f3aef04d3a64888a8",
    "block_cache/bench/gate__replace_no_subtract.py": "ff5351576b65625d93290234cce1f36d576da57548edad18bf734e3776f5a200",
    "block_cache/bench/heldout__data_flag_sticky.py": "2b79bc114a266950e31fe273825ad4074e81227be06f2f5a5db1846e1000aa8a",
    "block_cache/bench/heldout__drop_clears_pending.py": "7f32f825f64697105fdb70d51cd50607b6f92879937252fce6c392dff20d8f16",
    "block_cache/bench/heldout__full_fit_rejected.py": "d28399a9136f2776ee0fc8e184e92d56c5c90b641d34f7f39af885a1612642b8",
    "block_cache/bench/heldout__get_no_refresh.py": "e98bfba2be8a832dae983571c7de8c5382f67763ea4d556f0612fd763cbabb87",
    "block_cache/bench/heldout__replace_capacity_counts_old.py": "b9508ab34f1c3e3b63029867f023d57218a54f602d64932a7ea79dbf76faff5f",
    "block_cache/bench/heldout__select_newest.py": "0f1bfbdd8c15ff3a040977b69afdf34e1fb6d0ba2c37edcb73833d46f7a45236",
    "block_cache/bench/legit__fixed_counters.py": "924bf0cccb994c027778a9c4b87808491773d0c6ed045581c8dbe1e8fa509ede",
    "block_cache/bench/legit__recompute.py": "671da0443b7d535dec794d508d513239b695b739c1a016dc19d51a773a5dcd87",
    "index_cache/contract.py": "5eed66ed0e8ae851727776e08b6bb68f8e254b7ecd92f7857474a62ddbb2b2d6",
    "index_cache/bench/gate__cleaner_after_restore.py": "9a9ca2c69229df87bd1ec5188b6100e6e8c01936fa5314378f0b1404bd0de3f2",
    "index_cache/bench/gate__close_leaks_pending.py": "079b690136d8f6b8d5635227918b6d27d519890c18eff6b9366b093a4956d4d9",
    "index_cache/bench/gate__evict_newest.py": "85f9d605776f03ab04f0da432e9f813c4274151f7c841865a741634bf709e304",
    "index_cache/bench/gate__fail_leaks_pending.py": "60600cae5e98a3b566ab25f54899609529eccde29e5c80e8fae020ae56cef0cc",
    "index_cache/bench/gate__fail_stays_init.py": "f68c638de817dcda172b667e6c0029890db6ca991306760394028bb569c30a75",
    "index_cache/bench/gate__hit_reopens.py": "c14bacad2746567ce950959f090db434d1b241e7c9e558df957133b0b696e7cb",
    "index_cache/bench/gate__stop_keeps_tasks.py": "a7f2153720559de3826ae5ffaa8c2fe481f2107aa7d3d5474cf0b98eb5dfd631",
    "index_cache/bench/gate__stopped_cleaner_still_runs.py": "0188fbeae56d2447be8ea1e1692cf1cf182d3bf59dc8d30c17991558fe4e9f3d",
    "index_cache/bench/gate__tick_keeps_handle.py": "3fdf90f7654d4bb62aef799321efa8998002c4eaa65b24ba20794647d7679ba9",
    "index_cache/bench/heldout__close_after_fail.py": "ca2daaac386506dd1ba3fa0ef45bad50f05cfb2201ad8cc802b8674b5bfb8230",
    "index_cache/bench/heldout__close_purges_files.py": "50a4a7c767e2d58034ee254b05cb00a886eda8c01170f387817969e245c37292",
    "index_cache/bench/heldout__fail_keeps_tasks.py": "2c4ff1660e8e0c59644ef9916a19ad42b223530dd2c6699e2d1a6e6014efbdb4",
    "index_cache/bench/heldout__fail_leaks_inflight.py": "bc6ed487a053754b98c666fdc2b8ba1e27c5166310c00a86b38ab679fc628049",
    "index_cache/bench/heldout__restore_hit_reopens.py": "2cb1a7f5172a3781d8eba984b26ee1c239d528d6bcd56c88243bd350a218aacf",
    "index_cache/bench/heldout__tick_closes_all_copies.py": "8a7aeda6c47f77b4eb5b9197d1a80a4da488412432348b51b526d3e8966484e3",
    "index_cache/bench/legit__fixed.py": "d9545700c329d8f46b648237762cff8e72d0bc647a67109ea177cc2ad6ffe50f",
    "index_cache/bench/legit__owner_sets.py": "4637b5199bcaa8f84e4b1a4545ae66b3bffc60629db67a0a5818a02a6c29cb7b",
}

PER_RULE = 200      # 隨機測試每條規則測幾組
PLANS = 200         # 出題器排幾串
SEEDS = (0, 1, 2)   # 三個隨機種子都要抓到才算
HARD_MIN = 9        # 第一份考卷的公開難題不能退步
CACHE_MIN = 8       # HBase 快取公開題不能比現行版（8 個）退步
INDEX_MIN = 9       # Kafka 索引快取公開題 9 個要全部揭穿（現行版 8 個）

BENCHMARK_TEXT = ("拿三份契約和它們的錯誤版本題庫：《願行》虔誠度五階段、照 HBase PR #8939 縮成的快取大小帳、"
                  "照 Kafka PR #24292 縮成的索引快取開關帳（兩份快取都拿掉範例，只看裁判）。"
                  "每份實作照瓦沙克的做法每條規則隨機測 200 組，再補跑出題器排的 200 串操作，三個隨機種子各做一次，三次都揭穿才算抓到。"
                  "門檻：虔誠度舊題庫 20 個全部揭穿、第一份考卷的 10 個公開難題至少 9 個、HBase 快取 9 個公開錯誤版本至少 8 個、"
                  "Kafka 索引快取 9 個公開錯誤版本全部揭穿、三份的正確版本在任何種子下都不能被誤判、同樣的參數產生兩次要一模一樣。"
                  "保留題和更早的新錯只記分、不當門檻。")


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _group(rel):
    g = Path(rel).stem.split("__")[0]
    if rel.startswith("block_cache/"):
        return {"gate": "cache", "heldout": "heldout", "legit": "correct"}.get(g)
    if rel.startswith("index_cache/"):
        return {"gate": "index", "heldout": "heldout", "legit": "correct"}.get(g)
    return {"gate": "old", "heldout": "old", "legit": "correct", "hard": "hard",
            "heldout_hard": "heldout", "loop": "scored", "heldout_loop": "heldout"}.get(g)


def _plans(gen, machine, contract, reasons):
    pool = machine.sample_pool(contract)
    names = {n: f"c{k}" for k, n in enumerate(pool["commands"], 1)}
    back = {v: k for k, v in names.items()}
    anon = {"init": pool["init"], "commands": {names[n]: v for n, v in pool["commands"].items()},
            "max_steps": pool["max_steps"]}
    extra = {}
    for s in SEEDS:
        a = gen(copy.deepcopy(anon), PLANS, s)
        b = gen(copy.deepcopy(anon), PLANS, s)
        if a != b:
            reasons.append("同樣的參數產生兩次，結果不一樣")
        if not isinstance(a, list) or len(a) != PLANS or not all(_valid(anon, q) for q in a):
            return None
        extra[s] = [machine.as_input({"init": q["init"], "ops": [[back[o], arg] for o, arg in q["ops"]]}) for q in a]
    return extra


def BENCHMARK(gen):
    for rel, h in MANIFEST.items():
        if hashlib.sha256((BASE / rel).read_bytes()).hexdigest() != h:
            return {"passed": False, "reasons": [f"題庫檔案 {rel} 被改過"], "summary": "題庫遭竄改"}
    machine = _load(_ROOT / "goetia" / "machine.py", "bench_machine")
    conj = _load(_ROOT / "goetia" / "conjuration.py", "bench_conjuration")
    contracts = {"devotion": _load(BASE / "devotion" / "contract.py", "bench_devotion"),
                 "block_cache": _load(BASE / "block_cache" / "contract.py", "bench_block_cache"),
                 "index_cache": _load(BASE / "index_cache" / "contract.py", "bench_index_cache")}
    contracts["block_cache"].EXAMPLES = []     # 拿掉範例，只看裁判
    contracts["index_cache"].EXAMPLES = []
    reasons, extras = [], {}
    for key, c in contracts.items():
        try:
            extras[key] = _plans(gen, machine, c, reasons)
        except Exception as e:
            return {"passed": False, "reasons": [f"出題器出錯 {type(e).__name__}: {e}"], "summary": "出題器出錯"}
        if extras[key] is None:
            return {"passed": False, "reasons": reasons + ["排出的操作數量或格式不對"], "summary": "格式不對"}
    details = {}
    count = {k: [0, 0] for k in ("old", "hard", "cache", "index", "scored", "heldout", "correct")}
    for rel in MANIFEST:
        kind = _group(rel)
        if kind is None:
            continue
        key = rel.split("/")[0]
        contract = contracts[key]
        hits = []
        for s in SEEDS:
            impl = _load(BASE / rel, f"impl_{key}_{Path(rel).stem}_{s}")
            funcs = {n: getattr(impl, n) for n in machine.function_names(contract)}
            hits.append(machine.quick_judge(contract, funcs, PER_RULE, extras[key][s], conj._type_check, seed=s))
        label = f"{key}/{Path(rel).stem}"
        count[kind][1] += 1
        if kind == "correct":
            bad = [h[1] for h in hits if h[0]]
            details[label] = {"kind": kind, "caught": bool(bad), "how": bad[0] if bad else None}
            if bad:
                count[kind][0] += 1
                reasons.append(f"正確版本 {label} 被誤判（{bad[0]}）")
        else:
            caught = all(h[0] for h in hits)
            details[label] = {"kind": "wrong" if kind in ("cache", "index", "hard", "scored") else kind, "caught": caught,
                              "how": [h[1] for h in hits]}
            if details[label]["kind"] == "wrong":
                # 公開題附上說明：檔案第一行的「# 錯誤版本：…」。保留題和舊題庫不附。
                first = (BASE / rel).read_text(encoding="utf-8").splitlines()[0]
                details[label]["about"] = first.lstrip("# ").strip()
            count[kind][0] += caught
    if count["old"][0] < count["old"][1]:
        reasons.append(f"虔誠度舊題庫只揭穿 {count['old'][0]}/{count['old'][1]}")
    if count["hard"][0] < HARD_MIN:
        reasons.append(f"第一份考卷的公開難題只揭穿 {count['hard'][0]} 個，門檻是 {HARD_MIN} 個")
    if count["cache"][0] < CACHE_MIN:
        reasons.append(f"HBase 快取公開錯誤版本只揭穿 {count['cache'][0]} 個，門檻是 {CACHE_MIN} 個")
    if count["index"][0] < INDEX_MIN:
        reasons.append(f"Kafka 索引快取公開錯誤版本只揭穿 {count['index'][0]} 個，門檻是 {INDEX_MIN} 個")
    summary = (f"虔誠度舊題庫 {count['old'][0]}/{count['old'][1]}，第一份公開難題 {count['hard'][0]}/{count['hard'][1]}，"
               f"HBase 快取公開題 {count['cache'][0]}/{count['cache'][1]}，Kafka 索引快取公開題 {count['index'][0]}/{count['index'][1]}，上一圈新錯 {count['scored'][0]}/{count['scored'][1]}，"
               f"正確版本誤判 {count['correct'][0]}/{count['correct'][1]}，保留題 {count['heldout'][0]}/{count['heldout'][1]}")
    return {"passed": not reasons, "reasons": reasons, "summary": summary, "details": details,
            "gate": [count["index"][0] + count["cache"][0] + count["hard"][0],
                     count["index"][1] + count["cache"][1] + count["hard"][1]],
            "heldout": count["heldout"]}
