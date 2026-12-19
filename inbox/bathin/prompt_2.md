你是扎岡。下面這段實作已經通過所有檢查。請在不改變行為的前提下，把它改得更短、更好讀。

函式簽名：def plan_deck(task: dict, seed: int) -> list[str]
用途：巴欽的出題器。task 是一張狀態表：task['alphabet'] 是事件字元（一定含有 '.'，'.' 代表什麼都不做，原地不動），task['model'] 有 'start'（起始狀態名）、'edges'（edges[狀態][事件] = 下一個狀態）、'observe'（observe[狀態] = 這個狀態看起來的樣子，字串）。seed 是整數。要回傳一份題單：14 條字串，每條剛好 12 個字元，只能用 alphabet 裡的字元。之後會有人照這張狀態表另外寫程式，可能寫錯幾個轉移；題單的用途是：照每條字串一步一步走，記下每一步看到的樣子，只要某條字串在正確版和錯誤版看到的樣子不一樣，就算抓到那個錯。目標是同一份題單能抓到越多種錯越好。同樣的 task 和 seed 要回傳同樣的題單。
必須遵守的規則：
  R1. 回傳 14 條字串，每條剛好 12 個字元
  R2. 只能用 alphabet 裡的字元
  R3. 走過的（狀態、事件）組合，不能比同一個 seed 的隨機題單少
範例（輸入 → 正確輸出）：
另外還有一個固定題庫評分（你看不到題目）：
  固定題庫：兩場出題器比賽的八題（每題三個種子，共 114 個錯要抓，公開），要抓到至少 83 個（現行巴欽抓到 82 個，隨機題單 69 個），不能把改名的正確版本當成錯，同樣輸入兩次要排出同樣的題單。另外四題保留題只記分。

目前的實作：
```python
"""巴欽第 1 代：在第 0 代的換格改良上加強。

第 0 代把每個狀態當成看得見（observe 用恆等），只追求走過更多轉移。
第 1 代保留第 0 代整套流程（它的題單仍是候選起點之一），再加上：
  * 照真正的 observe 模擬「某一個轉移寫錯、跑到別的狀態」的錯誤版本，
    以「題單抓得到的錯誤版本數」當主要目標；
  * 針對每個（狀態、事件）產生「走到那裡、踩那一步、再接一段能把看起來一樣的狀態分開的尾巴」的候選題；
  * 從三個起點（第 0 代題單、隨機題單、貪婪組出的題單）各自做換格改良，挑抓錯最多、且 R3 成立的那份。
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


# ---------------------------------------------------------------------------
# 第 0 代（原樣保留，只把 random 換成上面的梅森旋轉）
# ---------------------------------------------------------------------------

def trace_features(start, step, observe, recipe):
    """走一遍題目，記下看得到的轉移（前、事件、後），以及連續兩步、三步的組合。"""
    features = (set(), set(), set())
    state = start
    history = []
    for event in recipe:
        before = observe(state)
        state = step(state, event)
        after = observe(state)
        if event == ".":
            continue
        edge = (before, event, after)
        features[0].add(edge)
        history.append(edge)
        if len(history) >= 2:
            features[1].add(tuple(history[-2:]))
        if len(history) >= 3:
            features[2].add(tuple(history[-3:]))
    return features


def recipes(start, alphabet, step):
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
    return sorted(pool)


def feature_matrix(start, alphabet, step, observe, incumbent):
    return {r: trace_features(start, step, observe, r)
            for r in sorted(set(recipes(start, alphabet, step)) | set(incumbent))}


def improve(matrix, incumbent, profile=(1, 0)):
    """每一輪換掉一格題目，換成能多覆蓋最多新轉移的候選；最多換一半的格子。"""
    depth, preserve = profile
    current = list(incumbent)
    rounds = []
    for _ in range(SLOTS // 2):
        counts = [Counter(x for r in current for x in matrix[r][k]) for k in range(depth)]
        unique = [(slot, [set(x for x in matrix[old][k] if counts[k][x] == 1) for k in range(depth)])
                  for slot, old in enumerate(current)]
        proposal = None
        best = (0,) * depth
        used = set(current)
        for candidate, fs in matrix.items():
            if candidate in used:
                continue
            gains = [len(fs[k] - counts[k].keys()) for k in range(depth)]
            for slot, losses in unique:
                if preserve and losses[0] - fs[0]:
                    continue
                delta = tuple(gains[k] - len(losses[k] - fs[k]) for k in reversed(range(depth)))
                if delta > best:
                    best, proposal = delta, (slot, candidate)
        if proposal is None:
            break
        slot, recipe = proposal
        current[slot] = recipe
        rounds.append({"slot": slot, "recipe": recipe, "net_added": best})
    return tuple(current), rounds


def random_deck(alphabet, seed):
    """起手的隨機題單：SLOTS 條，每條 WIDTH 步（與 random.Random(seed).choices 相同）。"""
    gen = twister(seed)
    return tuple("".join(choices(gen, alphabet, WIDTH)) for _ in range(SLOTS))


def plan(start, alphabet, step, seed):
    """第 0 代的題單：從隨機題單出發，照狀態表換掉一部分，讓題單走過更多轉移。"""
    deck, _ = improve(feature_matrix(start, alphabet, step, lambda s: s, random_deck(alphabet, seed)),
                      random_deck(alphabet, seed))
    return list(deck)


# ---------------------------------------------------------------------------
# 第 1 代：照真正的 observe 模擬錯誤轉移
# ---------------------------------------------------------------------------

def machine(task):
    """把狀態表轉成整數編號的轉移表。"""
    model = task["model"]
    edges = model["edges"]
    observe = model["observe"]
    events = []
    for ch in task["alphabet"]:
        if ch not in events:
            events.append(ch)
    names = []
    index = {}

    def add(name):
        if name not in index:
            index[name] = len(names)
            names.append(name)

    add(model["start"])
    cursor = 0
    pending = list(edges)
    while True:
        while cursor < len(names):
            name = names[cursor]
            row = edges.get(name, {})
            for ch in events:
                add(row.get(ch, name))
            cursor += 1
        extra = [x for x in pending if x not in index]
        if not extra:
            break
        for x in extra:
            add(x)
    trans = [[index[edges.get(name, {}).get(ch, name)] for ch in events] for name in names]
    looks = {}
    obs = []
    for name in names:
        look = observe.get(name, ("?", name))
        if look not in looks:
            looks[look] = len(looks)
        obs.append(looks[look])
    dot = events.index(".") if "." in events else None
    moving = [e for e in range(len(events)) if e != dot]
    fill = moving if moving else [dot]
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
            "dot": dot, "moving": moving, "fill": fill, "paths": paths}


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
                a = trans[p][e]
                b = trans[q][e]
                if obs[a] != obs[b]:
                    v = 1
                elif a == b:
                    continue
                else:
                    v = table[a * n + b] + 1
                if v < best:
                    best = v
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
        pick = None
        rest = None
        for e in moving:
            nt = trans[cur][e]
            on = obs[nt]
            split = 0
            lost = 0
            spread = 0
            keep = set()
            for d in group:
                nd = trans[d][e]
                if obs[nd] != on:
                    split += 1
                elif nd == nt:
                    lost += 1
                else:
                    keep.add(nd)
                    spread += min(table[nt * n + nd], FAR)
            score = (split, -lost, -spread)
            if best is None or score > best:
                best, pick, rest = score, e, keep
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
    limit = len(pool) + max(240, 120000 // max(1, mc["n"]))
    table = separation(mc)
    trans = mc["trans"]
    staged = []
    for state, prefix in mc["paths"]:
        room = WIDTH - len(prefix) - 1
        if room < 0:
            continue
        for e in range(mc["k"]):
            head = list(prefix) + [e]
            tail, cur = distinguish(mc, table, trans[state][e], room)
            body = head + tail
            pairs, _ = trail(mc, body)
            body = body + walk(mc, cur, WIDTH - len(body), e + len(prefix), pairs)
            staged.append(body)
    for off in range(2 * len(mc["fill"])):
        staged.append(walk(mc, 0, WIDTH, off, ()))
    for state, prefix in mc["paths"]:
        room = WIDTH - len(prefix) - 1
        if room < 0:
            continue
        for e in mc["moving"]:
            head = list(prefix) + [e]
            pairs, cur = trail(mc, head)
            staged.append(head + walk(mc, cur, room, e + 1 + len(prefix), pairs))
    gen = twister(seed * 2 + 1)
    every = list(range(mc["k"]))
    for _ in range(40):
        staged.append(choices(gen, every, WIDTH))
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
    last = {}
    for p, e in enumerate(word):
        last[qs[p] * k + e] = p
    main = set()
    idle = set()
    pairs = set()
    for i, e in enumerate(word):
        s = qs[i]
        key = s * k + e
        if key in pairs:
            continue
        pairs.add(key)
        right = qs[i + 1]
        lastp = last[key]
        bucket = idle if e == dot else main
        base = key * n
        for t in range(n):
            if t == right:
                continue
            m = t
            j = i + 1
            while True:
                if obs[m] != oq[j]:
                    bucket.add(base + t)
                    break
                if j >= size:
                    break
                if m == qs[j] and lastp < j:
                    break
                ej = word[j]
                if m == s and ej == e:
                    m = t
                else:
                    m = trans[m][ej]
                j += 1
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
    """貪婪組題單：每次加入多抓最多錯的候選。"""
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
    for w in base:
        if len(current) >= SLOTS:
            break
        current.append(w)
    while len(current) < SLOTS:
        current.append(base[len(current) % len(base)])
    return current


def plan_deck(task, seed):
    mc = machine(task)
    events = mc["events"]
    code = {ch: i for i, ch in enumerate(events)}
    alphabet = task["alphabet"]
    model = task["model"]
    edges = model["edges"]
    base = [tuple(code[ch] for ch in w) for w in random_deck(alphabet, seed)]
    old = [tuple(code[ch] for ch in w)
           for w in plan(model["start"], alphabet, lambda s, e: edges[s][e], seed)]
    pool = candidate_pool(mc, seed, base + old)
    info = {w: analyse(mc, w) for w in pool}
    need = len(set().union(*(info[w][2] for w in base)))
    options = [
        polish(old, info, pool, need),
        polish(base, info, pool, need),
        polish(build(info, pool, base), info, pool, need),
    ]
    best = None
    pick = None
    for deck in options:
        sc = score(info, deck)
        if sc[2] < need:
            continue
        if best is None or sc > best:
            best, pick = sc, deck
    if pick is None:
        pick = base
    return ["".join(events[e] for e in w) for w in pick]
```

只回傳一個 ```python 程式碼區塊。