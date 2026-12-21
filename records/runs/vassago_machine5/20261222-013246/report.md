# Candidate evaluation: plan_sequences

- Candidate source: Claude Code CLI (claude -p)
- Attempts: 1
- Result: passed

## Contract rules

- R1 剛好回傳 n 串操作
- R2 每串都是 {'init', 'ops'}：init 是 pool 裡的某個起始設定，ops 是 [指令名, 參數] 的 list，指令名和參數都原封不動取自 pool，長度不超過 max_steps

## Baseline candidate

- goetia\hunters\vassago_machine_v2.py: passed；虔誠度舊題庫 20/20，第一份公開難題 9/10，HBase 快取公開題 8/9，Kafka 索引快取公開題 9/9，上一圈新錯 0/6，正確版本誤判 0/9，保留題 18/24

## Attempts

### Attempt 1: passed
- Benchmark: 虔誠度舊題庫 20/20，第一份公開難題 9/10，HBase 快取公開題 9/9，Kafka 索引快取公開題 9/9，上一圈新錯 0/6，正確版本誤判 0/9，保留題 18/24
- All checks passed

## Counterexamples

These inputs exposed failures in earlier candidates:

- None

## Refinement without AI

- Size: 6412 → 6407 (accepted)
- Recheck: passed；虔誠度舊題庫 20/20，第一份公開難題 9/10，HBase 快取公開題 9/9，Kafka 索引快取公開題 9/9，上一圈新錯 0/6，正確版本誤判 0/9，保留題 18/24

## Refinement

- Size: 6407 → 4593 syntax nodes; kept original

## Final candidate

```python
# 瓦沙克有狀態出題器第 3 代：第 1 代的系統題與隨機題原樣照排（同一個亂數流、同樣的順序），每一串第 1 代的操作都還在，
# 而且都是最後某一串的開頭。第 2 代的「整串新結構題」與「目錄尾巴」也原樣保留。
# 第 3 代只動第 2 代原本接「隨機尾巴」的那些空位：改接有目的的結構尾巴
# （猜角色的長週期題：一天多次切換、隔 14 天再切換、連續多日累積、兩個對象輪流、精準值後空轉多日；
#   以及「只差一個欄位的兩個參數」先後下、中間插別的指令的題），排不進去的空位才退回隨機尾巴。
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

    # ---- 第 2 代補強：以上是第 1 代原封不動的排法，以下只用多出來的空間 ----
    R = [(ii, list(atoms)[:M]) for ii, atoms in results[:n]]

    # 另一條亂數流：不動第 1 代的亂數流
    z2 = ((s ^ 0x5DEECE66D) * 0xD1B54A32D192ED03 + 0x8CB92BA72F3D8DD7) & MASK
    z2 = ((z2 ^ (z2 >> 30)) * 0xBF58476D1CE4E5B9) & MASK
    z2 = ((z2 ^ (z2 >> 27)) * 0x94D049BB133111EB) & MASK
    z2 = z2 ^ (z2 >> 31)
    if z2 == 0:
        z2 = 0x2545F4914F6CDD1D
    state2 = [z2]

    def nxt2():
        x = state2[0]
        x ^= (x << 13) & MASK
        x ^= x >> 7
        x ^= (x << 17) & MASK
        x &= MASK
        if x == 0:
            x = 0x2545F4914F6CDD1D
        state2[0] = x
        return x

    def cyc(k, count, start=0, rev=False):
        o = order[k]
        if rev:
            o = list(reversed(o))
        return [(k, o[(start + i) % len(o)]) for i in range(max(0, count))]

    def uniq(lst):
        got = []
        for x in lst:
            if x not in got:
                got.append(x)
        return got

    def alt(blk, modes, L):
        cnt = {}
        atoms = []
        i = 0
        while len(atoms) < L:
            k = blk[i % len(blk)]
            md = modes[i % len(modes)]
            i += 1
            o = order[k]
            t = cnt.get(k, 0)
            cnt[k] = t + 1
            if md == 'hi':
                idx = hi[k]
            elif md == 'lo':
                idx = lo[k]
            elif md == 'rev':
                idx = o[len(o) - 1 - (t % len(o))]
            else:
                idx = o[t % len(o)]
            atoms.append((k, idx))
        return atoms[:L]

    pairs = [(a, b) for a in names for b in names if a != b]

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

    P1 = []  # 先下一個設定，再把另一個指令的參數輪一遍
    for a, b in pairs:
        for idx in uniq([hi[a], lo[a]] + order[a])[:3]:
            P1.append([(a, idx)] + cyc(b, M - 1))
    P2 = []  # 兩個指令交錯，參數用不同方式挑
    for ma, mb in [('lo', 'hi'), ('cyc', 'cyc'), ('hi', 'lo'), ('lo', 'lo'),
                   ('hi', 'cyc'), ('cyc', 'hi'), ('lo', 'cyc'), ('cyc', 'lo'), ('rev', 'cyc')]:
        for a, b in pairs:
            P2.append(alt([a, b], [ma, mb], M))
    P3 = []  # 區塊循環：a a b / a b b / a a a b / a b b b
    for shp in [[0, 0, 1], [0, 1, 1], [0, 0, 0, 1], [0, 1, 1, 1]]:
        for ma, mb in [('cyc', 'cyc'), ('hi', 'cyc'), ('lo', 'cyc')]:
            for a, b in pairs:
                blk = [(a, b)[x] for x in shp]
                P3.append(alt(blk, [(ma, mb)[x] for x in shp], M))
    P4 = []  # 輪著填 → 插進別的指令 → 接著填
    for a, b in pairs:
        for idx in uniq([hi[a], lo[a]]):
            for h in uniq([min(M - 1, len(order[b])), max(1, M // 2), min(M - 1, len(order[b]) + 1)]):
                if h < 1:
                    continue
                seq = cyc(b, h) + [(a, idx)] + cyc(b, M, h)
                P4.append(seq[:M])
    P5 = []  # 三個以上指令輪流
    if len(names) >= 3:
        for a in names:
            for b in names:
                for c in names:
                    if a == b or b == c or a == c:
                        continue
                    P5.append(alt([a, b, c], ['cyc'], M))
                    P5.append(alt([a, b, b, c], ['hi', 'cyc', 'cyc', 'lo'], M))

    catalog = []
    seen_cat = set()
    for atoms in interleave([P1, P2, P4, P3, P5]):
        tk = tuple(atoms)
        if atoms and tk not in seen_cat:
            seen_cat.add(tk)
            catalog.append(atoms)

    # 找出完全是別串開頭（同一個起始設定）的第 1 代串：它抓得到的，那一串也抓得到
    cntR = len(R)
    by_init = {}
    for i in range(cntR):
        by_init.setdefault(R[i][0], []).append(i)
    redundant = [False] * cntR
    for i in range(cntR):
        ii, ai = R[i]
        la = len(ai)
        ta = tuple(ai)
        for j in by_init[ii]:
            if j == i:
                continue
            aj = R[j][1]
            if la > len(aj):
                continue
            if tuple(aj[:la]) != ta:
                continue
            if la < len(aj) or j < i:
                redundant[i] = True
                break

    final = []
    fkeys = set()
    for i in range(cntR):
        if not redundant[i]:
            fkeys.add((R[i][0], tuple(R[i][1])))

    cp = [0]
    jn = [0]

    def next_catalog(L):
        if not catalog:
            return []
        atoms = catalog[cp[0] % len(catalog)]
        cp[0] += 1
        return list(atoms[:L])

    def rand_tail(L):
        style = nxt2() % 4
        atoms = []
        if style == 0:
            for i in range(L):
                nm = names[nxt2() % len(names)]
                r = nxt2() % 4
                if r == 0:
                    idx = hi[nm]
                elif r == 1:
                    idx = lo[nm]
                else:
                    idx = nxt2() % len(params[nm])
                atoms.append((nm, idx))
        elif style == 1:
            nm = names[nxt2() % len(names)]
            atoms = cyc(nm, L, nxt2() % len(order[nm]), nxt2() % 2 == 1)
        elif style == 2:
            a = names[nxt2() % len(names)]
            b = names[nxt2() % len(names)]
            ms = ['hi', 'lo', 'cyc', 'rev']
            atoms = alt([a, b], [ms[nxt2() % 4], ms[nxt2() % 4]], L)
        else:
            nm = names[nxt2() % len(names)]
            idx = nxt2() % len(params[nm])
            k = 1 + nxt2() % L
            atoms = [(nm, idx)] * k
            if k < L:
                atoms = atoms + cyc(names[nxt2() % len(names)], L - k)
        return atoms[:L]

    # ---- 第 3 代補強：只改寫第 2 代原本接隨機尾巴的空位 ----
    assign = {}
    if catalog:
        feat = {}
        for k in names:
            scs = [score(p) for p in params[k]]
            feat[k] = (len(scs), len(set(scs)), scs)

        def pats(S, W, D):
            oS = order[S]
            scw = feat[W][2]
            oW = order[W]
            zW = lo[W]
            for idx in oW:
                if scw[idx] == 0:
                    zW = idx
                    break
            posw = [idx for idx in oW if scw[idx] > 0]
            mW = posw[0] if posw else hi[W]
            hW = hi[W]
            lW = lo[W]
            scd = feat[D][2]
            posd = [idx for idx in order[D] if scd[idx] > 0]
            dU = posd[0] if posd else lo[D]

            def bld(tokens, s0=0):
                outp = []
                c = s0
                for t in tokens:
                    if len(outp) >= M:
                        break
                    if isinstance(t, tuple):
                        outp.append((W, t[1]))
                    elif t == 's':
                        outp.append((S, oS[c % len(oS)]))
                        c += 1
                    elif t == 'a':
                        outp.append((S, oS[0]))
                    elif t == 'b':
                        outp.append((S, oS[1 % len(oS)]))
                    elif t == 'z':
                        outp.append((W, zW))
                    elif t == 'h':
                        outp.append((W, hW))
                    elif t == 'm':
                        outp.append((W, mW))
                    elif t == 'l':
                        outp.append((W, lW))
                    else:
                        outp.append((D, dU))
                return outp

            def rep(block):
                return block * (M // len(block) + 1)

            items = []
            # 切換、走 0、再切換、換日
            items.append((3, 8, bld(rep(['s', 'z', 's', 'd']))))
            # 冷落 14 天 + 剛好隔 14 天再切換
            tk = ['d', 'a', 'h', 'm', 'd', 'b'] + ['d'] * 14 + ['a', 'm'] + ['d'] * 14 + ['b', 'm'] + ['d'] * 15 + ['a'] + ['d'] * M
            items.append((21, 23, bld(tk)))
            # 每個對象各走一個精準值，再空轉到第 15 天以後
            cnt = min(len(posw), len(oS), 8)
            if cnt >= 1:
                tk = []
                for i in range(cnt):
                    tk = tk + ['s', ('p', posw[i]), 'd']
                tk = tk + ['d'] * M
                items.append((2 * cnt + 14, 2 * cnt + 16, bld(tk)))
            # 一天試三次切換
            items.append((20, 28, bld(rep(['s', 's', 's', 'd']))))
            # 兩個對象每天輪流、每天都走
            items.append((20, 22, bld(rep(['a', 'h', 'd', 'b', 'h', 'd']))))
            # 換一位之後連續多日都走
            items.append((15, 18, bld(['d', 'b'] + rep(['m', 'd']))))
            if cnt >= 1:
                tk = []
                if len(posw) > cnt:
                    rot = posw[cnt:] + posw[:cnt]
                    for i in range(cnt):
                        tk = tk + ['s', ('p', rot[i]), 'd']
                    need5 = 2 * cnt + 14
                else:
                    for i in range(cnt):
                        tk = tk + ['s', ('p', posw[i]), ('p', posw[i]), 'd']
                    need5 = 3 * cnt + 14
                tk = tk + ['d'] * M
                items.append((need5, need5 + 2, bld(tk, 1)))
            items.append((15, 18, bld(['d', 'a'] + rep(['h', 'd']))))
            items.append((20, 21, bld(rep(['s', 's', 'd']))))
            items.append((3, 7, bld(rep(['s', 'l', 's', 'h', 'h', 's', 'd']))))
            return items

        qa = []
        if len(names) >= 3 and M >= 3:
            triples = []
            ti = 0
            for a in names:
                for b in names:
                    if a == b:
                        continue
                    for c in names:
                        if c == a or c == b:
                            continue
                        npa, dsa = feat[a][0], feat[a][1]
                        npb, dsb = feat[b][0], feat[b][1]
                        npc = feat[c][0]
                        sv = 3 if (npa >= 2 and dsa == 1) else (2 if npa >= 2 else 0)
                        wv = 3 if dsb >= 2 else (1 if npb >= 2 else 0)
                        dv = 3 if npc == 1 else 0
                        triples.append((-(sv + wv + dv), ti, a, b, c))
                        ti += 1
            triples.sort()
            top = triples[:4]
            gi = 0
            while gi < len(top):
                gj = gi
                while gj < len(top) and top[gj][0] == top[gi][0]:
                    gj += 1
                lists = [pats(t[2], t[3], t[4]) for t in top[gi:gj]]
                for it in interleave(lists):
                    qa.append(('A', it[0], it[1], it[2]))
                gi = gj

        # 只差部分欄位的兩個參數（例如同一把鑰匙、不同類型）先後下，中間／後面插別的指令
        perX = []
        for X in names:
            ps = params[X]
            prs = []
            for i in range(len(ps)):
                pi = ps[i]
                if not isinstance(pi, dict) or len(pi) < 2:
                    continue
                for j2 in range(i + 1, len(ps)):
                    pj = ps[j2]
                    if not isinstance(pj, dict) or len(pj) != len(pi):
                        continue
                    diff = 0
                    ok = True
                    for key in pi:
                        if key not in pj:
                            ok = False
                            break
                        if pi[key] != pj[key]:
                            diff += 1
                    if ok and 1 <= diff < len(pi):
                        prs.append((diff, i, j2))
            prs.sort()
            prs = prs[:60]
            if not prs:
                continue
            dp = []
            for pr in prs:
                dp.append((pr[1], pr[2]))
                dp.append((pr[2], pr[1]))
            others = [k for k in names if k != X]
            combos = [('n',)]
            for y in others:
                combos.append(('1', y))
            for y in others:
                for zz in others:
                    combos.append(('2', y, zz))
            ul = []
            for t in range((min(len(dp) * len(combos), 240))):
                i, j2 = dp[t % len(dp)]
                cb = combos[(t // len(dp) + t) % len(combos)]
                if cb[0] == 'n':
                    ul.append([(X, i), (X, j2)])
                elif cb[0] == '1':
                    y = cb[1]
                    oy = order[y]
                    ul.append([(X, i), (X, j2), (y, oy[t % len(oy)])])
                else:
                    y = cb[1]
                    zz = cb[2]
                    oy = order[y]
                    oz = order[zz]
                    ul.append([(X, i), (y, oy[t % len(oy)]), (X, j2), (zz, oz[(t // 2) % len(oz)])])
            perX.append(ul)
        units = interleave(perX)
        qb = []
        if units and M >= 3:
            nb = min(20, (len(units) + 2) // 3)
            qb = [('B', 3, min(M, 12), None)] * nb

        slots = []
        tc = 0
        for i in range(cntR):
            if redundant[i]:
                continue
            T = M - len(R[i][1])
            if T > 0:
                if tc % 2 == 1:
                    slots.append((T, i))
                tc += 1
        avail = sorted(slots)
        up = 0
        for item in interleave([qa, qb]):
            if not avail:
                break
            need = item[1]
            want = item[2]
            pick = -1
            for si in range(len(avail)):
                if avail[si][0] >= want:
                    pick = si
                    break
            if pick < 0 and avail[-1][0] >= need:
                pick = len(avail) - 1
            if pick < 0:
                continue
            if item[0] == 'A':
                T, i = avail.pop(pick)
                ext = list(item[3][:T])
                if not ext:
                    avail.insert(pick, (T, i))
                    continue
                assign[i] = ext
            else:
                if up >= len(units):
                    continue
                T, i = avail.pop(pick)
                ext = []
                while len(ext) < T and up < len(units):
                    ext.extend(units[up])
                    up += 1
                assign[i] = ext[:T]

    tcount = 0
    for i in range(cntR):
        ii, atoms = R[i]
        if redundant[i]:
            got = None
            for tries in range(len(inits) * 3 + 3):
                cand = next_catalog(M)
                if not cand:
                    cand = rand_tail(M)
                nii = jn[0] % len(inits)
                jn[0] += 1
                key = (nii, tuple(cand))
                if key not in fkeys:
                    got = (nii, cand)
                    break
            if got is None:
                nii = nxt2() % len(inits)
                cand = rand_tail(M)
                got = (nii, cand)
            fkeys.add((got[0], tuple(got[1])))
            final.append(got)
            continue
        T = M - len(atoms)
        if T > 0:
            if tcount % 2 == 0 and catalog:
                ext = next_catalog(T)
            elif i in assign:
                ext = list(assign[i][:T])
            else:
                ext = rand_tail(T)
            tcount += 1
            atoms = atoms + ext
        final.append((ii, atoms[:M]))

    out = []
    for ii, atoms in final[:n]:
        out.append({'init': inits[ii], 'ops': [[nm, params[nm][idx]] for nm, idx in atoms]})
    return out
```
