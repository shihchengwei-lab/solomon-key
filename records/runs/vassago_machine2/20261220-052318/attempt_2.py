# 瓦沙克有狀態出題器第 2 代（改良）：保留第 1 代系統題與隨機題；新增每個系統樣式對所有起始設定交叉、
# 中間值參數、前綴+重複、兩段式（先活躍再荒廢）、週期中插入異常值（例如零步）與全指令輪轉。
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
    for k in names:
        ps = params[k]
        idxs = sorted(range(len(ps)), key=lambda i, ps=ps: (score(ps[i]), i))
        order[k] = idxs
        hi[k] = idxs[-1]
        lo[k] = idxs[0]
        mid[k] = idxs[len(idxs) // 2]

    NI = len(inits)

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

    # ---------- generation 1 systematic categories (kept) ----------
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

    systematic1 = round_robin([cat_rep, cat_pair, cat_cycle, cat_all])

    # ---------- helpers for patterned sequences ----------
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

    def inject(slots, target, vinj, occ):
        atoms = list(expand([], slots, M))
        p = len(slots) * occ + target
        if p < len(atoms):
            nm = slots[target][0]
            atoms[p] = (nm, slot_idx(nm, vinj, 0))
        return atoms

    pairs = [(a, b) for a in names for b in names if a != b]
    trips = list(itertools.permutations(names, 3)) if len(names) >= 3 else []

    # ---------- new systematic families (each crossed with start settings) ----------
    per_k = []
    for k in names:
        seen = []
        for idx in [hi[k], lo[k], mid[k]] + order[k]:
            if idx not in seen:
                seen.append(idx)
        per_k.append([[(k, idx)] * M for idx in seen])
    famF = round_robin(per_k)

    famA = []
    VA = [('cyc', 'hi'), ('hi', 'hi'), ('cyc', 'lo'), ('cyc', 'mid'), ('hi', 'lo'),
          ('mid', 'hi'), ('mid', 'lo'), ('lo', 'hi'), ('mid', 'mid'), ('cycd', 'hi'),
          ('cyc', 'cyc'), ('lo', 'lo')]
    for va, vb in VA:
        for a, b in pairs:
            if ok(a, va) and ok(b, vb):
                famA.append(expand([], [(a, va), (b, vb)], M))

    famB = []
    VB = [('cyc', 'hi', 'hi'), ('hi', 'hi', 'hi'), ('cyc', 'mid', 'hi'), ('cyc', 'lo', 'hi'),
          ('cyc', 'hi', 'lo'), ('mid', 'hi', 'hi'), ('hi', 'lo', 'hi'), ('cyc', 'cyc', 'hi')]
    for vs in VB:
        for perm in trips:
            if all(ok(perm[i], vs[i]) for i in range(3)):
                famB.append(expand([], [(perm[i], vs[i]) for i in range(3)], M))

    famE = []
    VE = [('cyc', 'hi', 'lo', 2), ('cyc', 'mid', 'lo', 2), ('cyc', 'hi', 'lo', 4),
          ('hi', 'hi', 'lo', 3), ('cyc', 'lo', 'hi', 2), ('cyc', 'hi', 'mid', 2),
          ('mid', 'hi', 'lo', 3), ('cyc', 'hi', 'lo', 6)]
    for va, vb, vinj, occ in VE:
        for a, b in pairs:
            if ok(a, va) and ok(b, vb) and ok(b, vinj):
                famE.append(inject([(a, va), (b, vb)], 1, vinj, occ))
    VE3 = [('cyc', 'hi', 'hi', 'lo', 2), ('cyc', 'mid', 'hi', 'lo', 2), ('cyc', 'hi', 'hi', 'lo', 4)]
    for va, vb, vc, vinj, occ in VE3:
        for a, b, c in trips:
            if ok(a, va) and ok(b, vb) and ok(c, vc) and ok(b, vinj):
                famE.append(inject([(a, va), (b, vb), (c, vc)], 1, vinj, occ))

    famD = []
    VD = [('hi', 'hi', 7, 'hi'), ('mid', 'hi', 7, 'hi'), ('cyc', 'hi', 7, 'lo'),
          ('hi', 'hi', 4, 'hi'), ('hi', 'hi', 9, 'hi'), ('mid', 'hi', 4, 'lo'),
          ('mid', 'mid', 7, 'mid'), ('lo', 'hi', 7, 'hi')]
    for va, vb, k, v2 in VD:
        for a, b in pairs:
            if 2 * k < M and ok(a, va) and ok(b, vb) and ok(b, v2):
                famD.append(two_phase([(a, va), (b, vb)], 2 * k, [(b, v2)], M))
    for k in (7, 4):
        for a, b, c in trips:
            if 2 * k < M:
                famD.append(two_phase([(a, 'hi'), (b, 'hi')], 2 * k, [(a, 'hi'), (c, 'hi')], M))

    famC = []
    VC = [('hi', 'hi', 1), ('hi', 'lo', 1), ('mid', 'hi', 1), ('hi', 'cyc', 1), ('hi', 'hi', 2),
          ('lo', 'hi', 1), ('mid', 'lo', 2), ('hi', 'mid', 3), ('cyc', 'hi', 3)]
    for va, vb, k in VC:
        for a, b in pairs:
            if k < M and ok(a, va) and ok(b, vb):
                famC.append(expand([(a, va)] * k, [(b, vb)], M))
    VC3 = [('hi', 'cyc', 'hi'), ('hi', 'hi', 'hi'), ('mid', 'cyc', 'hi'), ('lo', 'cyc', 'hi'),
           ('hi', 'cyc', 'lo')]
    for vc, va, vb in VC3:
        for c, a, b in trips:
            if ok(c, vc) and ok(a, va) and ok(b, vb):
                famC.append(expand([(c, vc)], [(a, va), (b, vb)], M))

    famG = []
    if len(names) >= 3:
        rots = []
        for r in range(len(names)):
            rots.append(names[r:] + names[:r])
        rots = rots + [list(reversed(x)) for x in rots]
        for vfun in ('cyc', 'hi', 'mid'):
            for rot in rots:
                slots = []
                for x in rot:
                    if vfun == 'cyc':
                        v = 'cyc' if has_cyc(x) else 'hi'
                    elif vfun == 'mid':
                        v = 'mid' if ok(x, 'mid') else 'hi'
                    else:
                        v = 'hi'
                    slots.append((x, v))
                famG.append(expand([], slots, M))

    systematic2 = round_robin([famF, famA, famB, famE, famD, famC, famG])

    span = NI if NI <= 4 else 4
    new_items = []
    for t in range(len(systematic2)):
        atoms = systematic2[t]
        base = 0 if span == NI else t % NI
        for d in range(span):
            new_items.append(((base + d) % NI, atoms))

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

    cap_total = max(1, (3 * n) // 4)
    j = 0
    i1 = 0
    i2 = 0
    while len(results) < cap_total and (i1 < len(systematic1) or i2 < len(new_items)):
        if i1 < len(systematic1):
            ii = j % NI
            j += 1
            add(ii, systematic1[i1])
            i1 += 1
        for r in range(2):
            if len(results) >= cap_total:
                break
            while i2 < len(new_items):
                ii, at = new_items[i2]
                i2 += 1
                if add(ii, at):
                    break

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
            var = 'hi'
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
                pos = names.index(cur)
                other = names[(pos + 1 + nxt() % (len(names) - 1)) % len(names)]
                slots[-1] = (other, 'hi' if nxt() % 2 == 0 else 'mid')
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

    def gen_random():
        style = nxt() % 10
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
        out.append({'init': inits[ii], 'ops': [[nm, params[nm][idx]] for nm, idx in atoms]})
    return out
