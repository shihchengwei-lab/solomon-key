# 瓦沙克有狀態出題器第 3 代（改良第 1 代）：第 1 代的系統類別與隨機串原樣保留（隨機串的種子流不變），
# 只把隨機尾端的一小段（約 n/10）換成「共用同一個鍵」的定向串：同鍵換值再移除、移除兩次、空時先移除。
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

    # ---------- 定向串：不同指令共用同一個鍵值 ----------
    def keyish(d):
        out = []
        if isinstance(d, dict):
            for f in d:
                v = d[f]
                if isinstance(v, bool) or isinstance(v, float):
                    continue
                if isinstance(v, (str, int, tuple)):
                    out.append((f, v))
        return out

    fv = {}
    for k in names:
        fv[k] = [keyish(p) for p in params[k]]

    def linked(a, b):
        # (a 的參數索引們, b 的參數索引們)，以共用值分組；字串值不管欄位，整數要同欄位
        groups = []
        seen = []
        for i in order[a]:
            for (f, v) in fv[a][i]:
                tag = ('s', v) if isinstance(v, str) else ('f', f, v)
                if tag in seen:
                    continue
                seen.append(tag)
                A = []
                for i2 in order[a]:
                    for (f2, v2) in fv[a][i2]:
                        if (isinstance(v, str) and isinstance(v2, str) and v2 == v) or \
                           (not isinstance(v, str) and f2 == f and v2 == v and type(v2) == type(v)):
                            A.append(i2)
                            break
                B = []
                for k2 in order[b]:
                    for (f2, v2) in fv[b][k2]:
                        if (isinstance(v, str) and isinstance(v2, str) and v2 == v) or \
                           (not isinstance(v, str) and f2 == f and v2 == v and type(v2) == type(v)):
                            B.append(k2)
                            break
                if A and B:
                    groups.append((A, B))
        return groups

    per_pair = []
    for a in names:
        for b in names:
            if a == b:
                continue
            lst = []
            for (A, B) in linked(a, b):
                a0 = A[0]
                a1 = A[-1]
                b0 = B[0]
                b1 = B[-1]
                other = [i for i in reversed(order[a]) if i not in A]
                pat = [(a, a0), (a, a1), (b, b0), (b, b0), (a, a1), (a, a0), (b, b1), (b, b1)]
                lst.append(pat)
                if other:
                    lst.append([(a, other[0])] + [(a, a1), (a, a0), (b, b0), (b, b0), (a, a0), (b, b1)])
                lst.append([(b, b0), (a, a1), (b, b0), (b, b0), (a, a0), (a, a1), (b, b1)])
            if lst:
                per_pair.append(lst)
    targeted = []
    pp = [0] * len(per_pair)
    progressed = True
    while progressed:
        progressed = False
        for ci in range(len(per_pair)):
            if pp[ci] < len(per_pair[ci]):
                pat = per_pair[ci][pp[ci]]
                pp[ci] += 1
                progressed = True
                atoms = []
                while len(atoms) < M:
                    atoms.extend(pat)
                targeted.append(atoms[:M])
    tq = []
    tkeys = set()
    for t, atoms in enumerate(targeted):
        key = (t % len(inits), tuple(atoms))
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
