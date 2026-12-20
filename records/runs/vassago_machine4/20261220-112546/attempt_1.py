# 瓦沙克有狀態出題器第 2 代：在第 1 代上加強——保留原有系統題與隨機題，另補多指令區塊循環、參數輪替、同鍵聚焦、分段（累積→放置→重建）等結構。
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
    jj = [0]

    def add_sys(atoms, limit):
        if len(results) >= limit:
            return False
        atoms = list(atoms)[:M]
        ii = jj[0] % len(inits)
        jj[0] += 1
        key = (ii, tuple(atoms))
        if key in keys:
            return True
        keys.add(key)
        results.append((ii, atoms))
        return True

    for atoms in systematic:
        if not add_sys(atoms, cap):
            break

    # ---- 第 2 代新增：多指令結構 ----
    def pick(lst, mode, t):
        L = len(lst)
        if mode == 'hi':
            return lst[-1]
        if mode == 'lo':
            return lst[0]
        if mode == 'lo2':
            return lst[1] if L > 1 else lst[0]
        if mode == 'hi2':
            return lst[-2] if L > 1 else lst[-1]
        if mode == 'mid':
            return lst[L // 2]
        if mode == 'asc':
            return lst[t % L]
        if mode == 'desc':
            return lst[L - 1 - (t % L)]
        if mode == 'alt':
            return lst[-1] if t % 2 == 0 else lst[0]
        if mode == 'step':
            return lst[(t * 3 + 1) % L]
        return lst[-1]

    def build(view, block, modes, L, pre=None):
        atoms = list(pre or [])
        cnt = {}
        i = 0
        guard = 0
        while len(atoms) < L and guard < 10 * L + 10:
            guard += 1
            k = block[i % len(block)]
            md = modes[i % len(modes)]
            i += 1
            if not view.get(k):
                continue
            t = cnt.get(k, 0)
            cnt[k] = t + 1
            atoms.append((k, pick(view[k], md, t)))
        return atoms[:L]

    full = {}
    for k in names:
        full[k] = list(order[k])

    NN = len(names)
    pairs = [(a, b) for a in names for b in names if a != b]
    triples = []
    for c3 in itertools.combinations(names, 3):
        triples.append([c3[0], c3[1], c3[2]])
        triples.append([c3[0], c3[2], c3[1]])

    # N1: 兩指令區塊循環（參數輪替）
    shapes2 = [
        ([0, 1], ['asc', 'asc']),
        ([0, 0, 1], ['asc', 'asc', 'hi']),
        ([0, 1], ['mid', 'hi']),
        ([0, 1, 1], ['lo2', 'asc', 'asc']),
        ([0, 1], ['step', 'lo']),
        ([0, 0, 0, 1], ['asc', 'asc', 'asc', 'asc']),
        ([0, 1], ['lo', 'asc']),
        ([0, 1, 1, 1], ['mid', 'lo', 'lo', 'lo']),
        ([0, 1], ['desc', 'desc']),
        ([0, 1], ['alt', 'hi']),
        ([0, 0, 1], ['lo2', 'hi', 'asc']),
        ([0, 1], ['hi2', 'mid']),
    ]
    N1 = []
    for shp, md in shapes2:
        for a, b in pairs:
            blk = [(a, b)[x] for x in shp]
            N1.append(build(full, blk, md, M))

    # N2: 三指令區塊循環
    shapes3 = [
        ([0, 1, 2], ['asc', 'asc', 'asc']),
        ([0, 1, 2], ['mid', 'asc', 'hi']),
        ([0, 0, 1, 2], ['asc', 'asc', 'asc', 'asc']),
        ([0, 1, 2], ['lo2', 'lo2', 'lo2']),
        ([0, 1, 1, 2], ['asc', 'asc', 'asc', 'hi']),
        ([0, 1, 2], ['hi', 'lo', 'asc']),
        ([0, 1, 2, 2], ['step', 'asc', 'asc', 'asc']),
    ]
    N2 = []
    for shp, md in shapes3:
        for tr in triples:
            blk = [tr[x] for x in shp]
            N2.append(build(full, blk, md, M))

    # N6: 全部指令輪流（不同順序、不同參數）
    N6 = []
    if NN > 1:
        perms = []
        if NN <= 6:
            for p in itertools.permutations(names[1:]):
                perms.append([names[0]] + list(p))
                if len(perms) >= 24:
                    break
        else:
            perms.append(list(names))
            perms.append([names[0]] + list(reversed(names[1:])))
        for md in ['asc', 'mid', 'step', 'lo2', 'desc']:
            for p in perms:
                N6.append(build(full, p, [md], M))

    # N3: 同鍵聚焦（多個指令共用同一欄位值時，只挑那個值）
    focus_info = {}
    for k in names:
        for idx in range(len(params[k])):
            d = params[k][idx]
            if not isinstance(d, dict):
                continue
            for f in d:
                v = d[f]
                if isinstance(v, (bool, int, str, float)) and not (isinstance(v, float) and v != v):
                    fk = (str(f), str(type(v)), repr(v))
                    ent = focus_info.get(fk)
                    if ent is None:
                        ent = {'f': f, 'v': v, 'cmds': set(), 'cnt': 0}
                        focus_info[fk] = ent
                    ent['cmds'].add(k)
                    ent['cnt'] += 1
    focus_views = []
    for fk in sorted(focus_info.keys()):
        ent = focus_info[fk]
        f = ent['f']
        v = ent['v']
        view = {}
        proper = False
        for k in names:
            lst = []
            hasf = False
            for idx in order[k]:
                d = params[k][idx]
                if isinstance(d, dict) and f in d:
                    hasf = True
                    w = d[f]
                    if type(w) == type(v) and w == v:
                        lst.append(idx)
            if not hasf:
                lst = list(order[k])
            elif len(lst) < len(order[k]):
                proper = True
            view[k] = lst
        if not proper:
            continue
        users = len(ent['cmds'])
        if users < 2 and ent['cnt'] < 2:
            continue
        focus_views.append((-users, -ent['cnt'], fk, view))
    focus_views.sort(key=lambda e: (e[0], e[1], e[2]))
    focus_views = [e[3] for e in focus_views[:12]]
    N3 = []
    for view in focus_views:
        act = [k for k in names if view[k]]
        if act:
            N3.append(build(view, act, ['asc'], M))
    for view in focus_views:
        act = [k for k in names if view[k]]
        for a in act:
            for b in act:
                if a != b:
                    N3.append(build(view, [a, b], ['asc', 'asc'], M))
    for view in focus_views:
        act = [k for k in names if view[k]]
        for a in act:
            for b in act:
                if a != b:
                    h = (M + 1) // 2
                    N3.append(build(view, [a], ['asc'], h) + build(view, [b], ['asc'], M - h))
                    N3.append(build(view, [a, a, b], ['asc', 'asc', 'asc'], M))

    # N5: 分段（累積 → 另一指令連續 → 回到原指令）
    N5 = []
    phase_specs = [
        (3, 3, 'asc', 'asc'),
        (4, 2, 'mid', 'asc'),
        (3, 3, 'hi', 'lo'),
        (4, 2, 'lo2', 'hi'),
        (2, 4, 'step', 'asc'),
    ]
    for pa, pb, ma, mb in phase_specs:
        for a, b in pairs:
            p = max(1, M // pa)
            q = max(1, (M * (pb - 1)) // (pa + pb)) if pb > 1 else 1
            seq = build(full, [a], [ma], p) + build(full, [b], [mb], q)
            seq = seq + build(full, [a], [ma], M - len(seq))
            N5.append(seq)

    # N4: 先用一個指令墊底，再讓其他指令輪流
    N4 = []
    for pm in ['hi', 'asc', 'mid']:
        for a in names:
            rest = [k for k in names if k != a]
            if not rest:
                continue
            pre = build(full, [a], [pm], max(1, M // 3))
            N4.append(build(full, rest, ['asc'], M, pre))
    for pm in ['hi', 'asc']:
        for a in names:
            for b, c in pairs:
                if a == b or a == c:
                    continue
                pre = build(full, [a], [pm], max(1, M // 3))
                N4.append(build(full, [b, c], ['asc', 'asc'], M, pre))

    newsys = interleave([N1, N2, N6, N3, N5, N4])
    cap2 = max(cap, n - max(1, n // 10)) if n >= 10 else cap
    for atoms in newsys:
        if not add_sys(atoms, cap2):
            break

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

    def rand_len():
        if nxt() % 10 < 5:
            return M
        return randint(1, M)

    rmodes = ['asc', 'desc', 'hi', 'lo', 'lo2', 'mid', 'step', 'alt', 'hi2']

    def gen_random():
        L = rand_len()
        style = nxt() % 7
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
        elif style == 4:
            k = randint(0, L)
            at = pick_atom()
            atoms = [at] * k + [pick_atom() for i in range(L - k)]
        else:
            view = full
            if style == 6 and focus_views:
                view = focus_views[nxt() % len(focus_views)]
            act = [k for k in names if view[k]]
            if not act:
                act = names
                view = full
            bl = randint(1, 4)
            blk = [act[nxt() % len(act)] for i in range(bl)]
            md = [rmodes[nxt() % len(rmodes)] for i in range(bl)]
            pre = []
            if nxt() % 3 == 0:
                a = act[nxt() % len(act)]
                pre = build(view, [a], [rmodes[nxt() % len(rmodes)]], randint(1, max(1, L // 2)))
            atoms = build(view, blk, md, L, pre)
        return atoms[:M]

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

    out = []
    for ii, atoms in results[:n]:
        out.append({'init': inits[ii], 'ops': [[nm, params[nm][idx]] for nm, idx in atoms]})
    return out
