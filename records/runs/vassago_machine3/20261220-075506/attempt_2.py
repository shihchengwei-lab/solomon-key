# 瓦沙克有狀態出題器第 3 代（改良第 1 代，沿用第 2 代的尾端補片段）：第 1、2 代排出的每串照舊；
# 另外找「只差一兩個欄位」的近鄰對排換內容串，只佔用被別串完全涵蓋的名額，不夠時才取最後少數隨機串。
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

    # ---------- 第 2 代追加：只往「沒排滿的串」尾端補定向片段 ----------
    # 前面所有串（系統類別與隨機串，隨機種子流）完全不動，每串原本的前綴照舊被逐步檢查，
    # 原本揭穿得到的錯誤一個都不會丟；尾端多出來的空位才拿來放：
    #   甲、同鍵換內容後立刻處理（放 i、再放 j、再用同鍵指令/無鍵指令）的小單元，
    #   乙、多指令週期串（例如 每天動作→換日、換夥伴→動作→換日），塞滿長空位。
    # 補片段不消耗隨機數，同樣的參數產生一樣的結果。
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

    def subsets(fs):
        res = []
        m = len(fs)
        if m > 6:
            fs = fs[:6]
            m = 6
        for mask in range(1, 1 << m):
            sub = [fs[i] for i in range(m) if mask >> i & 1]
            if len(sub) < m:
                res.append(sub)
        return res

    def groups_for(a, F):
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
        good = []
        for pr in gorder:
            idxs = g[pr]
            ok = False
            for x in range(len(idxs)):
                for y in range(x + 1, len(idxs)):
                    if differs(params[a][idxs[x]], params[a][idxs[y]]) > 0:
                        ok = True
            if len(idxs) >= 2 and ok:
                good.append(pr)
        return g, gorder, good

    strong = []
    weak = []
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
            if not F or len(F) >= len(fa):
                continue
            if F in seenF:
                continue
            seenF.append(F)
            g, gorder, good = groups_for(a, F)
            if good:
                strong.append((a, F, g, gorder, good))
        for F in subsets(fa):
            if F in seenF:
                continue
            g, gorder, good = groups_for(a, F)
            if good:
                weak.append((len(gorder), -len(F), len(weak), (a, F, g, gorder, good)))
    if strong:
        cands = strong[:4]
    else:
        weak.sort(key=lambda t: (-t[0], -t[1], t[2]))
        cands = [t[3] for t in weak[:2]]

    def matches_of(a, F, v):
        ms = []
        for b in names:
            if b == a:
                continue
            for bi in reversed(order[b]):
                if proj(params[b][bi], F) == v:
                    ms.append((b, bi))
        firsts = []
        for m in ms:
            if m[0] not in [x[0] for x in firsts]:
                firsts.append(m)
        for m in ms:
            if m not in firsts:
                firsts.append(m)
        return firsts

    def free_cmds_of(a, F):
        gs = []
        for b in names:
            if b == a:
                continue
            got = []
            for bi in reversed(order[b]):
                if proj(params[b][bi], F) is None:
                    got.append((b, bi))
            gs.extend(got[:2])
        return gs

    def pairs_in(a, idxs):
        pl = []
        for x in range(len(idxs)):
            for y in range(len(idxs)):
                if x != y and differs(params[a][idxs[x]], params[a][idxs[y]]) > 0:
                    pl.append((idxs[x], idxs[y]))
        lo_i = idxs[0]
        hi_i = idxs[-1]
        pri = []
        if (lo_i, hi_i) in pl:
            pri.append((lo_i, hi_i))
        if (hi_i, lo_i) in pl:
            pri.append((hi_i, lo_i))
        rest = sorted([q for q in pl if q not in pri],
                      key=lambda q: (-differs(params[a][q[0]], params[a][q[1]]), pl.index(q)))
        return pri + rest

    # 甲、小單元目錄
    ranked = []
    for ci in range(len(cands)):
        a, F, g, gorder, good = cands[ci]
        gl = free_cmds_of(a, F)[:4]
        for vi in range(min(4, len(good))):
            v = good[vi]
            ms = matches_of(a, F, v)[:4]
            pl = pairs_in(a, g[v])[:4]
            for pi in range(len(pl)):
                i, j = pl[pi]
                I = (a, i)
                J = (a, j)
                for mi in range(len(ms)):
                    m = ms[mi]
                    base = pi + mi + vi
                    ranked.append((base, 0, ci, len(ranked), [I, J, m]))
                    ranked.append((base, 1, ci, len(ranked), [I, m, J, m]))
                    ranked.append((base + 1, 2, ci, len(ranked), [I, J, m, m]))
                    ranked.append((base + 1, 3, ci, len(ranked), [I, J, I, m]))
                    if len(ms) > 1:
                        other = ms[(mi + 1) % len(ms)]
                        ranked.append((base + 2, 4, ci, len(ranked), [I, J, other, m]))
                for gi in range(len(gl)):
                    gg = gl[gi]
                    base = pi + gi + vi
                    ranked.append((base + 1, 5, ci, len(ranked), [I, J, gg]))
                    if ms:
                        ranked.append((base + 2, 6, ci, len(ranked), [I, J, gg, ms[0]]))
                        ranked.append((base + 2, 7, ci, len(ranked), [I, ms[0], J, gg]))
    ranked.sort(key=lambda t: (t[0], t[1], t[2], t[3]))
    units = []
    useen = set()
    for t in ranked:
        u = tuple(t[4])
        if len(u) > M or u in useen:
            continue
        useen.add(u)
        units.append(list(u))
        if len(units) >= 160:
            break

    # 乙、週期串目錄：每個槽位 (指令, 取法)，取法 h 最大、l 最小、d 由大到小輪、x 大小交替
    patterns = []
    if len(names) > 1:
        for a in names:
            for b in names:
                if a != b:
                    patterns.append([(a, 'h'), (b, 'd')])
                    patterns.append([(a, 'd'), (b, 'h')])
        if len(names) > 2:
            for a in names:
                for b in names:
                    for c in names:
                        if a != b and b != c and a != c:
                            patterns.append([(a, 'd'), (b, 'h'), (c, 'h')])
        for a in names:
            for b in names:
                if a != b:
                    patterns.append([(a, 'x'), (b, 'h')])
                    patterns.append([(a, 'h'), (a, 'h'), (b, 'h')])
        if len(names) > 2:
            for a in names:
                for b in names:
                    for c in names:
                        if a != b and b != c and a != c:
                            patterns.append([(a, 'd'), (b, 'x'), (c, 'h')])
                            patterns.append([(a, 'd'), (b, 'l'), (c, 'h')])
    else:
        for a in names:
            patterns.append([(a, 'd')])
            patterns.append([(a, 'x')])

    def render(pat, L):
        cnt = [0] * len(pat)
        atoms = []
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
        return atoms

    up = 0
    pp = 0
    turn = 0
    long_min = max(4, (M + 1) // 2)
    for r in range(len(results)):
        ii, atoms = results[r]
        spare = M - len(atoms)
        if spare <= 0:
            continue
        use_units = bool(units)
        if units and patterns and spare >= long_min:
            use_units = (turn % 2 == 0)
            turn += 1
        if not units and not patterns:
            continue
        extra = []
        if use_units:
            tries = 0
            while tries < len(units):
                u = units[up % len(units)]
                if len(extra) + len(u) > spare:
                    break
                extra.extend(u)
                up += 1
                tries += 1
            if not extra:
                # 放不下下一個單元時，找第一個放得下的
                for k in range(len(units)):
                    u = units[(up + k) % len(units)]
                    if len(u) <= spare:
                        extra = list(u)
                        break
        if not extra and patterns:
            pat = patterns[pp % len(patterns)]
            pp += 1
            extra = render(pat, spare)
        if extra:
            results[r] = (ii, list(atoms) + extra[:spare])

    # ---------- 第 3 代追加：近鄰換內容串（只佔用多餘的名額） ----------
    # 前兩代的分組鍵取自「別的指令共有的欄位」，同一組裡的兩筆常常其實是不同的東西
    # （例如同檔案不同位置），真正「同一個東西換了內容」（只差一兩個欄位）的兩筆很少被排在一起。
    # 這裡找出只差一兩個欄位的近鄰對 (i, j)：放 i、再放 j（換內容），接著用跟它相符的別的指令
    # 處理、或塞入別的東西擠掉它、或掃過其他指令，讓「沿用舊內容記帳」的錯誤現形。
    # 名額來源：先用「完全被別串涵蓋」的串（同起始設定、是另一串的前綴，刪掉不少任何一步檢查），
    # 不夠時才從最後排出的隨機串取，最多 n // 20 串。
    def init_key(q):
        return hz(inits[q])

    near = []
    for a in names:
        ps = params[a]
        if len(ps) < 2 or len(fields_of(a)) < 2:
            continue
        cand_pairs = []
        for x in range(len(ps)):
            for y in range(len(ps)):
                if x == y:
                    continue
                p = ps[x]
                q = ps[y]
                if not (isinstance(p, dict) and isinstance(q, dict)):
                    continue
                d = differs(p, q)
                if d <= 0:
                    continue
                allk = []
                for f in list(p) + list(q):
                    if f not in allk:
                        allk.append(f)
                same = len(allk) - d
                if same <= 0 or d > 2:
                    continue
                numeric = 0
                for f in allk:
                    if f in p and f in q and hz(p[f]) != hz(q[f]):
                        if isinstance(p[f], (int, float)) and isinstance(q[f], (int, float)) \
                                and not isinstance(p[f], bool) and not isinstance(q[f], bool):
                            numeric += 1
                cand_pairs.append((d, numeric, -score(p) - score(q), x, y))
        cand_pairs.sort()
        for t in cand_pairs[:12]:
            near.append([t[0], 0, t[1], -len(fields_of(a)), len(near), a, t[3], t[4]])

    def related(a, i):
        p = params[a][i]
        ms = []
        for b in names:
            if b == a:
                continue
            got = []
            for bi in reversed(order[b]):
                q = params[b][bi]
                if not (isinstance(p, dict) and isinstance(q, dict)):
                    continue
                com = [f for f in q if f in p]
                if not com:
                    continue
                ok = True
                for f in com:
                    if hz(p[f]) != hz(q[f]):
                        ok = False
                if ok:
                    got.append((b, bi))
            ms.extend(got[:2])
        return ms

    def unrelated_cmds(a):
        gs = []
        for b in names:
            if b == a:
                continue
            got = []
            for bi in reversed(order[b]):
                q = params[b][bi]
                if isinstance(q, dict) and not [f for f in q if f in fields_of(a)]:
                    got.append((b, bi))
            gs.extend(got[:1])
        return gs

    def others_of(a, i, j):
        p = params[a][i]
        q = params[a][j]
        sh = [f for f in p if f in q and hz(p[f]) == hz(q[f])] if isinstance(p, dict) and isinstance(q, dict) else []
        res = []
        for k in reversed(order[a]):
            r = params[a][k]
            if k == i or k == j or not isinstance(r, dict):
                continue
            if sh and all(f in r and hz(r[f]) == hz(p[f]) for f in sh):
                continue
            res.append((a, k))
        return res

    def pad(atoms, tail):
        atoms = list(atoms)
        if tail:
            t = 0
            while len(atoms) < M:
                atoms.append(tail[t % len(tail)])
                t += 1
        return atoms[:M]

    for t in near:
        t[1] = 0 if related(t[5], t[6]) else 1
    near.sort(key=lambda t: (t[0], t[1], t[2], t[3], t[4]))
    plan = []
    for p in range(min(6, len(near))):
        for fam in range(5):
            plan.append((p + fam, fam, p))
    plan.sort()
    built = []
    bfam = []
    for (pr, fam, p) in plan:
        if p < len(near):
            t = near[p]
            a, i, j = t[5], t[6], t[7]
            I = (a, i)
            J = (a, j)
            ms = related(a, i)
            free = unrelated_cmds(a)
            oth = others_of(a, i, j)
            if fam == 0:
                seq = [I, J] + ms + free
                built.append(pad(seq, ms + oth + free))
            elif fam == 1:
                seq = [I, J] + oth + ms
                built.append(pad(seq, ms + free))
            elif fam == 2:
                seq = [J, I] + ms + oth + free
                built.append(pad(seq, ms + free))
            elif fam == 3:
                seq = [I] + oth[:2] + [J] + ms + oth
                built.append(pad(seq, ms + free))
            else:
                seq = [I, J, I, J] + ms + free
                for b in names:
                    if b != a:
                        seq += [(b, bi) for bi in reversed(order[b])]
                built.append(pad(seq, ms + oth))
            bfam.append(fam)
    init_order2 = sorted(range(len(inits)), key=lambda q: (score(inits[q]), q))
    targets = []
    tseen = set()
    for k in range(len(built)):
        atoms = built[k]
        if not atoms:
            continue
        if bfam[k] in (1, 3):
            q = init_order2[0]
        else:
            q = init_order2[(k // 2) % len(init_order2)]
        key = (init_key(q), tuple(atoms))
        if key in tseen:
            continue
        tseen.add(key)
        targets.append((q, atoms))

    if targets:
        # 找出完全被涵蓋的串
        redundant = []
        keyed_res = [(init_key(ii), tuple(atoms)) for ii, atoms in results]
        for r in range(len(results)):
            kr, ar = keyed_res[r]
            for r2 in range(len(results)):
                if r2 == r:
                    continue
                k2, a2 = keyed_res[r2]
                if k2 != kr or len(a2) < len(ar):
                    continue
                if a2[:len(ar)] == ar and (len(a2) > len(ar) or r2 < r):
                    redundant.append(r)
                    break
        slots = list(redundant)
        extra_cap = max(0, n // 20 - len(slots))
        r = len(results) - 1
        while extra_cap > 0 and r >= n_sys:
            if r not in slots:
                slots.append(r)
                extra_cap -= 1
            r -= 1
        slots = slots[:len(targets)]
        slots.sort()
        for k in range(len(slots)):
            results[slots[k]] = targets[k]


    out = []
    for ii, atoms in results[:n]:
        out.append({'init': inits[ii], 'ops': [[nm, params[nm][idx]] for nm, idx in atoms]})
    return out
