# 召喚報告：plan_deck

- AI 來源：信箱模式（題目寫到 rust_bathin2/，由外部 AI 回答）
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

## 精煉

- 大小 6161 → 5427詞，採用精煉版

## 最終程式碼

```rust
// 巴欽第 2 代（Rust）：搜尋題單；走到目標轉移後，接一段能區分正確與錯誤目標的字串（引導填充）。
use crate::Value;
use std::collections::BTreeMap;

const LEN: usize = 12;
const DECK: usize = 14;
const INF: usize = usize::MAX / 4;

fn mget<'a>(v: &'a Value, key: &str) -> Option<&'a Value> {
    match v {
        Value::Map(m) => m.iter().find(|(k, _)| k == key).map(|(_, x)| x),
        _ => None,
    }
}

fn vstr(v: &Value) -> String {
    match v {
        Value::Null => "None".into(),
        Value::Bool(b) => (if *b { "True" } else { "False" }).into(),
        Value::Int(i) => i.to_string(),
        Value::Float(f) => format!("{:?}", f),
        Value::Str(s) => s.clone(),
        Value::List(l) => format!("[{}]", l.iter().map(vstr).collect::<Vec<_>>().join(",")),
        Value::Map(m) => {
            let parts: Vec<String> = m.iter().map(|(k, x)| format!("{}:{}", k, vstr(x))).collect();
            format!("{{{}}}", parts.join(","))
        }
    }
}

// splitmix64：搜尋用的亂數
struct Rng(u64);

impl Rng {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    fn below(&mut self, n: usize) -> usize {
        if n <= 1 { 0 } else { (self.next() % n as u64) as usize }
    }
    fn pick(&mut self, v: &[usize]) -> usize {
        v[self.below(v.len())]
    }
}

// 模擬 Python 的 random.Random(seed)（MT19937），給 R3 安全檢查用
struct Mt {
    mt: [u32; 624],
    idx: usize,
}

impl Mt {
    fn new(seed: i64) -> Mt {
        let mut key: Vec<u32> = Vec::new();
        let mut x = seed.unsigned_abs();
        while x > 0 {
            key.push(x as u32);
            x >>= 32;
        }
        if key.is_empty() {
            key.push(0);
        }
        let mut mt = [0u32; 624];
        mt[0] = 19650218;
        for i in 1..624 {
            mt[i] = 1812433253u32.wrapping_mul(mt[i - 1] ^ (mt[i - 1] >> 30)).wrapping_add(i as u32);
        }
        let (mut i, mut j) = (1usize, 0usize);
        for _ in 0..624usize.max(key.len()) {
            let prev = mt[i - 1];
            mt[i] = (mt[i] ^ (prev ^ (prev >> 30)).wrapping_mul(1664525))
                .wrapping_add(key[j])
                .wrapping_add(j as u32);
            i += 1;
            j += 1;
            if i >= 624 {
                mt[0] = mt[623];
                i = 1;
            }
            if j >= key.len() {
                j = 0;
            }
        }
        for _ in 0..623 {
            let prev = mt[i - 1];
            mt[i] = (mt[i] ^ (prev ^ (prev >> 30)).wrapping_mul(1566083941)).wrapping_sub(i as u32);
            i += 1;
            if i >= 624 {
                mt[0] = mt[623];
                i = 1;
            }
        }
        mt[0] = 0x8000_0000;
        Mt { mt, idx: 624 }
    }

    fn gen(&mut self) -> u32 {
        if self.idx >= 624 {
            for i in 0..624 {
                let y = (self.mt[i] & 0x8000_0000) | (self.mt[(i + 1) % 624] & 0x7fff_ffff);
                self.mt[i] = self.mt[(i + 397) % 624] ^ (y >> 1) ^ ((y & 1) * 0x9908_b0df);
            }
            self.idx = 0;
        }
        let mut y = self.mt[self.idx];
        self.idx += 1;
        y ^= y >> 11;
        y ^= (y << 7) & 0x9d2c_5680;
        y ^= (y << 15) & 0xefc6_0000;
        y ^ (y >> 18)
    }

    fn below(&mut self, n: usize) -> usize {
        if n <= 1 {
            if n == 1 {
                self.gen();
            }
            return 0;
        }
        let k = (64 - (n as u64).leading_zeros()).min(32);
        loop {
            let r = (self.gen() >> (32 - k)) as usize;
            if r < n {
                return r;
            }
        }
    }
}

struct Model {
    n: usize,
    k: usize,
    start: usize,
    delta: Vec<usize>,
    obs: Vec<usize>,
    cls: Vec<usize>,
    dist: Vec<usize>,
    // dsep[a*n+b]：最短要走幾步，a 和 b 看起來才會不同（本來就不同為 0，等價為 INF）
    dsep: Vec<usize>,
}

impl Model {
    // 回傳 (alphabet 原字元, 去重後的事件, 模型)
    fn parse(task: &Value) -> (Vec<String>, Vec<String>, Model) {
        let mut alpha_raw: Vec<String> = match mget(task, "alphabet") {
            Some(Value::Str(s)) => s.chars().map(|c| c.to_string()).collect(),
            Some(Value::List(l)) => l.iter().map(vstr).collect(),
            _ => Vec::new(),
        };
        if alpha_raw.is_empty() {
            alpha_raw.push(".".to_string());
        }
        let mut events: Vec<String> = Vec::new();
        for a in &alpha_raw {
            if !events.contains(a) {
                events.push(a.clone());
            }
        }
        let k = events.len();

        let model = mget(task, "model");
        let field = |name: &str| -> &[(String, Value)] {
            match model.and_then(|m| mget(m, name)) {
                Some(Value::Map(e)) => e.as_slice(),
                _ => &[],
            }
        };
        let edges = field("edges");
        let observe = field("observe");
        let start_name = model.and_then(|m| mget(m, "start")).map(vstr).unwrap_or_default();

        // 狀態依第一次出現的順序編號
        let mut idx: BTreeMap<String, usize> = BTreeMap::new();
        let mut intern = |s: String| {
            let l = idx.len();
            *idx.entry(s).or_insert(l)
        };
        let start = intern(start_name);
        for (s, row) in edges {
            intern(s.clone());
            if let Value::Map(r) = row {
                for (_, t) in r {
                    intern(vstr(t));
                }
            }
        }
        for (s, _) in observe {
            intern(s.clone());
        }
        let n = idx.len();

        // 沒寫的轉移：原地不動
        let mut delta: Vec<usize> = (0..n * k).map(|p| p / k).collect();
        for (s, row) in edges {
            if let Value::Map(r) = row {
                for (ev, t) in r {
                    if let Some(e) = events.iter().position(|x| x == ev) {
                        delta[idx[s] * k + e] = idx[&vstr(t)];
                    }
                }
            }
        }

        let mut obs_str = vec![String::new(); n];
        for (s, v) in observe {
            obs_str[idx[s]] = vstr(v);
        }
        let mut oidx: BTreeMap<String, usize> = BTreeMap::new();
        let obs: Vec<usize> = obs_str
            .into_iter()
            .map(|s| {
                let l = oidx.len();
                *oidx.entry(s).or_insert(l)
            })
            .collect();

        // Moore 細分：狀態的等價類
        let mut cls = obs.clone();
        let mut cnt = oidx.len();
        loop {
            let mut sig: BTreeMap<Vec<usize>, usize> = BTreeMap::new();
            let nc: Vec<usize> = (0..n)
                .map(|s| {
                    let v: Vec<usize> =
                        std::iter::once(cls[s]).chain((0..k).map(|e| cls[delta[s * k + e]])).collect();
                    let l = sig.len();
                    *sig.entry(v).or_insert(l)
                })
                .collect();
            cls = nc;
            if sig.len() == cnt {
                break;
            }
            cnt = sig.len();
        }

        // 所有狀態對之間的最短距離（BFS）
        let mut dist = vec![INF; n * n];
        for a in 0..n {
            dist[a * n + a] = 0;
            let mut queue = vec![a];
            let mut h = 0;
            while h < queue.len() {
                let x = queue[h];
                h += 1;
                for e in 0..k {
                    let y = delta[x * k + e];
                    if dist[a * n + y] >= INF {
                        dist[a * n + y] = dist[a * n + x] + 1;
                        queue.push(y);
                    }
                }
            }
        }

        // 每對狀態的最短區分字串長度
        let mut dsep: Vec<usize> = (0..n * n).map(|i| if obs[i / n] != obs[i % n] { 0 } else { INF }).collect();
        let mut changed = true;
        while changed {
            changed = false;
            for a in 0..n {
                for b in 0..n {
                    let cur = dsep[a * n + b];
                    if cur == 0 {
                        continue;
                    }
                    let best = (0..k).map(|e| dsep[delta[a * k + e] * n + delta[b * k + e]] + 1).min().unwrap_or(INF);
                    if best < cur {
                        dsep[a * n + b] = best;
                        changed = true;
                    }
                }
            }
        }

        (alpha_raw, events, Model { n, k, start, delta, obs, cls, dist, dsep })
    }

    // kills：這條字串抓到的 (轉移, 錯誤目標) 編碼 p*n+tp；pairs：走過的不重複 (狀態, 事件)
    fn eval(&self, w: &[usize], kills: &mut Vec<usize>, pairs: &mut Vec<usize>) {
        kills.clear();
        pairs.clear();
        let (n, k) = (self.n, self.k);
        let mut q = vec![self.start; w.len() + 1];
        for i in 0..w.len() {
            q[i + 1] = self.delta[q[i] * k + w[i]];
        }
        for i in 0..w.len() {
            let p = q[i] * k + w[i];
            if pairs.contains(&p) {
                continue;
            }
            pairs.push(p);
            let t = q[i + 1];
            for tp in (0..n).filter(|&tp| self.cls[tp] != self.cls[t]) {
                // 錯誤版本：轉移 p 改走到 tp，之後照走
                let mut cur = tp;
                let mut killed = self.obs[cur] != self.obs[t];
                let mut j = i + 1;
                while !killed && j < w.len() {
                    let pp = cur * k + w[j];
                    cur = if pp == p { tp } else { self.delta[pp] };
                    killed = self.obs[cur] != self.obs[q[j + 1]];
                    j += 1;
                }
                if killed {
                    kills.push(p * n + tp);
                }
            }
        }
    }
}

// 每個走得到的轉移：還沒被抓到的錯誤目標；useful[p] 表示還沒走過或還有錯沒抓到
fn compute_useful(m: &Model, kc: &[u32], pc: &[u32]) -> (Vec<bool>, Vec<Vec<usize>>) {
    let mut useful = vec![false; m.n * m.k];
    let mut tails: Vec<Vec<usize>> = vec![Vec::new(); m.n * m.k];
    for s in (0..m.n).filter(|&s| m.dist[m.start * m.n + s] < INF) {
        for e in 0..m.k {
            let p = s * m.k + e;
            let t = m.delta[p];
            tails[p] = (0..m.n).filter(|&tp| m.cls[tp] != m.cls[t] && kc[p * m.n + tp] == 0).collect();
            useful[p] = pc[p] == 0 || !tails[p].is_empty();
        }
    }
    (useful, tails)
}

// 從 cur 走事件 e：記錄轉移、寫進字串，回傳下一個狀態
fn step(m: &Model, w: &mut Vec<usize>, used: &mut Vec<usize>, cur: usize, e: usize) -> usize {
    used.push(cur * m.k + e);
    w.push(e);
    m.delta[cur * m.k + e]
}

// 剛走完轉移（現在在 cur），接一段最短字串，把 cur 和某個還沒抓到的錯誤目標分開
fn append_tail(m: &Model, rng: &mut Rng, w: &mut Vec<usize>, used: &mut Vec<usize>, cur: usize, targets: &[usize]) -> usize {
    let (n, k) = (m.n, m.k);
    if w.len() >= LEN {
        return cur;
    }
    let rem = LEN - w.len();
    let mut bestd = INF;
    let mut cands = Vec::new();
    for &tp in targets {
        let d = m.dsep[cur * n + tp];
        if d == 0 || d > rem {
            continue;
        }
        if d < bestd {
            bestd = d;
            cands.clear();
        }
        if d == bestd {
            cands.push(tp);
        }
    }
    if cands.is_empty() {
        return cur;
    }
    let (mut a, mut b) = (cur, rng.pick(&cands));
    while m.obs[a] == m.obs[b] && w.len() < LEN {
        let d = m.dsep[a * n + b];
        let opts: Vec<usize> =
            (0..k).filter(|&e| m.dsep[m.delta[a * k + e] * n + m.delta[b * k + e]] + 1 == d).collect();
        if opts.is_empty() {
            break;
        }
        let e = rng.pick(&opts);
        b = m.delta[b * k + e];
        a = step(m, w, used, a, e);
    }
    a
}

// 把 w 補到 LEN：反覆挑一個有用的轉移，走最短路過去、走它，再視情況接區分字串
fn guided_fill(m: &Model, rng: &mut Rng, w: &mut Vec<usize>, useful: &[bool], tails: &[Vec<usize>]) {
    let (n, k) = (m.n, m.k);
    let mut cur = m.start;
    let mut used = Vec::new();
    for &e in w.iter() {
        used.push(cur * k + e);
        cur = m.delta[cur * k + e];
    }
    let use_tails = rng.below(3) != 0;
    while w.len() < LEN {
        let rem = LEN - w.len();
        let (mut all, mut near, mut bd) = (Vec::new(), Vec::new(), INF);
        for s in 0..n {
            let d = m.dist[cur * n + s];
            if d + 1 > rem {
                continue;
            }
            for p in s * k..(s + 1) * k {
                if !useful[p] || used.contains(&p) {
                    continue;
                }
                all.push(p);
                if d < bd {
                    bd = d;
                    near.clear();
                }
                if d == bd {
                    near.push(p);
                }
            }
        }
        if all.is_empty() {
            let e = rng.below(k);
            cur = step(m, w, &mut used, cur, e);
            continue;
        }
        let p = if rng.below(4) == 0 { rng.pick(&all) } else { rng.pick(&near) };
        let s = p / k;
        while cur != s {
            let d = m.dist[cur * n + s];
            let opts: Vec<usize> = (0..k).filter(|&e| m.dist[m.delta[cur * k + e] * n + s] + 1 == d).collect();
            if opts.is_empty() {
                break;
            }
            let e = rng.pick(&opts);
            cur = step(m, w, &mut used, cur, e);
        }
        if cur == s && w.len() < LEN {
            cur = step(m, w, &mut used, cur, p % k);
            if use_tails && rng.below(4) != 0 {
                cur = append_tail(m, rng, w, &mut used, cur, &tails[p]);
            }
        }
    }
    w.truncate(LEN);
}

fn random_word(k: usize, rng: &mut Rng) -> Vec<usize> {
    (0..LEN).map(|_| rng.below(k)).collect()
}

fn mutate(m: &Model, rng: &mut Rng, base: &[usize], useful: &[bool], tails: &[Vec<usize>]) -> Vec<usize> {
    let k = m.k;
    let mut w = base.to_vec();
    match rng.below(7) {
        c @ 0..=1 => {
            for _ in 0..=c {
                let i = rng.below(LEN);
                w[i] = rng.below(k);
            }
        }
        2 | 3 => {
            w.truncate(rng.below(LEN));
            guided_fill(m, rng, &mut w, useful, tails);
        }
        4 => {
            w.truncate(rng.below(LEN));
            while w.len() < LEN {
                w.push(rng.below(k));
            }
        }
        5 => {
            let i = rng.below(LEN);
            w.insert(i, rng.below(k));
            w.truncate(LEN);
        }
        _ => {
            w.remove(rng.below(LEN));
            w.push(rng.below(k));
        }
    }
    w
}

struct Search {
    kc: Vec<u32>, // 每個 (轉移, 錯誤目標) 被幾條字串抓到
    pc: Vec<u32>, // 每個轉移被幾條字串走過
    wk: i64,
    wp: i64,
    kbuf: Vec<usize>,
    pbuf: Vec<usize>,
}

impl Search {
    fn score(&mut self, m: &Model, w: &[usize]) -> i64 {
        m.eval(w, &mut self.kbuf, &mut self.pbuf);
        let nk = self.kbuf.iter().filter(|&&x| self.kc[x] == 0).count() as i64;
        let np = self.pbuf.iter().filter(|&&p| self.pc[p] == 0).count() as i64;
        nk * self.wk + np * self.wp
    }

    fn apply(&mut self, m: &Model, w: &[usize], add: bool) {
        m.eval(w, &mut self.kbuf, &mut self.pbuf);
        for &x in &self.kbuf {
            if add { self.kc[x] += 1 } else { self.kc[x] -= 1 }
        }
        for &p in &self.pbuf {
            if add { self.pc[p] += 1 } else { self.pc[p] -= 1 }
        }
    }

    fn slot(&mut self, m: &Model, rng: &mut Rng, init: Option<&[usize]>, n_init: usize, n_iter: usize) -> Vec<usize> {
        let (useful, tails) = compute_useful(m, &self.kc, &self.pc);
        let mut best = match init {
            Some(w) => w.to_vec(),
            None => random_word(m.k, rng),
        };
        let mut bs = self.score(m, &best);
        for c in 0..n_init {
            let w = if c % 5 == 4 {
                random_word(m.k, rng)
            } else {
                let mut w = Vec::new();
                guided_fill(m, rng, &mut w, &useful, &tails);
                w
            };
            let s = self.score(m, &w);
            if s > bs {
                bs = s;
                best = w;
            }
        }
        for _ in 0..n_iter {
            let cand = mutate(m, rng, &best, &useful, &tails);
            let s = self.score(m, &cand);
            if s >= bs {
                bs = s;
                best = cand;
            }
        }
        best
    }
}

fn build_deck(m: &Model, rng: &mut Rng, wk: i64, wp: i64, n_init: usize, n_iter: usize) -> Vec<Vec<usize>> {
    let mut se = Search {
        kc: vec![0; m.n * m.k * m.n],
        pc: vec![0; m.n * m.k],
        wk,
        wp,
        kbuf: Vec::new(),
        pbuf: Vec::new(),
    };
    let mut deck: Vec<Vec<usize>> = Vec::new();
    for _ in 0..DECK {
        let w = se.slot(m, rng, None, n_init, n_iter);
        se.apply(m, &w, true);
        deck.push(w);
    }
    // 再掃兩輪：每條拿掉後重新搜尋
    for _ in 0..2 {
        for j in 0..DECK {
            let old = std::mem::take(&mut deck[j]);
            se.apply(m, &old, false);
            deck[j] = se.slot(m, rng, Some(&old[..]), n_init, n_iter);
            se.apply(m, &deck[j], true);
        }
    }
    deck
}

fn coverage(m: &Model, deck: &[Vec<usize>]) -> usize {
    let mut seen = vec![false; m.n * m.k];
    for w in deck {
        let mut cur = m.start;
        for &e in w {
            let p = cur * m.k + e;
            seen[p] = true;
            cur = m.delta[p];
        }
    }
    seen.iter().filter(|&&x| x).count()
}

pub fn solve(input: &Value) -> Value {
    let task = mget(input, "task").unwrap_or(&Value::Null);
    let seed: i64 = match mget(input, "seed") {
        Some(Value::Int(i)) => *i,
        Some(Value::Float(f)) => *f as i64,
        _ => 0,
    };
    let (alpha_raw, events, m) = Model::parse(task);

    let cost = LEN * m.n * 6 + 60;
    let total = (15_000_000 / cost).clamp(1200, 12000);
    let per_slot = total / (DECK * 3);
    let n_init = (per_slot / 5).max(8);
    let n_iter = per_slot.saturating_sub(n_init).max(20);

    let mut rng = Rng(seed as u64 ^ 0x5DEE_CE66_D1B4_F00D);
    let mut deck = build_deck(&m, &mut rng, 4, 1, n_init, n_iter);

    // R3 安全檢查：和同 seed 的 Python 隨機題單比覆蓋
    let mut mt = Mt::new(seed);
    let pydeck: Vec<Vec<usize>> = (0..DECK)
        .map(|_| {
            (0..LEN)
                .map(|_| {
                    let a = &alpha_raw[mt.below(alpha_raw.len())];
                    events.iter().position(|x| x == a).unwrap_or(0)
                })
                .collect()
        })
        .collect();
    let pycov = coverage(&m, &pydeck);
    if coverage(&m, &deck) < pycov {
        let deck2 = build_deck(&m, &mut rng, 1, 50, n_init, n_iter);
        deck = if coverage(&m, &deck2) >= pycov { deck2 } else { pydeck };
    }

    Value::List(
        deck.iter()
            .map(|w| Value::Str(w.iter().map(|&e| events[e].as_str()).collect()))
            .collect(),
    )
}
```
