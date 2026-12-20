# 瓦沙克有狀態出題器第 3 代：在第 1 代上加強——第 1 代的系統題與隨機題原樣保留（隨機題改成走滿 max_steps，前綴照樣每步檢查），
# 另補「同一身分值」的換值→填滿→回頭操作結構，以及圍繞少數身分值、夾帶填滿爆發的故事型隨機串。
import itertools


def plan_sequences(pool: dict, n: int, seed: int) -> list:
    if not isinstance(n, int) or n <= 0:
        return []
    inits = list(pool.get('init') or [])
    raw_cmds = pool.get('commands') or {}
    names = [k for k in raw_cmds if raw_cmds[k]]
    params = {}
    for k in names:
        params[k] = list(raw_cmds[k])
    try:
        M = int(pool.get('max_steps', 0) or 0)
    except Exception:
        M = 0
    if M < 0:
        M = 0
    if not inits:
        return [{'init': None, 'ops': []} for i in range(n)]
    if M == 0 or not names:
        return [{'init': inits[i % len(inits)], 'ops': []} for i in range(n)]

    MASK = (1 << 64) - 1
    try:
        s = int(seed)
    except Exception:
        s = 0
    z = (s * 0x9E3779B97F4A7C15 + 0x632BE59BD9B4E019) & MASK
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
    z = z ^ (z >> 31)
    if z == 0:
        z = 0x9E3779B97F4A7C15
    state = [z]

    def nxt():
        x = state[0]
        x ^= (x << 13) & MASK
        x ^= x >> 7
        x ^= (x << 17) & MASK
        x &= MASK
        if x == 0:
            x = 0x9E3779B97F4A7C15
        state[0] = x
        return x

    def randint(a, b):
        if b <= a:
            return a
        return a + nxt() % (b - a + 1)

    def score(d):
        t = 0
        if isinstance(d, dict):
            for v in d.values():
                if isinstance(v, bool):
                    continue
                if isinstance(v, (int, float)) and v == v:
                    t += v
        if t != t:
            t = 0
        return t

    order = {}
    hi = {}
    lo = {}
    for k in names:
        ps = params[k]
        idxs = sorted(range(len(ps)), key=lambda i, ps=ps: (score(ps[i]), i))
        order[k] = idxs
        hi[k] = idxs[-1]
        lo[k] = idxs[0]

    # ---- 第 1 代的系統題（原樣保留） ----
    cat_rep = []
    for k in names:
        seen = []
        for idx in [hi[k], lo[k]] + order[k]:
            if idx not in seen:
                seen.append(idx)
        for idx in seen:
            cat_rep.append([(k, idx)] * M)

    cat_cycle = []
    for k in names:
        if len(params[k]) > 1:
            asc = order[k]
            desc = list(reversed(order[k]))
            cat_cycle.append([(k, asc[i % len(asc)]) for i in range(M)])
            cat_cycle.append([(k, desc[i % len(desc)]) for i in range(M)])

    cat_pair = []
    for a in names:
        for b in names:
            if a == b:
                continue
            half = (M + 1) // 2
            cat_pair.append([(a, hi[a])] * half + [(b, hi[b])] * (M - half))
            cat_pair.append([((a, hi[a]) if i % 2 == 0 else (b, hi[b])) for i in range(M)])
            if M >= 2:
                cat_pair.append([(a, hi[a])] * (M - 1) + [(b, lo[b])])
            cat_pair.append([(a, lo[a])] * half + [(b, hi[b])] * (M - half))

    cat_all = []
    if len(names) > 1:
        cat_all.append([(names[i % len(names)], hi[names[i % len(names)]]) for i in range(M)])
        cat_all.append([(names[i % len(names)], lo[names[i % len(names)]]) for i in range(M)])

    def interleave(cats):
        outl = []
        pos = [0] * len(cats)
        progressed = True
        while progressed:
            progressed = False
            for ci in range(len(cats)):
                if pos[ci] < len(cats[ci]):
                    outl.append(cats[ci][pos[ci]])
                    pos[ci] += 1
                    progressed = True
        return outl

    systematic = interleave([cat_rep, cat_pair, cat_cycle, cat_all])

    results = []
    keys = set()
    cap = max(1, n // 2)
    j = 0
    for atoms in systematic:
        if len(results) >= cap:
            break
        ii = j % len(inits)
        j += 1
        key = (ii, tuple(atoms))
        if key in keys:
            continue
        keys.add(key)
        results.append((ii, atoms))

    # ---- 第 3 代新增：身分值（多個指令共用的欄位值、字串值）----
    def vkey(v):
        return (str(type(v)), repr(v))

    def simple(v):
        if isinstance(v, float) and v != v:
            return False
        return v is None or isinstance(v, (bool, int, str, float))

    field_cmds = {}
    field_vals = {}
    field_str = {}
    for k in names:
        for d in params[k]:
            if not isinstance(d, dict):
                continue
            for f in d:
                v = d[f]
                if not simple(v):
                    continue
                fs = repr(f)
                field_cmds.setdefault(fs, [])
                if k not in field_cmds[fs]:
                    field_cmds[fs].append(k)
                fv = field_vals.setdefault(fs, {})
                lst = fv.setdefault(vkey(v), [])
                if k not in lst:
                    lst.append(k)
                if isinstance(v, str):
                    field_str[fs] = True
    ident_fields = []
    for fs in sorted(field_cmds.keys()):
        shared = len(field_cmds[fs]) >= 2 and any(len(c) >= 2 for c in field_vals[fs].values())
        if shared or field_str.get(fs):
            ident_fields.append(fs)
    if not ident_fields:
        # 退路：取值會重複出現、但不是每個都一樣的欄位
        for fs in sorted(field_vals.keys()):
            nv = len(field_vals[fs])
            total = 0
            for k in names:
                for d in params[k]:
                    if isinstance(d, dict):
                        for f in d:
                            if repr(f) == fs:
                                total += 1
            if 1 < nv < total:
                ident_fields.append(fs)
    ident_set = set(ident_fields)

    ident = {}
    for k in names:
        for idx in range(len(params[k])):
            d = params[k][idx]
            got = []
            if isinstance(d, dict):
                for f in d:
                    fs = repr(f)
                    if fs in ident_set and simple(d[f]):
                        got.append((fs, vkey(d[f])))
            got.sort()
            ident[(k, idx)] = tuple(got)

    def relates(k, idx, S):
        I = ident[(k, idx)]
        if not I:
            return True
        for p in I:
            if p in S:
                return True
        return False

    fv_count = {}
    for k in names:
        for idx in range(len(params[k])):
            for p in ident[(k, idx)]:
                ent = fv_count.setdefault(p, [[], 0])
                if k not in ent[0]:
                    ent[0].append(k)
                ent[1] += 1
    focus_vals = sorted(fv_count.keys(), key=lambda p: (-len(fv_count[p][0]), -fv_count[p][1], p))

    def view_for(S):
        view = {}
        for k in names:
            view[k] = [idx for idx in order[k] if relates(k, idx, S)]
        return view

    full = {}
    for k in names:
        full[k] = list(order[k])

    def fill(k, count, start=0):
        o = order[k]
        return [(k, o[(start + i) % len(o)]) for i in range(max(0, count))]

    def tail(atoms, view, cnt):
        atoms = list(atoms)
        act = [k for k in names if view.get(k)]
        if not act:
            act = names
            view = full
        i = 0
        while len(atoms) < M:
            k = act[i % len(act)]
            i += 1
            t = cnt.get(k, 0)
            cnt[k] = t + 1
            v = view[k]
            atoms.append((k, v[t % len(v)]))
        return atoms[:M]

    def vpick(view, k, cnt):
        v = view[k]
        t = cnt.get(k, 0)
        cnt[k] = t + 1
        return (k, v[t % len(v)])

    pairs = [(a, b) for a in names for b in names if a != b]

    D1 = []  # 同身分值：a 換值兩次 → b → 其餘輪流
    D2 = []  # 同身分值：a 一次 → a 填滿一輪（其他身分值）→ b → 其餘輪流
    D3 = []  # 同身分值：a 換值兩次 → a 填滿一輪 → b → 其餘輪流
    D6 = []  # 同身分值：a 一次 → b 一次 → a 一次（重來）→ 其餘輪流
    for fv in focus_vals[:6]:
        view = view_for([fv])
        for a, b in pairs:
            if not view[a] or not view[b]:
                continue
            cnt = {}
            seq = [vpick(view, a, cnt), vpick(view, a, cnt), vpick(view, b, cnt)]
            D1.append(tail(seq, view, cnt))
            cnt = {}
            seq = [vpick(view, a, cnt)] + fill(a, len(params[a])) + [vpick(view, b, cnt)]
            D2.append(tail(seq, view, cnt))
            cnt = {}
            seq = [vpick(view, a, cnt), vpick(view, a, cnt)] + fill(a, len(params[a]), 1) + [vpick(view, b, cnt)]
            D3.append(tail(seq, view, cnt))
            cnt = {}
            seq = [vpick(view, a, cnt), vpick(view, b, cnt), vpick(view, a, cnt)]
            D6.append(tail(seq, view, cnt))

    D4 = []  # 不分身分值：a 填滿一輪 → b 往後
    D5 = []  # a 填滿一輪 → b 一次 → c 往後
    for a, b in pairs:
        seq = fill(a, min(M - 1, len(params[a]))) + fill(b, M)
        D4.append(seq[:M])
        seq = fill(a, min(M - 1, 2 * len(params[a]))) + [(b, hi[b])] + fill(a, M)
        D4.append(seq[:M])
    for a, b in pairs:
        for c in names:
            if c == b:
                continue
            seq = fill(a, min(M - 2, len(params[a]))) + [(b, lo[b])] + fill(c, M, 0)
            D5.append(seq[:M])

    D7 = []  # a 填滿一輪 → b 碰最早那個身分值 → a 接著填（看「被碰過的不該先被選走」）
    for a, b in pairs:
        o = order[a]
        for first in range(min(2, len(o))):
            S = list(ident[(a, o[first])])
            cand = [idx for idx in order[b] if ident[(b, idx)] and relates(b, idx, S)]
            if not S or not cand:
                continue
            for L1 in sorted(set([2, 3, len(o)])):
                L1 = min(M - 1, L1)
                if L1 <= first:
                    continue
                seq = fill(a, L1) + [(b, cand[0])] + fill(a, M, L1)
                D7.append(seq[:M])

    newsys = interleave([D1, D4, D7, D2, D6, D3, D5])
    cap2 = max(len(results), n // 2 + n // 20)
    jn = [0]
    for atoms in newsys:
        if len(results) >= cap2:
            break
        atoms = list(atoms)[:M]
        if not atoms:
            continue
        ii = jn[0] % len(inits)
        jn[0] += 1
        key = (ii, tuple(atoms))
        if key in keys:
            continue
        keys.add(key)
        results.append((ii, atoms))

    # ---- 隨機題 ----
    def pick_atom(name=None):
        if name is None:
            name = names[nxt() % len(names)]
        ps = params[name]
        r = nxt() % 4
        if r == 0:
            idx = hi[name]
        elif r == 1:
            idx = lo[name]
        else:
            idx = nxt() % len(ps)
        return (name, idx)

    def gen_random():
        L = M
        style = nxt() % 5
        atoms = []
        if style == 0:
            atoms = [pick_atom() for i in range(L)]
        elif style == 1:
            f = names[nxt() % len(names)]
            for i in range(L):
                if nxt() % 4 != 0:
                    atoms.append(pick_atom(f))
                else:
                    atoms.append(pick_atom())
        elif style == 2:
            nph = randint(2, 4)
            cuts = sorted(randint(0, L) for i in range(nph - 1))
            bounds = [0] + cuts + [L]
            for p in range(nph):
                seglen = bounds[p + 1] - bounds[p]
                if nxt() % 2 == 0:
                    at = pick_atom()
                    atoms.extend([at] * seglen)
                else:
                    nm = names[nxt() % len(names)]
                    atoms.extend([pick_atom(nm) for i in range(seglen)])
        elif style == 3:
            for i in range(L):
                nm = names[nxt() % len(names)]
                atoms.append((nm, hi[nm] if nxt() % 2 == 0 else lo[nm]))
        else:
            k = randint(0, L)
            at = pick_atom()
            atoms = [at] * k + [pick_atom() for i in range(L - k)]
        return atoms[:M]

    all_atoms = [(k, idx) for k in names for idx in range(len(params[k]))]

    def gen_story():
        # 圍繞一兩個身分值的故事：同身分值換值、交錯指令、偶爾夾一段填滿
        S = []
        a0 = all_atoms[nxt() % len(all_atoms)]
        for p in ident[a0]:
            if p not in S:
                S.append(p)
        if focus_vals and (not S or nxt() % 3 == 0):
            p = focus_vals[nxt() % len(focus_vals)]
            if p not in S:
                S.append(p)
        cnt = {}
        atoms = []
        prev = names[nxt() % len(names)]
        sticky = nxt() % 3
        while len(atoms) < M:
            r = nxt() % 16
            if r == 0:
                f = names[nxt() % len(names)]
                o = order[f]
                st = nxt() % len(o)
                ln = randint(1, len(o))
                for i in range(ln):
                    atoms.append((f, o[(st + i) % len(o)]))
                continue
            if r == 1 and focus_vals:
                p = focus_vals[nxt() % len(focus_vals)]
                if p not in S:
                    S.append(p)
            if sticky and nxt() % 3 == 0:
                k = prev
            else:
                k = names[nxt() % len(names)]
            prev = k
            cand = [idx for idx in order[k] if relates(k, idx, S)]
            if not cand:
                idx = nxt() % len(params[k])
                atoms.append((k, idx))
                if nxt() % 2 == 0:
                    for p in ident[(k, idx)]:
                        if p not in S:
                            S.append(p)
                continue
            if nxt() % 2 == 0:
                t = cnt.get(k, 0)
                cnt[k] = t + 1
                atoms.append((k, cand[t % len(cand)]))
            else:
                atoms.append((k, cand[nxt() % len(cand)]))
        return atoms[:M]

    def gen_any():
        if nxt() % 2 == 0:
            return gen_story()
        return gen_random()

    while len(results) < n:
        ii = nxt() % len(inits)
        atoms = gen_any()
        tries = 0
        while (ii, tuple(atoms)) in keys and tries < 20:
            ii = nxt() % len(inits)
            atoms = gen_any()
            tries += 1
        keys.add((ii, tuple(atoms)))
        results.append((ii, atoms))

    out = []
    for ii, atoms in results[:n]:
        out.append({'init': inits[ii], 'ops': [[nm, params[nm][idx]] for nm, idx in atoms]})
    return out
