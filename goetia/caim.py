"""凱姆：封印前替契約挑毛病。

做法：拿每個範例的正確輸出，做出幾個「長得很像、但不一樣」的答案，
看你的規則會不會把它們擋下。規則全部放行的那些，就是契約的漏洞候選。
"""
import copy


def _mutants(value):
    out = []
    if isinstance(value, bool):
        out.append(not value)
    elif isinstance(value, int):
        out += [value + 1, value - 1]
    elif isinstance(value, (list, tuple)):
        kind = type(value)
        v = list(value)
        if len(v) > 1:
            out.append(kind(reversed(v)))
            out.append(kind(v[1:] + v[:1]))
            try:
                out.append(kind(sorted(v)))
            except TypeError:
                pass
        if v:
            out.append(kind(v[:-1]))
            out.append(kind(v + v[-1:]))
        for i, x in enumerate(v):
            for m in _mutants(x):
                w = copy.deepcopy(v)
                w[i] = m
                out.append(kind(w))
        if len(v) > 1 and all(isinstance(x, int) and not isinstance(x, bool) for x in v):
            for i in range(len(v)):
                for j in range(len(v)):
                    if i != j:
                        w = list(v)
                        w[i] += 1
                        w[j] -= 1
                        out.append(kind(w))
    uniq = []
    for m in out:
        if m != value and m not in uniq:
            uniq.append(m)
    return uniq


PROPOSERS = ("caim_v6.py", "caim_v4.py")   # 現行提案器的檔名；換版只改這一行


def _v2_proposals(value):
    """現行凱姆提案器：先用 PROPOSERS 的第一個（最多 20 個精挑的提案，在 caim6 題庫上勝出後換上），
    再補第二個的大量提案，兩邊去重後最多 500 個，跟舊的變造一起用。
    精挑版單獨只提 20 個，在舊題庫上會少抓；合起來不比大量版少。更舊的版本放在 hunters/archive/。"""
    import importlib.util
    from pathlib import Path
    h = Path(__file__).with_name("hunters")
    out = []
    for i, name in enumerate(PROPOSERS):
        f = h / name
        if not f.exists():
            continue
        spec = importlib.util.spec_from_file_location(f"caim_current_{i}", f)
        m = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(m)
            for p in m.propose_alternatives(copy.deepcopy(value)):
                if p not in out:
                    out.append(p)
                if len(out) >= 500:
                    return out
        except Exception:
            continue
    return out


def _rules(mod):
    """審契約時用的全部規則。兩個程序各自從契約檔算出同一份、同樣順序的清單。
    一般契約：自己的規則，加上固定咒文裡只看輸出就能檢查的那條（回傳型別）。"""
    if getattr(mod, "KIND", None) == "machine":
        from . import conjuration, machine
        return machine.rules(mod, conjuration._type_check)
    rules = list(mod.RULES)
    if getattr(mod, "CONJURATION", False):
        from . import conjuration
        check = conjuration.return_check(mod.SIGNATURE)
        if check is not None:
            rules.append({"id": "C4", "text": conjuration.CLAUSES[3][1], "check": lambda i, o: check(o)})
    return rules


CHECK_LIMIT = 1.0    # 每次規則檢查最多幾秒
START_LIMIT = 60.0   # 檢查程序載入契約最多幾秒


def _serve(path, conn):
    """檢查程序：自己載入契約，照編號跑規則。契約印的東西改到標準錯誤。"""
    import sys
    sys.stdout = sys.stderr
    try:
        from . import contract
        rules = _rules(contract.load(path))
    except BaseException as exc:
        conn.send(f"{type(exc).__name__}: {exc}")
        return
    conn.send([r["id"] for r in rules])
    while True:
        try:
            index, inp, out = conn.recv()
        except EOFError:
            return
        except Exception as exc:
            conn.send(f"{type(exc).__name__}: {exc}")
            continue
        try:
            conn.send(bool(rules[index]["check"](inp, out)))
        except Exception:
            conn.send(False)


class _Checks:
    """在另一個程序裡跑規則檢查，所以卡住的檢查在任何作業系統都停得下來。

    passes(rule, input, output)：太慢、出錯、或把檢查程序弄垮的，一律當作被擋下（保守）。
    值送不過去時丟 ValueError，不猜結果。rule 必須是建立時那份清單裡的規則。
    檢查程序從契約檔重新載入規則：mod 的規則必須和它的檔案一致，否則丟 ValueError。
    """

    def __init__(self, mod, rules):
        self.path, self.rules = mod.__file__, rules
        self.index = {id(r): i for i, r in enumerate(rules)}
        self.process = self.conn = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._stop()

    def _start(self):
        import multiprocessing
        ctx = multiprocessing.get_context("spawn")
        self.conn, child = ctx.Pipe()
        self.process = ctx.Process(target=_serve, args=(self.path, child), daemon=True)
        self.process.start()
        child.close()
        try:
            ready = self.conn.recv() if self.conn.poll(START_LIMIT) else f"no answer in {START_LIMIT:.0f} seconds"
        except EOFError:
            ready = "it exited while loading the contract"
        if ready != [r["id"] for r in self.rules]:
            self._stop()
            if isinstance(ready, list):
                ready = f"the contract file has rules {ready}, not the rules being audited"
            raise ValueError(f"The audit's checking process could not start: {ready}")

    def _stop(self):
        if self.process is not None:
            self.process.kill()
            self.process.join()
            self.conn.close()
        self.process = self.conn = None

    def __call__(self, rule, inp, out):
        import pickle
        if self.process is None:
            self._start()
        try:
            self.conn.send((self.index[id(rule)], inp, out))
        except (pickle.PicklingError, TypeError, AttributeError, RecursionError) as exc:
            raise ValueError(f"The audit cannot send a value to its checking process: {type(exc).__name__}: {exc}")
        try:
            answer = self.conn.recv() if self.conn.poll(CHECK_LIMIT) else None
        except EOFError:
            answer = None
        if answer is None:
            self._stop()   # 太慢或垮了：關掉，下一次檢查再開新的
            return False
        if not isinstance(answer, bool):
            raise ValueError(f"The audit's checking process cannot read a value: {answer}")
        return answer


def audit(mod):
    """回傳 (矛盾清單, 漏洞清單)。mod 必須是從契約檔載入、規則沒有另外改過的模組。"""
    rules = _rules(mod)
    with _Checks(mod, rules) as passes:
        if getattr(mod, "KIND", None) == "machine":
            from . import machine
            return machine.audit(mod, lambda v: _mutants(v) + _v2_proposals(v), passes, rules)
        conflicts, gaps = [], []
        for inp, expected in mod.EXAMPLES:
            broken = [r["id"] for r in rules if not passes(r, inp, expected)]
            if broken:
                conflicts.append((inp, expected, broken))
                continue
            seen = []
            for m in _mutants(expected) + _v2_proposals(expected):
                if m in seen or m == expected:
                    continue
                seen.append(m)
                if all(passes(r, inp, m) for r in rules):
                    gaps.append((inp, expected, m))
        return conflicts, gaps
