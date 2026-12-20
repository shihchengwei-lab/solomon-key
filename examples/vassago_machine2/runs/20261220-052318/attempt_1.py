# 瓦沙克有狀態出題器第 2 代：在第 1 代上加入週期樣式（2/3/4 拍循環、輪換參數、前綴+循環、兩段式循環）的系統題與隨機題。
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

    # ---------- generation 1 systematic categories ----------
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

    def round_robin(cats):
        res = []
        pos = [0] * len(cats)
        progressed = True
        while progressed:
            progressed = False
            for ci in range(len(cats)):
                if pos[ci] < len(cats[ci]):
                    res.append(cats[ci][pos[ci]])
                    pos[ci] += 1
                    progressed = True
        return res

    systematic1 = round_robin([cat_rep, cat_pair, cat_cycle, cat_all])

    # ---------- generation 2: periodic patterns ----------
    def slot_idx(name, var, count):
        if var == 'hi':
            return hi[name]
        if var == 'lo':
            return lo[name]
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

    def vs_hl(k):
        if lo[k] != hi[k]:
            return ['hi', 'lo']
        return ['hi']

    def has_cyc(k):
        return len(params[k]) > 1

    tierA = []
    tierB = []
    tierC = []
    tierD = []
    tierE = []
    tierG = []
    tierH = []
    tierI = []

    for a in names:
        for b in names:
            if a == b:
                continue
            for va in vs_hl(a):
                for vb in vs_hl(b):
                    tierA.append(expand([], [(a, va), (b, vb)], M))
            if has_cyc(a):
                tierC.append(expand([], [(a, 'cyc'), (b, 'hi')], M))
                tierC.append(expand([], [(a, 'cyc'), (b, 'lo')], M))
                tierC.append(expand([], [(a, 'cycd'), (b, 'hi')], M))
            tierE.append(expand([], [(a, 'hi'), (a, 'hi'), (b, 'hi')], M))
            tierE.append(expand([], [(a, 'hi'), (b, 'hi'), (b, 'hi')], M))
            if lo[b] != hi[b]:
                tierE.append(expand([], [(a, 'hi'), (a, 'hi'), (b, 'lo')], M))
                tierE.append(expand([], [(a, 'hi'), (b, 'lo'), (b, 'lo')], M))
            for k in [1, 3, 7]:
                if 2 * k < M:
                    tierI.append(two_phase([(a, 'hi'), (b, 'hi')], 2 * k, [(b, 'hi')], M))
                    tierI.append(two_phase([(b, 'hi')], k, [(a, 'hi'), (b, 'hi')], M))
            for k in [1, 2, 3, 5, 7]:
                if k < M:
                    tierH.append([(a, hi[a])] * k + [(b, hi[b])] * (M - k))
                    if lo[a] != hi[a]:
                        tierH.append([(a, lo[a])] * k + [(b, hi[b])] * (M - k))

    if len(names) >= 3:
        for perm in itertools.permutations(names, 3):
            a, b, c = perm
            base = [(a, 'hi'), (b, 'hi'), (c, 'hi')]
            tierB.append(expand([], base, M))
            for pos in range(3):
                nm = perm[pos]
                if lo[nm] != hi[nm]:
                    sl = list(base)
                    sl[pos] = (nm, 'lo')
                    tierB.append(expand([], sl, M))
                if has_cyc(nm):
                    sl = list(base)
                    sl[pos] = (nm, 'cyc')
                    tierB.append(expand([], sl, M))
    if len(names) >= 4:
        for perm in itertools.permutations(names, 4):
            tierG.append(expand([], [(x, 'hi') for x in perm], M))
            for pos in range(4):
                nm = perm[pos]
                if has_cyc(nm):
                    sl = [(x, 'hi') for x in perm]
                    sl[pos] = (nm, 'cyc')
                    tierG.append(expand([], sl, M))

    for c in names:
        pre_vars = ['hi']
        if lo[c] != hi[c]:
            pre_vars.append('lo')
        for vc in pre_vars:
            for a in names:
                for b in names:
                    if a == b or a == c:
                        continue
                    tierD.append(expand([(c, vc)], [(a, 'hi'), (b, 'hi')], M))
                    if lo[b] != hi[b]:
                        tierD.append(expand([(c, vc)], [(a, 'hi'), (b, 'lo')], M))
            if len(names) >= 3:
                for perm in itertools.permutations([x for x in names if x != c], 2):
                    a, b = perm
                    tierD.append(expand([(c, vc)], [(a, 'hi'), (b, 'hi'), (c, vc)], M))

    systematic2 = round_robin([tierA, tierB, tierC, tierI, tierE, tierD, tierH, tierG])

    results = []
    keys = set()
    cap_total = max(1, (3 * n) // 4)
    j = [0]

    def add_sys(atoms):
        ii = j[0] % len(inits)
        j[0] += 1
        key = (ii, tuple(atoms))
        if key in keys:
            return False
        keys.add(key)
        results.append((ii, atoms))
        return True

    i1 = 0
    i2 = 0
    while len(results) < cap_total and (i1 < len(systematic1) or i2 < len(systematic2)):
        if i1 < len(systematic1):
            add_sys(systematic1[i1])
            i1 += 1
        if len(results) >= cap_total:
            break
        if i2 < len(systematic2):
            add_sys(systematic2[i2])
            i2 += 1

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
        r = nxt() % 6
        if r <= 1:
            var = 'hi'
        elif r == 2:
            var = 'lo'
        elif r == 3:
            var = 'cyc' if has_cyc(nm) else 'hi'
        elif r == 4:
            var = 'cycd' if has_cyc(nm) else 'lo'
        else:
            var = nxt() % len(params[nm])
        return (nm, var)

    def gen_periodic():
        L = M if nxt() % 10 < 7 else randint(1, M)
        plen = 0
        if nxt() % 2 == 0:
            plen = randint(1, 3)
        prefix = [rand_slot() for i in range(plen)]
        p = randint(1, 4)
        slots = [rand_slot() for i in range(p)]
        if p >= 2 and nxt() % 2 == 0:
            names_in = set(x[0] for x in slots)
            if len(names_in) == 1 and len(names) > 1:
                other = names[nxt() % len(names)]
                if other != slots[0][0]:
                    slots[-1] = (other, 'hi')
        return expand(prefix, slots, L)

    def gen_two_phase():
        L = M
        p1 = [rand_slot() for i in range(randint(1, 3))]
        p2 = [rand_slot() for i in range(randint(1, 3))]
        cut = randint(1, max(1, L - 1))
        return two_phase(p1, cut, p2, L)

    def gen_random():
        style = nxt() % 9
        if style >= 7:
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
