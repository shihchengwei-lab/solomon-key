"""三角陣：讓工匠的模組在裡面現身、回答，出不了陣。

所羅門召喚魔神時，魔神只能出現在陣外的三角形裡，問完話就被遣回。
這裡的三角陣是 wasmtime：模組沒有任何外部匯入（安杜馬利烏士驗過），
所以讀不到檔案、網路、時鐘、亂數，也看不到裁判的記憶體。
每一次呼叫都開一個全新的實例，上一題留下的東西帶不到下一題；
每次呼叫有固定的運算額度和記憶體上限，跑不完就算出錯。
"""
import json

FUEL = 20_000_000_000         # 每次呼叫的運算額度
MEMORY = 256 * 1024 * 1024    # 每個實例最多 256 MB


class Broke(Exception):
    pass


def imports_of(wasm_path):
    import wasmtime
    engine = wasmtime.Engine()
    module = wasmtime.Module.from_file(engine, str(wasm_path))
    return [f"{i.module}.{i.name}" for i in module.imports]


def summon(wasm_path, params=(), fuel=FUEL, memory=MEMORY):
    """回傳一個 Python 函式：收參數（位置參數照 params 的順序對上名字），交給陣裡的模組，拿回 JSON 解出來的值。"""
    import wasmtime
    config = wasmtime.Config()
    config.consume_fuel = True
    # 不預留好幾 GB 的虛擬記憶體（裁判子程序本身有 3 GB 的上限），改成需要時才長大
    config.memory_reservation = 0
    config.memory_guard_size = 64 * 1024
    config.memory_reservation_for_growth = 1 << 20
    config.cranelift_nan_canonicalization = True   # 浮點 NaN 的位元固定，同樣輸入永遠同樣輸出
    engine = wasmtime.Engine(config)
    module = wasmtime.Module.from_file(engine, str(wasm_path))
    if list(module.imports):
        raise Broke("the module requires external imports and cannot run")
    linker = wasmtime.Linker(engine)

    def call(*args, **kwargs):
        if len(args) > len(params):
            raise Broke("too many parameters")
        kwargs = dict(zip(params, args), **kwargs)
        try:
            data = json.dumps(kwargs, ensure_ascii=False, allow_nan=True).encode("utf-8")
        except (TypeError, ValueError) as e:
            raise Broke(f"cannot convert the input to JSON: {e}")
        store = wasmtime.Store(engine)
        store.set_limits(memory_size=memory)
        store.set_fuel(fuel)
        inst = linker.instantiate(store, module)
        ex = inst.exports(store)
        mem = ex["memory"]

        def message():
            p, n = ex["message_ptr"](store), ex["message_len"](store)
            return bytes(mem.read(store, p, p + n)).decode("utf-8", "replace") if n else ""

        try:
            ptr = ex["alloc"](store, len(data))
            mem.write(store, data, ptr)
            code = ex["run"](store, ptr, len(data))
        except wasmtime.Trap as e:
            if "fuel" in str(e).lower():
                raise Broke("ran out of its computation budget (an infinite loop, or too slow)")
            store.set_fuel(10_000_000)   # 補一點額度，只為了讀出 panic 說明
            try:
                text = message()
            except Exception:
                text = ""
            raise Broke(text or "the module aborted (over its memory limit, or another runtime error)")
        except wasmtime.WasmtimeError as e:
            raise Broke(f"the module failed: {str(e).splitlines()[0]}")
        text = message()
        if code != 0:
            raise Broke(f"the module could not read the input: {text}")
        return json.loads(text)

    return call
