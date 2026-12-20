# 瓦沙克有狀態出題器第 1 代：AI 依封印題庫 examples/vassago_machine 寫成（公開難題 9/10、保留難題 7/8；不用時 7/10、5/8）。
# 第 5 代改良：第 1 代排出的每一串原樣保留；有共用鍵的素材池（快取類）整份不動；其他素材池才換重複串、最後 n // 20 串隨機串、補尾端週期串。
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

    # systematic categories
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

    cats = [cat_rep, cat_pair, cat_cycle, cat_all]
    systematic = []
    pos = [0] * len(cats)
    progressed = True
    while progressed:
        progressed = False
        for ci in range(len(cats)):
            if pos[ci] < len(cats[ci]):
                systematic.append(cats[ci][pos[ci]])
                pos[ci] += 1
                progressed = True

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

    def rand_len():
        if nxt() % 10 < 5:
            return M
        return randint(1, M)

    def gen_random():
        L = rand_len()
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

    n_sys = len(results)
    while len(results) < n:
        ii = nxt() % len(inits)
        atoms = gen_random()
        tries = 0
        while (ii, tuple(atoms)) in keys and tries < 20:
            ii = nxt() % len(inits)
            atoms = gen_random()
            tries += 1
        keys.add((ii, tuple(atoms)))
        results.append((ii, atoms))

    # ---------- 第 2 代追加（只對「沒有共用鍵」的素材池動手）----------
    # 有共用鍵的素材池（例如快取：放入/逐出/讀取共用同一個鍵）整份原樣輸出第 1 代，一串都不動，
    # 因為以前在尾端補東西、替換隨機串都讓快取錯誤版本漏網。
    # 沒有共用鍵的素材池（例如虔誠度：走路/換夥伴/換日）：
    #   一、完全重複的串、最後 n // 20 串隨機串換成從起始設定開始的週期串；
    #   二、沒排滿 max_steps 的隨機串，原本前綴不動，只在尾端接週期串。
    # 週期串目錄：按指令角色（換日型＝參數種類最少、數值型、類別型）排「動作→換日」、「動作一次→連續換日」、
    # 「換夥伴→動作→換日」、「換夥伴→零步」等，再補所有指令兩兩、三三排列的週期。追加部分不消耗隨機數。
    def plan_extra(base, n_sys):
        def hz(v):
            return repr(v)

        def keyed():
            fv = {}
            sv = {}
            for k in names:
                d = {}
                ss = set()
                for p in params[k]:
                    if not isinstance(p, dict):
                        continue
                    for f in p:
                        fl = str(f).lower()
                        if 'key' in fl or 'block' in fl or 'file' in fl or 'offset' in fl:
                            return True
                        if f not in d:
                            d[f] = set()
                        d[f].add(hz(p[f]))
                        if isinstance(p[f], str):
                            ss.add(p[f])
                fv[k] = d
                sv[k] = ss
            for x in range(len(names)):
                for y in range(x + 1, len(names)):
                    a = fv[names[x]]
                    b = fv[names[y]]
                    for f in a:
                        if f in b and (a[f] & b[f]):
                            return True
                    if sv[names[x]] & sv[names[y]]:
                        return True
            return False

        if keyed():
            return None

        def distinct(k):
            reps = []
            for p in params[k]:
                if hz(p) not in reps:
                    reps.append(hz(p))
            return len(reps)

        def numvar(k):
            best = 0
            fs = []
            for p in params[k]:
                if isinstance(p, dict):
                    for f in p:
                        if f not in fs:
                            fs.append(f)
            for f in fs:
                vals = []
                for p in params[k]:
                    if isinstance(p, dict) and f in p:
                        v = p[f]
                        if isinstance(v, (int, float)) and not isinstance(v, bool) and v not in vals:
                            vals.append(v)
                if len(vals) > best:
                    best = len(vals)
            return best

        nidx = {}
        for i in range(len(names)):
            nidx[names[i]] = i
        dcands = sorted(names, key=lambda k: (distinct(k), nidx[k]))
        wcands = sorted([k for k in names if numvar(k) >= 2], key=lambda k: (-numvar(k), nidx[k]))
        scands = [k for k in names if numvar(k) < 2 and distinct(k) >= 2]

        def pick(nm, mode, k):
            od = order[nm]
            if mode == 'h':
                return hi[nm]
            if mode == 'l':
                return lo[nm]
            if mode == 'd':
                return od[len(od) - 1 - (k % len(od))]
            if mode == 'a':
                return od[k % len(od)]
            if mode == 'm':
                return od[len(od) // 2]
            return hi[nm] if k % 2 == 0 else lo[nm]

        def render(lead, cyc, L):
            atoms = []
            cnt = {}
            for nm, mode in lead:
                if len(atoms) >= L:
                    break
                key = ('L', nm, mode)
                c = cnt.get(key, 0)
                cnt[key] = c + 1
                atoms.append((nm, pick(nm, mode, c)))
            s = 0
            while len(atoms) < L and cyc:
                nm, mode = cyc[s]
                key = ('C', s)
                c = cnt.get(key, 0)
                cnt[key] = c + 1
                atoms.append((nm, pick(nm, mode, c)))
                s = (s + 1) % len(cyc)
            return atoms[:L]

        specs = []

        def add(lead, cyc):
            specs.append((list(lead), list(cyc)))

        # 甲、按角色定向
        combos = []
        for D in dcands[:2]:
            for W in wcands[:2]:
                if W == D:
                    continue
                combos.append((D, W))
        for D, W in combos:
            add([], [(W, 'h'), (D, 'l')])
            add([(W, 'h')], [(D, 'l')])
            add([], [(W, 'h'), (D, 'l'), (D, 'l'), (D, 'l')])
            add([], [(W, 'l'), (D, 'l')])
            add([], [(W, 'd'), (D, 'l')])
            add([], [(W, 'h')] + [(D, 'l')] * 7)
            add([], [(W, 'm'), (D, 'l')])
            add([], [(W, 'h'), (D, 'h')])
            add([], [(W, 'h'), (D, 'l'), (D, 'l')])
            add([], [(W, 'x'), (D, 'l')])
            add([(W, 'h')] * 2, [(D, 'l')])
            add([], [(W, 'a'), (D, 'l')])
            for S in scands[:2]:
                if S == D or S == W:
                    continue
                add([], [(S, 'd'), (W, 'h'), (D, 'l')])
                add([], [(S, 'd'), (W, 'l')])
                add([], [(S, 'd'), (W, 'h')])
                add([], [(S, 'd'), (D, 'l')])
                add([], [(S, 'd'), (W, 'l'), (D, 'l')])
                add([], [(W, 'h'), (S, 'd'), (W, 'h'), (D, 'l')])
                add([], [(S, 'd'), (W, 'h'), (W, 'l'), (D, 'l')])
                add([], [(S, 'd'), (W, 'l'), (W, 'h')])
                add([], [(S, 'd'), (W, 'm'), (D, 'l')])
                add([], [(S, 'a'), (W, 'h'), (D, 'l')])
                add([(W, 'h')], [(S, 'd'), (W, 'l'), (D, 'l')])
                add([], [(S, 'd'), (S, 'd'), (W, 'h'), (D, 'l')])
                add([], [(S, 'd'), (W, 'h'), (D, 'l'), (D, 'l')])
        # 乙、所有指令兩兩、三三排列
        nm6 = names[:6]
        for a in nm6:
            for b in nm6:
                if a == b:
                    continue
                add([], [(a, 'h'), (b, 'l')])
                add([(a, 'h')], [(b, 'l')])
                add([], [(a, 'd'), (b, 'l')])
                add([], [(a, 'l'), (b, 'l')])
                add([], [(a, 'h'), (b, 'l'), (b, 'l'), (b, 'l')])
                add([], [(a, 'd'), (b, 'h')])
                add([], [(a, 'l'), (b, 'h')])
                add([(a, 'h')], [(b, 'h')])
        nm5 = names[:5]
        for a in nm5:
            for b in nm5:
                for c in nm5:
                    if a == b or b == c or a == c:
                        continue
                    add([], [(a, 'd'), (b, 'h'), (c, 'l')])
                    add([], [(a, 'd'), (b, 'l'), (c, 'l')])
                    add([], [(b, 'h'), (a, 'd'), (b, 'h'), (c, 'l')])
                    add([], [(a, 'd'), (b, 'h'), (b, 'l'), (c, 'l')])

        init_up = sorted(range(len(inits)), key=lambda q: (score(inits[q]), q))
        have = set()
        for ii, atoms in base:
            have.add((hz(inits[ii]), tuple(atoms)))
        full = []
        fseen = set()
        for rot in range(min(2, len(init_up))):
            for t in range(len(specs)):
                lead, cyc = specs[t]
                atoms = render(lead, cyc, M)
                if not atoms:
                    continue
                q = init_up[(t + rot) % len(init_up)]
                k = (hz(inits[q]), tuple(atoms))
                if k in fseen or k in have:
                    continue
                fseen.add(k)
                full.append((q, atoms))
        if not full:
            return None

        res = [(ii, list(atoms)) for ii, atoms in base]
        # 一、名額：完全重複的串，以及最後 n // 20 串隨機串
        slots = []
        seen_keys = set()
        for r in range(len(res)):
            ii, atoms = res[r]
            k = (hz(inits[ii]), tuple(atoms))
            if k in seen_keys:
                slots.append(r)
            else:
                seen_keys.add(k)
        extra_cap = n // 20
        r = len(res) - 1
        while extra_cap > 0 and r >= n_sys:
            if r not in slots:
                slots.append(r)
                extra_cap -= 1
            r -= 1
        slots = sorted(slots)
        fp = 0
        for r in slots:
            if fp >= len(full):
                break
            res[r] = (full[fp][0], list(full[fp][1]))
            fp += 1
        slotset = set(slots[:fp])
        # 二、尾端：沒排滿的隨機串，前綴不動，接上週期串
        sp = fp
        for r in range(n_sys, len(res)):
            if r in slotset:
                continue
            ii, atoms = res[r]
            spare = M - len(atoms)
            if spare <= 0:
                continue
            lead, cyc = specs[sp % len(specs)]
            sp += 1
            tail = render(lead, cyc, spare)
            res[r] = (ii, list(atoms) + tail[:spare])
        if len(res) != len(base):
            return None
        return res

    try:
        got = plan_extra(results, n_sys)
        if got is not None:
            results = got
    except Exception:
        pass

    out = []
    for ii, atoms in results[:n]:
        out.append({'init': inits[ii], 'ops': [[nm, params[nm][idx]] for nm, idx in atoms]})
    return out
