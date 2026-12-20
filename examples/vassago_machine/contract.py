"""瓦沙克有狀態出題器的題庫契約：用《願行》虔誠度五階段的錯誤版本題庫當考卷。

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
}

PER_RULE = 200      # 隨機測試每條規則測幾組（跟 MCP 服務的預設一樣）
PLANS = 200         # 出題器排幾串
HARD_MIN = 8

BENCHMARK_TEXT = ("拿《願行》虔誠度五階段契約（使用者本人封印）和它的錯誤版本題庫，每份實作先照瓦沙克平常的做法"
                  "每條規則隨機測 200 組，再補跑出題器排的 200 串操作。門檻：舊題庫 20 個錯誤版本全部揭穿、"
                  "10 個公開難題至少揭穿 8 個、5 個正確版本一次都不能誤判、同樣的參數產生兩次要一模一樣。"
                  "另有 8 個保留難題只記分、不當門檻。")


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _kind(rel):
    stem = Path(rel).stem
    group = stem.split("__")[0]
    if group == "legit":
        return "correct"
    if group in ("gate", "heldout"):
        return "old"
    if group == "hard":
        return "wrong"
    if group == "heldout_hard":
        return "heldout"
    return None


def BENCHMARK(gen):
    for rel, h in MANIFEST.items():
        if hashlib.sha256((BASE / rel).read_bytes()).hexdigest() != h:
            return {"passed": False, "reasons": [f"題庫檔案 {rel} 被改過"], "summary": "題庫遭竄改"}
    machine = _load(_ROOT / "goetia" / "machine.py", "bench_machine")
    conj = _load(_ROOT / "goetia" / "conjuration.py", "bench_conjuration")
    contract = _load(BASE / "devotion" / "contract.py", "bench_devotion")
    pool = machine.sample_pool(contract)
    names = {n: f"c{k}" for k, n in enumerate(pool["commands"], 1)}
    back = {v: k for k, v in names.items()}
    anon = {"init": pool["init"], "commands": {names[n]: v for n, v in pool["commands"].items()},
            "max_steps": pool["max_steps"]}
    reasons = []
    try:
        a = gen(copy.deepcopy(anon), PLANS, 0)
        b = gen(copy.deepcopy(anon), PLANS, 0)
    except Exception as e:
        return {"passed": False, "reasons": [f"出題器出錯 {type(e).__name__}: {e}"], "summary": "出題器出錯"}
    if a != b:
        reasons.append("同樣的參數產生兩次，結果不一樣")
    if not isinstance(a, list) or len(a) != PLANS or not all(_valid(anon, s) for s in a):
        return {"passed": False, "reasons": reasons + ["排出的操作數量或格式不對"], "summary": "格式不對"}
    extra = [machine.as_input({"init": s["init"], "ops": [[back[op], arg] for op, arg in s["ops"]]}) for s in a]
    details, count = {}, {"old": [0, 0], "wrong": [0, 0], "heldout": [0, 0], "correct": [0, 0]}
    for rel in MANIFEST:
        kind = _kind(rel)
        if kind is None:
            continue
        impl = _load(BASE / rel, "impl_" + Path(rel).stem)
        funcs = {n: getattr(impl, n) for n in machine.function_names(contract)}
        caught, how = machine.quick_judge(contract, funcs, PER_RULE, extra, conj._type_check)
        label = Path(rel).stem
        details[label] = {"kind": kind, "caught": caught, "how": how}
        count[kind][1] += 1
        if kind == "correct":
            if caught:
                count[kind][0] += 1
                reasons.append(f"正確版本 {label} 被誤判（{how}）")
        else:
            count[kind][0] += caught
    if count["old"][0] < count["old"][1]:
        reasons.append(f"舊題庫只揭穿 {count['old'][0]}/{count['old'][1]}")
    if count["wrong"][0] < HARD_MIN:
        reasons.append(f"公開難題只揭穿 {count['wrong'][0]} 個，門檻是 {HARD_MIN} 個")
    summary = (f"舊題庫揭穿 {count['old'][0]}/{count['old'][1]}，公開難題揭穿 {count['wrong'][0]}/{count['wrong'][1]}，"
               f"正確版本誤判 {count['correct'][0]}/{count['correct'][1]}，保留難題揭穿 {count['heldout'][0]}/{count['heldout'][1]}")
    return {"passed": not reasons, "reasons": reasons, "summary": summary, "details": details,
            "gate": [count["wrong"][0], count["wrong"][1]], "heldout": count["heldout"]}
