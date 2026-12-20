# 瓦沙克有狀態出題器第 1 代：AI 依封印題庫 examples/vassago_machine 寫成（公開難題 9/10、保留難題 7/8；不用時 7/10、5/8）。
# 第 4 代改良：第 1 代排出的每一串原樣保留、不在任何串尾端補東西（第 2 代補尾端掉了一個快取錯）；
# 只讓出「完全重複的串」和最後 n // 20 串隨機串的名額，放兩類從起始設定直接開始的定向串：
#   甲、同鍵換內容：放 i、放 j（同鍵不同內容、差最多欄位的一對）、再用每個同鍵指令處理（含反序、夾在中間、塞滿擠掉）；
#   乙、按指令角色（固定型、數值型、類別型）排的週期串：換→動作→換日、動作→換日、一次動作後連續換日 等。
# 第 3 代把近鄰對挑成「鍵不同、內容相同」而失效，這版改用別的指令共有的欄位當鍵。追加部分不消耗隨機數。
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

    # ---------- 第 4 代追加：只替換重複串與最後少數隨機串，放從起始設定開始的定向短串 ----------
    def plan_extra():
        def hz(v):
            return repr(v)

        def fields_of(k):
            fs = []
            for p in params[k]:
                if isinstance(p, dict):
                    for f in p:
                        if f not in fs:
                            fs.append(f)
            return fs

        def proj(p, F):
            if not isinstance(p, dict):
                return None
            vals = []
            for f in F:
                if f not in p:
                    return None
                vals.append(hz(p[f]))
            return tuple(vals)

        def differs(p, q):
            if not (isinstance(p, dict) and isinstance(q, dict)):
                return 1 if hz(p) != hz(q) else 0
            c = 0
            ks = []
            for f in list(p) + list(q):
                if f not in ks:
                    ks.append(f)
            for f in ks:
                if f not in p or f not in q or hz(p[f]) != hz(q[f]):
                    c += 1
            return c

        init_up = sorted(range(len(inits)), key=lambda q: (score(inits[q]), q))
        init_hi = init_up[-1]
        init_lo = init_up[0]

        # 甲、同鍵換內容
        cands = []
        for a in names:
            fa = fields_of(a)
            if len(fa) < 2:
                continue
            seenF = []
            for b in names:
                if b == a:
                    continue
                common = None
                for p in params[b]:
                    ks = list(p) if isinstance(p, dict) else []
                    common = ks if common is None else [f for f in common if f in ks]
                if not common:
                    continue
                F = [f for f in fa if f in common]
                if not F or len(F) >= len(fa) or F in seenF:
                    continue
                seenF.append(F)
                g = {}
                gorder = []
                for i in order[a]:
                    pr = proj(params[a][i], F)
                    if pr is None:
                        continue
                    if pr not in g:
                        g[pr] = []
                        gorder.append(pr)
                    g[pr].append(i)
                for pr in gorder:
                    idxs = g[pr]
                    best = None
                    for x in range(len(idxs)):
                        for y in range(len(idxs)):
                            if x == y:
                                continue
                            p = params[a][idxs[x]]
                            q = params[a][idxs[y]]
                            d = differs(p, q)
                            if d <= 0:
                                continue
                            gap = score(q) - score(p)
                            key = (d, gap, -x, -y)
                            if best is None or key > best[0]:
                                best = (key, idxs[x], idxs[y])
                    if best is None:
                        continue
                    ms = []
                    for b2 in names:
                        if b2 == a:
                            continue
                        for bi in reversed(order[b2]):
                            if proj(params[b2][bi], F) == pr:
                                ms.append((b2, bi))
                                break
                    if not ms:
                        continue
                    others = []
                    for k2 in reversed(order[a]):
                        if proj(params[a][k2], F) != pr:
                            others.append((a, k2))
                    cands.append((-len(ms), -best[0][0], len(cands), a, best[1], best[2], ms, others))
        cands.sort(key=lambda t: (t[0], t[1], t[2]))

        units = []
        useen = []

        def add_unit(q, atoms):
            atoms = list(atoms)[:M]
            if not atoms:
                return
            k = (hz(inits[q]), tuple(atoms))
            if k in useen:
                return
            useen.append(k)
            units.append((q, atoms))

        for ci in range(min(3, len(cands))):
            t = cands[ci]
            a, i, j, ms, others = t[3], t[4], t[5], t[6], t[7]
            I = (a, i)
            J = (a, j)
            rms = list(reversed(ms))
            add_unit(init_hi, [I, J] + ms)
            add_unit(init_hi, [I] + ms + [J] + ms)
            add_unit(init_hi, [J, I] + rms)
            add_unit(init_hi, [I, J] + rms)
            room = M - 2 - len(ms)
            if room > 0 and others:
                add_unit(init_lo, [I, J] + others[:room] + ms)
            add_unit(init_hi, [I, J, I] + ms)
            add_unit(init_lo, [I, J] + ms + [J, I] + rms)

        # 乙、週期串：依指令角色
        def role(k):
            ps = params[k]
            reps = []
            for p in ps:
                if hz(p) not in reps:
                    reps.append(hz(p))
            if len(reps) <= 1:
                return 'const'
            for f in fields_of(k):
                vals = []
                for p in ps:
                    if isinstance(p, dict) and f in p:
                        v = p[f]
                        if isinstance(v, (int, float)) and not isinstance(v, bool):
                            if v not in vals:
                                vals.append(v)
                if len(vals) >= 2:
                    return 'num'
            return 'cat'

        consts = [k for k in names if role(k) == 'const']
        nums = [k for k in names if role(k) == 'num']
        cats = [k for k in names if role(k) == 'cat']

        def render(pat, L, lead=None):
            cnt = [0] * len(pat)
            atoms = []
            if lead:
                atoms.extend(lead)
            s = 0
            while len(atoms) < L:
                nm, mode = pat[s]
                k = cnt[s]
                cnt[s] += 1
                od = order[nm]
                if mode == 'h':
                    idx = hi[nm]
                elif mode == 'l':
                    idx = lo[nm]
                elif mode == 'd':
                    idx = od[len(od) - 1 - (k % len(od))]
                else:
                    idx = hi[nm] if k % 2 == 0 else lo[nm]
                atoms.append((nm, idx))
                s = (s + 1) % len(pat)
            return atoms[:L]

        pats = []
        if consts and nums:
            S = cats[0] if cats else None
            N = nums[0]
            for C in consts:
                if S is not None:
                    pats.append(([(S, 'd'), (N, 'h'), (C, 'h')], None))
            for C in consts:
                pats.append(([(N, 'h'), (C, 'h')], None))
            for C in consts:
                pats.append(([(C, 'h')], [(N, hi[N])]))
            for C in consts:
                if S is not None:
                    pats.append(([(S, 'd'), (N, 'l'), (C, 'h')], None))
            for C in consts:
                pats.append(([(N, 'h'), (C, 'h'), (C, 'h')], None))
            for C in consts:
                if S is not None:
                    pats.append(([(S, 'd'), (S, 'd'), (N, 'h'), (C, 'h')], None))
                    pats.append(([(S, 'd'), (C, 'h')], None))
            for C in consts:
                pats.append(([(N, 'x'), (C, 'h')], None))
        if len(names) > 1:
            for x in names:
                for y in names:
                    if x != y:
                        pats.append(([(x, 'h'), (y, 'd')], None))
                        pats.append(([(x, 'd'), (y, 'h')], None))
        else:
            for x in names:
                pats.append(([(x, 'd')], None))
                pats.append(([(x, 'x')], None))

        ptargets = []
        pseen = []
        pi = 0
        for pat, lead in pats:
            atoms = render(pat, M, lead)
            q = init_up[pi % len(init_up)]
            k = (hz(inits[q]), tuple(atoms))
            if k in pseen or not atoms:
                continue
            pseen.append(k)
            ptargets.append((q, atoms))
            pi += 1
            if len(ptargets) >= 40:
                break
        return units, ptargets

    try:
        if n >= 20 or len(results) > 0:
            units, ptargets = plan_extra()
            # 名額：完全重複的串（刪掉不少任何一步），以及最後 n // 20 串隨機串
            slots = []
            seen_keys = []
            for r in range(len(results)):
                ii, atoms = results[r]
                k = (repr(inits[ii]), tuple(atoms))
                if k in seen_keys:
                    slots.append(r)
                else:
                    seen_keys.append(k)
            extra_cap = n // 20
            r = len(results) - 1
            while extra_cap > 0 and r >= n_sys:
                if r not in slots:
                    slots.append(r)
                    extra_cap -= 1
                r -= 1
            if units:
                nu = min(len(units), max(1, (len(slots) * 3 + 4) // 5))
            else:
                nu = 0
            chosen = units[:nu] + ptargets[:max(0, len(slots) - nu)]
            if len(chosen) < len(slots):
                chosen = chosen + units[nu:nu + len(slots) - len(chosen)]
            have = [(repr(inits[ii]), tuple(atoms)) for ii, atoms in results]
            fresh = []
            for q, atoms in chosen:
                if (repr(inits[q]), tuple(atoms)) not in have:
                    fresh.append((q, atoms))
            slots = sorted(slots)[:len(fresh)]
            for k in range(len(slots)):
                results[slots[k]] = fresh[k]
    except Exception:
        pass

    out = []
    for ii, atoms in results[:n]:
        out.append({'init': inits[ii], 'ops': [[nm, params[nm][idx]] for nm, idx in atoms]})
    return out
