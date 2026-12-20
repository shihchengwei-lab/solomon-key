# 瓦沙克有狀態出題器第 4 代（改良第 1 代）：第 1 代的系統類別與隨機串原樣保留（隨機串種子流不變），
# 只把隨機尾端約 n/10 換成定向串：找出「跟別的指令共用欄位」的（組合）鍵，同鍵換內容重放後，
# 再用其他鍵擠滿容量、用同鍵移除/查詢、或掃過所有指令。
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

    # ---------- 定向串：同一個鍵（可能是多欄位組合鍵）先放一次、再換內容放一次，之後擠滿/移除/掃過 ----------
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
        for f in set(list(p) + list(q)):
            if f not in p or f not in q or hz(p[f]) != hz(q[f]):
                c += 1
        return c

    def subsets(fs):
        out = []
        m = len(fs)
        if m > 6:
            fs = fs[:6]
            m = 6
        for mask in range(1, 1 << m):
            sub = [fs[i] for i in range(m) if mask >> i & 1]
            if len(sub) < m:
                out.append(sub)
        return out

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

    def fill(prefix, tail):
        atoms = list(prefix)
        if tail:
            t = 0
            while len(atoms) < M:
                atoms.append(tail[t % len(tail)])
                t += 1
        return atoms[:M]

    def build(cand, v, pair, fam):
        a, F, g, gorder, good = cand
        i, j = pair
        others = [pr for pr in gorder if pr != v]
        flood_hi = [(a, g[pr][-1]) for pr in others]
        flood_hi.sort(key=lambda t: (-score(params[a][t[1]]), t[1]))
        flood_lo = [(a, g[pr][0]) for pr in others]
        filler = flood_hi if flood_hi else [(a, j)]
        match = []
        sweep = []
        for b in names:
            if b == a:
                continue
            for bi in order[b]:
                pb = params[b][bi]
                if proj(pb, F) == v:
                    match.append((b, bi))
            for bi in reversed(order[b]):
                sweep.append((b, bi))
        if fam == 0:
            return fill([(a, i), (a, j)], filler)
        if fam == 1:
            pre = [(a, i), (a, j)]
            if match:
                pre += [match[0], match[0], (a, i)] + match + [(a, j), (a, i)]
            else:
                pre += sweep
            return fill(pre, filler)
        if fam == 2:
            return fill([(a, i), (a, j)] + sweep, filler)
        if fam == 3:
            return fill([(a, i), (a, j), (a, i), (a, j)], filler)
        if fam == 4:
            mid = flood_lo[:2]
            return fill([(a, i)] + mid + [(a, j)], filler)
        return fill([(a, j), (a, i)] + match + [(a, j)], filler)

    init_order = sorted(range(len(inits)), key=lambda q: (score(inits[q]), q))
    rounds = [(0, 0), (0, 1), (0, 2), (1, 0), (0, 3), (1, 1), (0, 4), (2, 0), (1, 2), (0, 5), (1, 3), (2, 1), (3, 0)]
    targeted = []
    if cands:
        for (p, fam) in rounds:
            for cand in cands:
                a = cand[0]
                for v in cand[4][:3]:
                    pl = pairs_in(a, cand[2][v])
                    if p >= len(pl):
                        continue
                    atoms = build(cand, v, pl[p], fam)
                    if not atoms:
                        continue
                    if (p, fam) == (0, 0):
                        for q in init_order[:3]:
                            targeted.append((q, atoms))
                    else:
                        targeted.append((init_order[len(targeted) % min(3, len(init_order))], atoms))
    tq = []
    tkeys = set()
    for ii, atoms in targeted:
        key = (ii, tuple(atoms))
        if key in keys or key in tkeys:
            continue
        tkeys.add(key)
        tq.append(key)
    T = min(len(tq), n // 10, max(0, n - len(results)))
    tq = tq[:T]

    while len(results) < n - T:
        ii = nxt() % len(inits)
        atoms = gen_random()
        tries = 0
        while (ii, tuple(atoms)) in keys and tries < 20:
            ii = nxt() % len(inits)
            atoms = gen_random()
            tries += 1
        keys.add((ii, tuple(atoms)))
        results.append((ii, atoms))

    for (ii, at) in tq:
        if len(results) >= n:
            break
        results.append((ii, list(at)))

    out = []
    for ii, atoms in results[:n]:
        out.append({'init': inits[ii], 'ops': [[nm, params[nm][idx]] for nm, idx in atoms]})
    return out
