# 召喚報告：plan_deck

- AI 來源：信箱模式（題目寫到 bathin/，由外部 AI 回答）
- 嘗試次數：1
- 結果：通過

## 契約規則

- R1 回傳 14 條字串，每條剛好 12 個字元
- R2 只能用 alphabet 裡的字元
- R3 走過的（狀態、事件）組合，不能比同一個 seed 的隨機題單少

## 每次嘗試

### 第 1 次：通過
- 全部通過

## 邊界漏洞報告

工匠一路上踩到的反例。這些是這個問題最容易出錯的地方：

- 沒有

## 不用 AI 的精煉器

- 大小 4660 → 4654，採用
- 重審：通過；比賽題抓到 107/114（門檻 83），保留題抓到 59/60

## 精煉

- 大小 4654 → 4182，採用精煉版

## 最終程式碼

```python
"""巴欽第 1 代（整理版，行為不變）。

流程：
  1. 第 0 代題單：從隨機題單出發，換掉一部分題目，讓題單走過更多（狀態、事件、下一狀態）。
  2. 照真正的 observe 模擬「某一個轉移寫錯、跑到別的狀態」的錯誤版本，
     以「題單抓得到的錯誤版本數」當主要目標。
  3. 從三個起點（第 0 代題單、隨機題單、貪婪組出的題單）各自做換格改良，
     挑抓錯最多、且走過組合數不少於隨機題單（R3）的那份。
隨機題單用與 random.Random(seed).choices 完全相同的梅森旋轉自己實作，不需引入 random。
"""
from collections import Counter
from itertools import product

WIDTH = 12   # 每條題目的步數
SLOTS = 14   # 一份題單的題目數
MASK32 = 0xFFFFFFFF
FAR = 1000000


# ---------------------------------------------------------------------------
# 與 random.Random(seed) 相同的梅森旋轉（只做 choices 用得到的部分）
# ---------------------------------------------------------------------------

def twister(seed):
    n = abs(int(seed))
    key = []
    while n:
        key.append(n & MASK32)
        n >>= 32
    if not key:
        key = [0]
    mt = [0] * 624
    mt[0] = 19650218
    for i in range(1, 624):
        prev = mt[i - 1]
        mt[i] = (1812433253 * (prev ^ (prev >> 30)) + i) & MASK32
    i, j = 1, 0
    for _ in range(max(624, len(key))):
        prev = mt[i - 1]
        mt[i] = ((mt[i] ^ ((prev ^ (prev >> 30)) * 1664525)) + key[j] + j) & MASK32
        i += 1
        j += 1
        if i >= 624:
            mt[0] = mt[623]
            i = 1
        if j >= len(key):
            j = 0
    for _ in range(623):
        prev = mt[i - 1]
        mt[i] = ((mt[i] ^ ((prev ^ (prev >> 30)) * 1566083941)) - i) & MASK32
        i += 1
        if i >= 624:
            mt[0] = mt[623]
            i = 1
    mt[0] = 0x80000000
    return {"mt": mt, "pos": 624}


def next32(gen):
    mt = gen["mt"]
    if gen["pos"] >= 624:
        for kk in range(624):
            y = (mt[kk] & 0x80000000) | (mt[(kk + 1) % 624] & 0x7FFFFFFF)
            v = mt[(kk + 397) % 624] ^ (y >> 1)
            if y & 1:
                v ^= 0x9908B0DF
            mt[kk] = v
        gen["pos"] = 0
    y = mt[gen["pos"]]
    gen["pos"] += 1
    y ^= y >> 11
    y ^= (y << 7) & 0x9D2C5680
    y ^= (y << 15) & 0xEFC60000
    y ^= y >> 18
    return y & MASK32


def uniform(gen):
    a = next32(gen) >> 5
    b = next32(gen) >> 6
    return (a * 67108864.0 + b) * (1.1102230246251565e-16)


def choices(gen, population, k):
    size = float(len(population))
    return [population[int(uniform(gen) * size)] for _ in range(k)]


def random_deck(alphabet, seed):
    """隨機題單：SLOTS 條，每條 WIDTH 步（與 random.Random(seed).choices 相同）。"""
    gen = twister(seed)
    return tuple("".join(choices(gen, alphabet, WIDTH)) for _ in range(SLOTS))


# ---------------------------------------------------------------------------
# 第 0 代：狀態當成看得見，只追求走過更多轉移
# ---------------------------------------------------------------------------

def gen0_edges(start, step, recipe):
    """走一遍題目，記下走過的（前狀態、事件、後狀態），'.' 不記。"""
    edges = set()
    state = start
    for event in recipe:
        before = state
        state = step(state, event)
        if event != ".":
            edges.add((before, event, state))
    return edges


def gen0_recipes(start, alphabet, step):
    """候選題目：走到每個狀態的最短路，後面接上所有三步的事件組合。"""
    alphabet = tuple(c for c in alphabet if c != ".")
    frontier = [(start, "")]
    seen = {start}
    pool = set()
    for state, prefix in frontier:
        for suffix in product(alphabet, repeat=3):
            pool.add((prefix + "".join(suffix)).ljust(WIDTH, "."))
        if len(prefix) == WIDTH - 3:
            continue
        for event in alphabet:
            nxt = step(state, event)
            if nxt not in seen:
                seen.add(nxt)
                frontier.append((nxt, prefix + event))
    return pool


def gen0_plan(start, alphabet, step, rand):
    """每一輪換掉一格題目，換成能多覆蓋最多新轉移的候選；最多換一半的格子。"""
    matrix = {r: gen0_edges(start, step, r)
              for r in sorted(gen0_recipes(start, alphabet, step) | set(rand))}
    current = list(rand)
    for _ in range(SLOTS // 2):
        counts = Counter(x for r in current for x in matrix[r])
        unique = [{x for x in matrix[r] if counts[x] == 1} for r in current]
        used = set(current)
        best, proposal = 0, None
        for cand, fs in matrix.items():
            if cand in used:
                continue
            gain = len(fs - counts.keys())
            for slot, losses in enumerate(unique):
                delta = gain - len(losses - fs)
                if delta > best:
                    best, proposal = delta, (slot, cand)
        if proposal is None:
            break
        current[proposal[0]] = proposal[1]
    return current


# ---------------------------------------------------------------------------
# 第 1 代：照真正的 observe 模擬錯誤轉移
# ---------------------------------------------------------------------------

def machine(task):
    """把狀態表轉成整數編號的轉移表。"""
    model = task["model"]
    edges = model["edges"]
    observe = model["observe"]
    events = list(dict.fromkeys(task["alphabet"]))

    def target(name, ch):
        return edges.get(name, {}).get(ch, name)

    names = []
    index = {}

    def add(name):
        if name not in index:
            index[name] = len(names)
            names.append(name)

    # 從起點開始編號；走不到但寫在 edges 裡的狀態，排在後面再繼續展開。
    add(model["start"])
    cursor = 0
    while True:
        while cursor < len(names):
            for ch in events:
                add(target(names[cursor], ch))
            cursor += 1
        for x in edges:
            add(x)
        if cursor == len(names):
            break

    trans = [[index[target(name, ch)] for ch in events] for name in names]
    looks = {}
    obs = [looks.setdefault(observe.get(name, ("?", name)), len(looks)) for name in names]
    dot = events.index(".") if "." in events else None
    moving = [e for e in range(len(events)) if e != dot]

    # 走到每個狀態的最短路（只用非 '.' 事件）。
    paths = [(0, ())]
    seen = {0}
    for state, prefix in paths:
        if len(prefix) >= WIDTH:
            continue
        for e in moving:
            nxt = trans[state][e]
            if nxt not in seen:
                seen.add(nxt)
                paths.append((nxt, prefix + (e,)))
    return {"events": events, "trans": trans, "obs": obs, "n": len(names), "k": len(events),
            "dot": dot, "moving": moving, "fill": moving if moving else [dot], "paths": paths}


def separation(mc):
    """兩個看起來一樣的狀態，最少要幾步才看得出不同（找不到就是 FAR）。"""
    n, k, trans, obs = mc["n"], mc["k"], mc["trans"], mc["obs"]
    table = [FAR] * (n * n)
    if n > 160:
        return table
    same = [(p, q) for p in range(n) for q in range(n) if p != q and obs[p] == obs[q]]
    for _ in range(WIDTH):
        changed = False
        for p, q in same:
            cell = p * n + q
            best = table[cell]
            for e in range(k):
                a, b = trans[p][e], trans[q][e]
                if obs[a] != obs[b]:
                    best = min(best, 1)
                elif a != b:
                    best = min(best, table[a * n + b] + 1)
            if best < table[cell]:
                table[cell] = best
                changed = True
        if not changed:
            break
    return table


def distinguish(mc, table, t, room):
    """從正確的下一個狀態 t 出發，挑一段尾巴，把看起來和 t 一樣的其他狀態盡量分開。"""
    n, trans, obs, moving = mc["n"], mc["trans"], mc["obs"], mc["moving"]
    group = [d for d in range(n) if d != t and obs[d] == obs[t]]
    out = []
    cur = t
    while group and len(out) < room and moving:
        best = None
        for e in moving:
            nt = trans[cur][e]
            split = lost = spread = 0
            keep = set()
            for d in group:
                nd = trans[d][e]
                if obs[nd] != obs[nt]:
                    split += 1
                elif nd == nt:
                    lost += 1
                else:
                    keep.add(nd)
                    spread += table[nt * n + nd]
            rank = (split, -lost, -spread)
            if best is None or rank > best[0]:
                best = (rank, e, keep)
        _, pick, rest = best
        out.append(pick)
        cur = trans[cur][pick]
        group = sorted(rest)
    return out, cur


def walk(mc, state, length, offset, pairs):
    """往前走 length 步，優先踩這條題目還沒踩過的（狀態、事件）。"""
    trans, fill = mc["trans"], mc["fill"]
    size = len(fill)
    pairs = set(pairs)
    out = []
    for step in range(length):
        pick = fill[(offset + step) % size]
        for r in range(size):
            e = fill[(offset + step + r) % size]
            if (state, e) not in pairs:
                pick = e
                break
        pairs.add((state, pick))
        out.append(pick)
        state = trans[state][pick]
    return out


def trail(mc, word):
    """從起點走 word，回傳踩過的（狀態、事件）與最後的狀態。"""
    trans = mc["trans"]
    state = 0
    pairs = set()
    for e in word:
        pairs.add((state, e))
        state = trans[state][e]
    return pairs, state


def candidate_pool(mc, seed, extra):
    pool = []
    seen = set()

    def push(word):
        word = tuple(word)
        if len(word) == WIDTH and word not in seen:
            seen.add(word)
            pool.append(word)

    for w in extra:
        push(w)
    limit = len(pool) + max(240, 120000 // mc["n"])
    table = separation(mc)
    trans = mc["trans"]
    heads = [(state, prefix) for state, prefix in mc["paths"] if len(prefix) < WIDTH]
    staged = []
    # 走到某狀態、踩一步，再接能分開相似狀態的尾巴。
    for state, prefix in heads:
        for e in range(mc["k"]):
            body = list(prefix) + [e]
            tail, cur = distinguish(mc, table, trans[state][e], WIDTH - len(body))
            body += tail
            pairs, _ = trail(mc, body)
            staged.append(body + walk(mc, cur, WIDTH - len(body), e + len(prefix), pairs))
    # 從起點直接走。
    for off in range(2 * len(mc["fill"])):
        staged.append(walk(mc, 0, WIDTH, off, ()))
    # 走到某狀態、踩一步非 '.' 事件，再隨意走完。
    for state, prefix in heads:
        for e in mc["moving"]:
            head = list(prefix) + [e]
            pairs, cur = trail(mc, head)
            staged.append(head + walk(mc, cur, WIDTH - len(head), e + 1 + len(prefix), pairs))
    # 隨機題目。
    gen = twister(seed * 2 + 1)
    for _ in range(40):
        staged.append(choices(gen, list(range(mc["k"])), WIDTH))
    for _ in range(40):
        staged.append(choices(gen, mc["fill"], WIDTH))
    for w in staged:
        if len(pool) >= limit:
            break
        push(w)
    return pool


def analyse(mc, word):
    """回傳：抓到的錯誤版本（非 '.' 事件）、抓到的錯誤版本（'.' 事件）、走過的（狀態、事件）。

    錯誤版本 = 把某一個（狀態 s、事件 e）的下一個狀態改成另一個狀態 t。
    """
    trans, obs, n, k, dot = mc["trans"], mc["obs"], mc["n"], mc["k"], mc["dot"]
    size = len(word)
    qs = [0]
    for e in word:
        qs.append(trans[qs[-1]][e])
    oq = [obs[q] for q in qs]
    last = {qs[p] * k + e: p for p, e in enumerate(word)}
    main, idle, pairs = set(), set(), set()
    for i, e in enumerate(word):
        s = qs[i]
        key = s * k + e
        if key in pairs:
            continue
        pairs.add(key)
        lastp = last[key]
        bucket = idle if e == dot else main
        for t in range(n):
            if t == qs[i + 1]:
                continue
            # 錯誤版本在第 i 步跑到 t，之後一路比對看到的樣子。
            m = t
            for j in range(i + 1, size + 1):
                if obs[m] != oq[j]:
                    bucket.add(key * n + t)
                    break
                if j == size or (m == qs[j] and lastp < j):
                    break
                m = t if m == s and word[j] == e else trans[m][word[j]]
    return frozenset(main), frozenset(idle), frozenset(pairs)


def score(info, deck):
    return tuple(len(set().union(*(info[w][r] for w in deck))) for r in range(3))


def polish(deck, info, pool, need):
    """換格改良：每輪換掉一格，換成讓（抓錯數、'.' 抓錯數、走過組合數）增加最多的候選。"""
    current = list(deck)
    for _ in range(SLOTS * 3):
        counts = [Counter(), Counter(), Counter()]
        for w in current:
            for r in range(3):
                counts[r].update(info[w][r])
        covered = [set(c) for c in counts]
        uniques = [[{x for x in info[w][r] if counts[r][x] == 1} for r in range(3)] for w in current]
        have_pairs = len(covered[2])
        best = (0, 0, 0)
        proposal = None
        used = set(current)
        for cand in pool:
            if cand in used:
                continue
            parts = info[cand]
            g0 = len(parts[0] - covered[0])
            if g0 < best[0]:
                continue
            g1 = len(parts[1] - covered[1])
            g2 = len(parts[2] - covered[2])
            for slot, losses in enumerate(uniques):
                d0 = g0 - len(losses[0] - parts[0])
                if d0 < best[0]:
                    continue
                delta = (d0, g1 - len(losses[1] - parts[1]), g2 - len(losses[2] - parts[2]))
                if delta > best:
                    new_pairs = have_pairs + delta[2]
                    if new_pairs < need and new_pairs < have_pairs:
                        continue
                    best, proposal = delta, (slot, cand)
        if proposal is None:
            break
        current[proposal[0]] = proposal[1]
    return current


def build(info, pool, base):
    """貪婪組題單：每次加入多抓最多錯的候選，不夠的用隨機題單補滿。"""
    current = []
    covered = [set(), set(), set()]
    used = set()
    for _ in range(SLOTS):
        best = None
        pick = None
        for w in pool:
            if w in used:
                continue
            g = tuple(len(info[w][r] - covered[r]) for r in range(3))
            if best is None or g > best:
                best, pick = g, w
        if pick is None:
            break
        current.append(pick)
        used.add(pick)
        for r in range(3):
            covered[r] |= info[pick][r]
    return current + list(base[:SLOTS - len(current)])


def plan_deck(task, seed):
    mc = machine(task)
    events = mc["events"]
    code = {ch: i for i, ch in enumerate(events)}

    def encode(word):
        return tuple(code[ch] for ch in word)

    alphabet = task["alphabet"]
    model = task["model"]
    edges = model["edges"]
    rand = random_deck(alphabet, seed)
    base = [encode(w) for w in rand]
    old = [encode(w) for w in gen0_plan(model["start"], alphabet, lambda s, e: edges[s][e], rand)]
    pool = candidate_pool(mc, seed, base + old)
    info = {w: analyse(mc, w) for w in pool}
    need = len(set().union(*(info[w][2] for w in base)))
    options = [
        polish(old, info, pool, need),
        polish(base, info, pool, need),
        polish(build(info, pool, base), info, pool, need),
    ]
    best, pick = None, base
    for deck in options:
        sc = score(info, deck)
        if sc[2] >= need and (best is None or sc > best):
            best, pick = sc, deck
    return ["".join(events[e] for e in w) for w in pick]
```
