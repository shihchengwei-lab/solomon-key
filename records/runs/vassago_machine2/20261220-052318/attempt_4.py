# 瓦沙克有狀態出題器第 2 代（改良）：保留第 1 代系統題（同樣類別與輪流順序）與隨機題；
# 新增三組固定（不隨種子變）的長序列：
#   F1 同一指令在一個週期內用不同變體（例如 先切換、走零步、再走最大值）；
#   F2 連續區塊週期（a 連做 p 次、b 連做 q 次，含 7、14 這類長段）與三指令區塊；
#   F3 階段式（活躍→荒廢、活躍/荒廢反覆循環、活躍→荒廢→重建）。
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
    mid = {}
    numeric = {}
    for k in names:
        ps = params[k]
        idxs = sorted(range(len(ps)), key=lambda i, ps=ps: (score(ps[i]), i))
        order[k] = idxs
        hi[k] = idxs[-1]
        lo[k] = idxs[0]
        mid[k] = idxs[len(idxs) // 2]
        vals = []
        for p in ps:
            sv = score(p)
            if sv not in vals:
                vals.append(sv)
        numeric[k] = len(vals) > 1

    NI = len(inits)

    def weave(cats, weights=None):
        if weights is None:
            weights = [1] * len(cats)
        res = []
        pos = [0] * len(cats)
        progressed = True
        while progressed:
            progressed = False
            for ci in range(len(cats)):
                for w in range(weights[ci]):
                    if pos[ci] < len(cats[ci]):
                        res.append(cats[ci][pos[ci]])
                        pos[ci] += 1
                        progressed = True
        return res

    # ---------- generation 1 systematic categories (kept as is) ----------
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

    systematic1 = weave([cat_rep, cat_pair, cat_cycle, cat_all])

    # ---------- helpers ----------
    def has_cyc(k):
        return len(params[k]) > 1

    def ok(nm, var):
        if var in ('cyc', 'cycd'):
            return has_cyc(nm)
        if var == 'lo':
            return lo[nm] != hi[nm]
        if var == 'mid':
            return mid[nm] != hi[nm] and mid[nm] != lo[nm]
        return True

    def prim(k):
        if numeric[k]:
            return 'hi'
        if has_cyc(k):
            return 'cyc'
        return 'hi'

    def variants(k):
        if numeric[k]:
            vs = ['hi', 'lo']
            if ok(k, 'mid'):
                vs.append('mid')
            return vs
        if has_cyc(k):
            return ['cyc', 'hi', 'lo']
        return ['hi']

    VAR = {}
    for k in names:
        VAR[k] = variants(k)

    def vr(k, r):
        v = VAR[k]
        if r < len(v):
            return v[r]
        return None

    def slot_idx(name, var, count):
        if var == 'hi':
            return hi[name]
        if var == 'lo':
            return lo[name]
        if var == 'mid':
            return mid[name]
        if var == 'cyc':
            o = order[name]
            return o[count % len(o)]
        if var == 'cycd':
            o = order[name]
            return o[len(o) - 1 - (count % len(o))]
        if isinstance(var, int):
            return var % len(params[name])
        return hi[name]

    def expand(prefix, slots, L, counts=None):
        atoms = []
        if counts is None:
            counts = {}
        for (nm, var) in prefix:
            if len(atoms) >= L:
                break
            key = (nm, var)
            c = counts.get(key, 0)
            atoms.append((nm, slot_idx(nm, var, c)))
            counts[key] = c + 1
        if not slots:
            return atoms[:L]
        i = 0
        while len(atoms) < L:
            nm, var = slots[i % len(slots)]
            key = (nm, var)
            c = counts.get(key, 0)
            atoms.append((nm, slot_idx(nm, var, c)))
            counts[key] = c + 1
            i += 1
        return atoms[:L]

    def two_phase(slots1, len1, slots2, L):
        counts = {}
        first = expand([], slots1, min(len1, L), counts)
        rest = expand([], slots2, L - len(first), counts)
        return first + rest

    def expand_blocks(blocks, L, counts=None):
        atoms = []
        if counts is None:
            counts = {}
        total = 0
        for b in blocks:
            total += max(0, b[2])
        if total <= 0:
            return atoms
        i = 0
        while len(atoms) < L:
            nm, var, run = blocks[i % len(blocks)]
            for r in range(run):
                if len(atoms) >= L:
                    break
                key = (nm, var)
                c = counts.get(key, 0)
                atoms.append((nm, slot_idx(nm, var, c)))
                counts[key] = c + 1
            i += 1
        return atoms[:L]

    pairs = [(a, b) for a in names for b in names if a != b]
    perms3 = list(itertools.permutations(names, 3)) if len(names) >= 3 else []

    # ---------- F1: mixed variants of the same command inside one period ----------
    RC2 = [(0, 0), (0, 1), (1, 0), (1, 1), (0, 2), (2, 0), (1, 2), (2, 1), (2, 2)]
    f1_ab = []
    for ra, rb in RC2:
        for a, b in pairs:
            va = vr(a, ra)
            vb = vr(b, rb)
            if va is None or vb is None:
                continue
            f1_ab.append([(a, va, 1), (b, vb, 1)])
    RX = [(1, 0), (0, 1), (2, 0), (0, 2), (1, 2), (2, 1)]
    f1_abb = []
    f1_aab = []
    for x, y in RX:
        for a, b in pairs:
            vx = vr(b, x)
            vy = vr(b, y)
            if vx is not None and vy is not None:
                f1_abb.append([(a, prim(a), 1), (b, vx, 1), (b, vy, 1)])
            ux = vr(a, x)
            uy = vr(a, y)
            if ux is not None and uy is not None:
                f1_aab.append([(a, ux, 1), (a, uy, 1), (b, prim(b), 1)])
    f1_abc = []
    for r in (0, 1, 2):
        poss = [0] if r == 0 else [0, 1, 2]
        for p in poss:
            for tr in perms3:
                bl = []
                good = True
                for i in range(3):
                    v = vr(tr[i], r if i == p else 0)
                    if v is None:
                        good = False
                        break
                    bl.append((tr[i], v, 1))
                if good:
                    f1_abc.append(bl)
    f1_abbc = []
    for x, y in [(1, 0), (0, 1), (2, 0)]:
        for a, b, c in perms3:
            vx = vr(b, x)
            vy = vr(b, y)
            if vx is None or vy is None:
                continue
            f1_abbc.append([(a, prim(a), 1), (b, vx, 1), (b, vy, 1), (c, prim(c), 1)])
    F1 = [expand_blocks(bl, M) for bl in
          weave([f1_ab, f1_abb, f1_aab, f1_abc, f1_abbc], [2, 1, 1, 1, 1])]

    # ---------- F2: run-length block periods ----------
    RL2 = [(2, 1), (1, 2), (3, 1), (1, 3), (7, 1), (1, 7), (5, 1), (1, 5), (2, 2), (3, 3),
           (4, 1), (1, 4), (2, 5), (5, 2), (6, 1), (1, 6), (14, 1), (1, 14)]
    f2_pair = []
    for p, q in RL2:
        if p >= M and q >= M:
            continue
        for a, b in pairs:
            f2_pair.append([(a, prim(a), p), (b, prim(b), q)])
    f2_pairv = []
    for p, q in [(2, 1), (1, 2), (3, 1), (1, 3), (7, 1), (1, 7)]:
        for ra, rb in [(0, 1), (1, 0)]:
            for a, b in pairs:
                va = vr(a, ra)
                vb = vr(b, rb)
                if va is None or vb is None:
                    continue
                f2_pairv.append([(a, va, p), (b, vb, q)])
    RL3 = [(2, 1, 1), (1, 2, 1), (1, 1, 2), (3, 1, 1), (1, 3, 1), (1, 1, 3), (2, 1, 3),
           (3, 1, 2), (1, 1, 6), (1, 1, 7), (4, 1, 1), (2, 2, 1), (1, 2, 2)]
    f2_tri = []
    for p, q, r in RL3:
        for a, b, c in perms3:
            f2_tri.append([(a, prim(a), p), (b, prim(b), q), (c, prim(c), r)])
    F2 = [expand_blocks(bl, M) for bl in weave([f2_pair, f2_tri, f2_pairv], [2, 2, 1])]

    # ---------- F3: phases (active -> neglect, cycles, rebuild) ----------
    def phases(parts):
        counts = {}
        atoms = []
        for bl, ln in parts:
            if len(atoms) >= M:
                break
            ln = min(ln, M - len(atoms))
            if ln <= 0:
                continue
            atoms.extend(expand_blocks(bl, ln, counts))
        return atoms[:M]

    f3_two = []
    f3_single = []
    for fa, fb in ((1, 2), (2, 3), (1, 3), (3, 4), (1, 4)):
        cut = max(1, (M * fa) // fb)
        if cut >= M:
            continue
        for a, b in pairs:
            for c in names:
                f3_two.append(phases([([(a, prim(a), 1), (b, prim(b), 1)], cut),
                                      ([(c, prim(c), 1)], M - cut)]))
            if (fa, fb) != (1, 2):
                f3_single.append(phases([([(a, prim(a), 1)], cut),
                                         ([(b, prim(b), 1)], M - cut)]))
    f3_cycle = []
    for u, r in [(2, 3), (1, 3), (2, 7), (3, 7), (1, 7), (3, 2), (4, 4), (1, 14), (2, 2), (5, 3)]:
        for a, b in pairs:
            for c in names:
                bl = [(a, prim(a), 1), (b, prim(b), 1)] * u + [(c, prim(c), r)]
                f3_cycle.append(expand_blocks(bl, M))
    f3_three = []
    if M >= 3:
        t1 = M // 3
        t2 = M // 3
        for a, b in pairs:
            for c in names:
                act = [(a, prim(a), 1), (b, prim(b), 1)]
                f3_three.append(phases([(act, t1), ([(c, prim(c), 1)], t2), (act, M - t1 - t2)]))
    F3 = weave([f3_two, f3_cycle, f3_three, f3_single], [1, 2, 1, 1])

    new_items = weave([F1, F2, F3], [1, 1, 1])

    results = []
    keys = set()

    def add(ii, atoms):
        atoms = list(atoms)[:M]
        key = (ii, tuple(atoms))
        if key in keys:
            return False
        keys.add(key)
        results.append((ii, atoms))
        return True

    old_cap = max(1, (3 * n) // 10)
    j = 0
    for atoms in systematic1:
        if len(results) >= old_cap:
            break
        ii = j % NI
        j += 1
        add(ii, atoms)

    new_cap = max(old_cap, (82 * n) // 100)
    t = 0
    for atoms in new_items:
        if len(results) >= new_cap:
            break
        if not atoms:
            continue
        add(t % NI, atoms)
        t += 1
    if NI > 1:
        t = 0
        for atoms in new_items:
            if len(results) >= new_cap:
                break
            if not atoms:
                continue
            add((t + 1) % NI, atoms)
            t += 1

    # ---------- random part ----------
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

    def rand_slot():
        nm = names[nxt() % len(names)]
        r = nxt() % 7
        if r <= 1:
            var = prim(nm)
        elif r == 2:
            var = 'lo'
        elif r == 3:
            var = 'cyc' if has_cyc(nm) else 'hi'
        elif r == 4:
            var = 'cycd' if has_cyc(nm) else 'lo'
        elif r == 5:
            var = 'mid'
        else:
            var = nxt() % len(params[nm])
        return (nm, var)

    def diversify(slots):
        if len(slots) >= 2 and len(names) > 1:
            names_in = set(x[0] for x in slots)
            if len(names_in) == 1:
                cur = slots[0][0]
                p = names.index(cur)
                other = names[(p + 1 + nxt() % (len(names) - 1)) % len(names)]
                slots[-1] = (other, prim(other) if nxt() % 2 == 0 else 'mid')
        return slots

    def gen_periodic():
        L = M if nxt() % 10 < 7 else randint(1, M)
        plen = 0
        if nxt() % 2 == 0:
            plen = randint(1, 3)
        prefix = [rand_slot() for i in range(plen)]
        p = randint(1, 4)
        slots = [rand_slot() for i in range(p)]
        if nxt() % 4 != 0:
            slots = diversify(slots)
        return expand(prefix, slots, L)

    def gen_two_phase():
        L = M
        p1 = diversify([rand_slot() for i in range(randint(1, 3))])
        p2 = [rand_slot() for i in range(randint(1, 3))]
        cut = randint(1, max(1, L - 1))
        return two_phase(p1, cut, p2, L)

    def gen_inject():
        p = randint(2, 3)
        slots = diversify([rand_slot() for i in range(p)])
        atoms = list(expand([], slots, M))
        cnt = randint(1, 2)
        for c in range(cnt):
            pos = nxt() % len(atoms)
            nm = atoms[pos][0]
            r = nxt() % 3
            if r == 0:
                idx = lo[nm]
            elif r == 1:
                idx = hi[nm]
            else:
                idx = nxt() % len(params[nm])
            atoms[pos] = (nm, idx)
        return atoms

    def gen_blocks():
        k = randint(2, 3)
        bl = []
        for i in range(k):
            nm = names[nxt() % len(names)]
            vs = VAR[nm]
            v = vs[0] if nxt() % 2 == 0 else vs[nxt() % len(vs)]
            run = 1 if nxt() % 3 == 0 else randint(1, 7)
            bl.append((nm, v, run))
        return expand_blocks(bl, M)

    def gen_random():
        style = nxt() % 12
        if style >= 10:
            return gen_blocks()[:M]
        if style >= 8:
            return gen_inject()[:M]
        if style == 7:
            return gen_two_phase()[:M]
        if style >= 5:
            return gen_periodic()[:M]
        L = rand_len()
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

    while len(results) < n:
        ii = nxt() % NI
        atoms = gen_random()
        tries = 0
        while (ii, tuple(atoms)) in keys and tries < 20:
            ii = nxt() % NI
            atoms = gen_random()
            tries += 1
        keys.add((ii, tuple(atoms)))
        results.append((ii, atoms))

    out = []
    for ii, atoms in results[:n]:
        out.append({'init': inits[ii], 'ops': [[nm, params[nm][idx]] for nm, idx in atoms[:M]]})
    return out
