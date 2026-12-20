# 召喚報告：plan_sequences

- AI 來源：信箱模式（題目寫到 vassago_machine4/，由外部 AI 回答）
- 嘗試次數：3
- 結果：通過

## 契約規則

- R1 剛好回傳 n 串操作
- R2 每串都是 {'init', 'ops'}：init 是 pool 裡的某個起始設定，ops 是 [指令名, 參數] 的 list，指令名和參數都原封不動取自 pool，長度不超過 max_steps

## 底稿（改良模式）

- goetia/hunters/vassago_machine_v1.py：不通過；虔誠度舊題庫 20/20，第一份公開難題 9/10，HBase 快取公開題 8/9，Kafka 索引快取公開題 8/9，上一圈新錯 0/6，正確版本誤判 0/9，保留題 17/24

## 每次嘗試

### 第 1 次：不通過
- 題庫：虔誠度舊題庫 20/20，第一份公開難題 9/10，HBase 快取公開題 7/9，Kafka 索引快取公開題 8/9，上一圈新錯 0/6，正確版本誤判 0/9，保留題 17/24
- 題庫：HBase 快取公開錯誤版本只揭穿 7 個，門檻是 8 個
- 題庫：Kafka 索引快取公開錯誤版本只揭穿 8 個，門檻是 9 個

### 第 2 次：不通過
- 題庫：虔誠度舊題庫 20/20，第一份公開難題 9/10，HBase 快取公開題 9/9，Kafka 索引快取公開題 8/9，上一圈新錯 0/6，正確版本誤判 0/9，保留題 18/24
- 題庫：Kafka 索引快取公開錯誤版本只揭穿 8 個，門檻是 9 個

### 第 3 次：通過
- 題庫：虔誠度舊題庫 20/20，第一份公開難題 9/10，HBase 快取公開題 8/9，Kafka 索引快取公開題 9/9，上一圈新錯 0/6，正確版本誤判 0/9，保留題 18/24
- 全部通過

## 邊界漏洞報告

工匠一路上踩到的反例。這些是這個問題最容易出錯的地方：

- 沒有

## 精煉

- 大小 4037 → 3000，保留原版

## 最終程式碼

```python
# 瓦沙克有狀態出題器第 2 代：第 1 代的系統題與隨機題原樣照排（同一個亂數流、同樣的順序），每一串第 1 代的操作都還在，
# 而且都是最後某一串的開頭（每步都檢查，所以第 1 代抓得到的這一代都抓得到）。補強只用多出來的空間：
# (1) 第 1 代短於 max_steps 的隨機串，尾巴接上補強操作；(2) 完全是別串開頭的重複串，換成整串新結構題。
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
