# 瓦沙克有狀態出題器第 2 代（改良第 1 代）：保留第 1 代的系統類別與隨機風格，
# 加上：相鄰原子對的 de Bruijn 覆蓋、兩三個指令的節奏循環（含中間值與參數輪替）、
# 前段/後段長串、同指令兩個參數接另一指令、樣板式隨機（節奏 x 參數模式）。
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

    # ---------- 第 1 代的系統類別（原樣保留） ----------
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

    old_cats = [cat_rep, cat_pair, cat_cycle, cat_all]
    old_sys = []
    pos = [0] * len(old_cats)
    progressed = True
    while progressed:
        progressed = False
        for ci in range(len(old_cats)):
            if pos[ci] < len(old_cats[ci]):
                old_sys.append(old_cats[ci][pos[ci]])
                pos[ci] += 1
                progressed = True

    # ---------- 參數模式 ----------
    # 模式：('f', idx) 固定參數；('c', 列表) 依序輪替
    def mid_list(k):
        o = order[k]
        return [i for i in o if i != hi[k] and i != lo[k]]

    modes = {}
    for k in names:
        ms = [('f', hi[k])]
        if len(params[k]) > 1:
            ms.append(('c', list(order[k])))
            ms.append(('f', lo[k]))
            mids = mid_list(k)
            if mids:
                ms.append(('f', mids[len(mids) // 2]))
            ms.append(('c', list(reversed(order[k]))))
            for mi in mids:
                if ('f', mi) not in ms:
                    ms.append(('f', mi))
        modes[k] = ms

    def build(slots, rhythm, total):
        # slots: [(name, mode)], rhythm: 每個 slot 連續出現幾次；重複到 total 步
        cnt = [0] * len(slots)
        atoms = []
        guard = 0
        while len(atoms) < total and guard < total * 4 + 8:
            guard += 1
            for si in range(len(slots)):
                nm, md = slots[si]
                for r in range(rhythm[si]):
                    if len(atoms) >= total:
                        break
                    if md[0] == 'f':
                        atoms.append((nm, md[1]))
                    else:
                        lst = md[1]
                        atoms.append((nm, lst[cnt[si] % len(lst)]))
                    cnt[si] += 1
        return atoms

    # ---------- 新系統類別 ----------
    # A. 相鄰原子對的 de Bruijn 覆蓋（每個原子後面接每個原子都出現過）
    atoms_all = []
    per = max(2, 14 // max(1, len(names)))
    for k in names:
        pick = [hi[k], lo[k]]
        mids = mid_list(k)
        if mids:
            step = max(1, len(mids) // max(1, per - 2))
            pick += mids[::step][: max(0, per - 2)]
        for idx in pick:
            if (k, idx) not in atoms_all:
                atoms_all.append((k, idx))

    def de_bruijn(kk, nn):
        a = [0] * (kk * nn + 1)
        seq = []

        def db(t, p):
            if t > nn:
                if nn % p == 0:
                    seq.extend(a[1:p + 1])
            else:
                a[t] = a[t - p]
                db(t + 1, p)
                for j in range(a[t - p] + 1, kk):
                    a[t] = j
                    db(t + 1, t)
        db(1, 1)
        return seq

    cat_db = []
    A = len(atoms_all)
    if A >= 2:
        orders_db = [2]
        if A ** 3 <= 400:
            orders_db.append(3)
        for od in orders_db:
            sq = de_bruijn(A, od)
            sq = sq + sq[: od - 1]
            stepw = M - (od - 1) if M > od - 1 else 1
            i = 0
            while i < len(sq):
                chunk = sq[i:i + M]
                if chunk:
                    cat_db.append([atoms_all[x] for x in chunk])
                if i + M >= len(sq):
                    break
                i += stepw

    # B. 兩指令節奏（交替、2:1、1:2、3:1、1:3），參數模式由淺入深
    rhythms2 = [(1, 1), (1, 2), (2, 1), (1, 3), (3, 1)]
    cat_r2 = []
    lvl_pairs = []
    for lv in range(0, 6):
        for i in range(lv + 1):
            lvl_pairs.append((i, lv - i))
    for (mi, mj) in lvl_pairs:
        for rh in rhythms2:
            for a in names:
                for b in names:
                    if a == b:
                        continue
                    if mi >= len(modes[a]) or mj >= len(modes[b]):
                        continue
                    cat_r2.append(build([(a, modes[a][mi]), (b, modes[b][mj])], list(rh), M))

    # C. 三指令循環（第一個指令輪替參數，其餘固定）
    cat_r3 = []
    if len(names) >= 3:
        for lv in range(0, 3):
            for a in names:
                for b in names:
                    for c in names:
                        if a == b or b == c or a == c:
                            continue
                        ma = modes[a][1] if len(modes[a]) > 1 else modes[a][0]
                        mb = modes[b][min(lv, len(modes[b]) - 1)]
                        mc = modes[c][0] if lv != 1 else modes[c][min(2, len(modes[c]) - 1)]
                        cat_r3.append(build([(a, ma), (b, mb), (c, mc)], [1, 1, 1], M))

    # D. 一個指令輪替參數，中間夾同一個指令的低值與高值（例：換人、走 0 步、走很多步）
    cat_mix = []
    for a in names:
        for b in names:
            if a == b or len(params[b]) < 2:
                continue
            ma = modes[a][1] if len(modes[a]) > 1 else modes[a][0]
            cat_mix.append(build([(a, ma), (b, ('f', lo[b])), (b, ('f', hi[b]))], [1, 1, 1], M))
            cat_mix.append(build([(a, ma), (b, ('f', hi[b])), (b, ('f', lo[b]))], [1, 1, 1], M))
            cat_mix.append(build([(b, ('f', lo[b])), (a, ma), (b, ('f', hi[b]))], [1, 1, 1], M))

    # E. 前段 / 後段長串：a 做 k 次後 b 一直做（各種 k，含中間值）
    cat_pre = []
    ks = []
    for kv in [1, 2, 3, M // 2, M - 3, M - 2, M - 1, 4, 5, 7]:
        if 0 < kv < M and kv not in ks:
            ks.append(kv)
    for kv in ks:
        for a in names:
            for b in names:
                if a == b:
                    continue
                ma = modes[a][3] if len(modes[a]) > 3 else modes[a][0]
                cat_pre.append([(a, x[1]) for x in build([(a, ma)], [1], kv)] +
                               build([(b, modes[b][0])], [1], M - kv))

    # F. 同指令兩個不同參數，接著另一個指令（例：同 key 換型別再逐出）
    cat_two = []
    for a in names:
        ps = order[a]
        if len(ps) < 2:
            continue
        prs = []
        for i in ps:
            for j in ps:
                if i != j:
                    prs.append((i, j))
        for b in names:
            if b == a:
                continue
            for bm in modes[b][:2]:
                atoms = []
                cnt = 0
                for (i, j) in prs:
                    atoms.append((a, i))
                    atoms.append((a, j))
                    if bm[0] == 'f':
                        atoms.append((b, bm[1]))
                    else:
                        atoms.append((b, bm[1][cnt % len(bm[1])]))
                    cnt += 1
                i0 = 0
                while i0 < len(atoms):
                    chunk = atoms[i0:i0 + M]
                    if len(chunk) >= min(M, 3):
                        cat_two.append(chunk)
                    i0 += max(3, (M // 3) * 3)
        # 同指令兩參數交替（不夾別的）
        for (i, j) in prs[:12]:
            cat_two.append([(a, i) if t % 2 == 0 else (a, j) for t in range(M)])

    new_cats = [cat_db, cat_r2, cat_mix, cat_r3, cat_pre, cat_two]
    new_sys = []
    pos = [0] * len(new_cats)
    progressed = True
    while progressed:
        progressed = False
        for ci in range(len(new_cats)):
            if pos[ci] < len(new_cats[ci]):
                new_sys.append(new_cats[ci][pos[ci]])
                pos[ci] += 1
                progressed = True

    results = []
    keys = set()
    j = [0]

    def add_sys(lst, cap):
        for atoms in lst:
            if len(results) >= cap:
                break
            atoms = atoms[:M]
            ii = j[0] % len(inits)
            j[0] += 1
            key = (ii, tuple(atoms))
            if key in keys:
                continue
            keys.add(key)
            results.append((ii, atoms))

    cap_old = max(1, n // 2)
    add_sys(old_sys, cap_old)
    cap_new = max(len(results), (n * 18) // 25)
    add_sys(new_sys, cap_new)

    # ---------- 隨機（依種子） ----------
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

    def rand_mode(k):
        ps = params[k]
        r = nxt() % 6
        if r == 0:
            return ('f', hi[k])
        if r == 1:
            return ('f', lo[k])
        if r == 2:
            return ('f', nxt() % len(ps))
        if r == 3:
            lst = list(order[k])
            if nxt() % 2:
                lst = list(reversed(lst))
            off = nxt() % len(lst)
            return ('c', lst[off:] + lst[:off])
        if r == 4:
            # 隨機挑幾個參數輪替
            m = randint(2, max(2, min(4, len(ps))))
            return ('c', [nxt() % len(ps) for t in range(m)])
        return ('r', 0)

    def gen_template():
        L = M if nxt() % 10 < 7 else randint(1, M)
        nslot = randint(1, 3)
        slots = []
        for t in range(nslot):
            nm = names[nxt() % len(names)]
            slots.append((nm, rand_mode(nm)))
        rh = []
        for t in range(nslot):
            r = nxt() % 8
            rh.append(1 if r < 4 else (2 if r < 6 else randint(3, 5)))
        cnt = [0] * nslot
        atoms = []
        guard = 0
        while len(atoms) < L and guard < L * 4 + 8:
            guard += 1
            for si in range(nslot):
                nm, md = slots[si]
                for r in range(rh[si]):
                    if len(atoms) >= L:
                        break
                    if md[0] == 'f':
                        atoms.append((nm, md[1]))
                    elif md[0] == 'c':
                        atoms.append((nm, md[1][cnt[si] % len(md[1])]))
                    else:
                        atoms.append(pick_atom(nm))
                    cnt[si] += 1
        # 偶爾插一點雜訊或接一段前綴
        if atoms and nxt() % 4 == 0:
            for t in range(randint(1, 2)):
                p = nxt() % len(atoms)
                atoms[p] = pick_atom()
        if nxt() % 5 == 0 and L >= 4:
            k = randint(1, L // 2)
            pre = pick_atom()
            atoms = [pre] * k + atoms[: L - k]
        return atoms[:M]

    def gen_motif():
        # 背景一直做同一件事（累積），中間插入 1~3 個短動作，可重複插幾次
        L = M if nxt() % 10 < 8 else randint(1, M)
        bg = pick_atom()
        if nxt() % 2 == 0:
            bg = (bg[0], hi[bg[0]])
        mlen = randint(1, 3)
        motif = [pick_atom() for t in range(mlen)]
        cyc_name = motif[0][0]
        cyc = nxt() % 2 == 0 and len(params[cyc_name]) > 1
        reps = randint(1, 4)
        gap = randint(0, max(0, L // max(1, reps)))
        atoms = [bg] * randint(0, max(0, L // 3))
        r = 0
        while len(atoms) < L:
            if r < reps:
                for t in range(mlen):
                    at = motif[t]
                    if t == 0 and cyc:
                        lst = order[cyc_name]
                        at = (cyc_name, lst[(lst.index(at[1]) + r) % len(lst)])
                    atoms.append(at)
                r += 1
            atoms.extend([bg] * gap)
            if r >= reps:
                atoms.extend([bg] * L)
        return atoms[:M]

    def gen_any(t):
        k = t % 4
        if k == 0:
            return gen_random()
        if k == 1:
            return gen_motif()
        return gen_template()

    t = 0
    while len(results) < n:
        t += 1
        ii = nxt() % len(inits)
        atoms = gen_any(t)
        tries = 0
        while (ii, tuple(atoms)) in keys and tries < 20:
            ii = nxt() % len(inits)
            atoms = gen_any(t)
            tries += 1
        keys.add((ii, tuple(atoms)))
        results.append((ii, atoms))

    out = []
    for ii, atoms in results[:n]:
        out.append({'init': inits[ii], 'ops': [[nm, params[nm][idx]] for nm, idx in atoms]})
    return out
