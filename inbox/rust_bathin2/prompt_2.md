你是扎岡。下面這段 Rust 實作已經通過所有檢查。請在不改變行為的前提下，把它改得更短、更好讀。

函式簽名：def plan_deck(task: dict, seed: int) -> list[str]
用途：巴欽的出題器。task 是一張狀態表：task['alphabet'] 是事件字元（一定含有 '.'，'.' 代表什麼都不做，原地不動），task['model'] 有 'start'（起始狀態名）、'edges'（edges[狀態][事件] = 下一個狀態）、'observe'（observe[狀態] = 這個狀態看起來的樣子，字串）。seed 是整數。要回傳一份題單：14 條字串，每條剛好 12 個字元，只能用 alphabet 裡的字元。之後會有人照這張狀態表另外寫程式，可能寫錯幾個轉移；題單的用途是：照每條字串一步一步走，記下每一步看到的樣子，只要某條字串在正確版和錯誤版看到的樣子不一樣，就算抓到那個錯。目標是同一份題單能抓到越多種錯越好。同樣的 task 和 seed 要回傳同樣的題單。
必須遵守的規則：
  R1. 回傳 14 條字串，每條剛好 12 個字元
  R2. 只能用 alphabet 裡的字元
  R3. 走過的（狀態、事件）組合，不能比同一個 seed 的隨機題單少
範例（輸入 → 正確輸出）：
另外還有一個固定題庫評分（你看不到題目）：
  固定題庫：兩場出題器比賽的八題（每題三個種子，共 114 個錯要抓，公開），要抓到至少 83 個（現行巴欽抓到 82 個，隨機題單 69 個），不能把改名的正確版本當成錯，同樣輸入兩次要排出同樣的題單。另外四題保留題只記分。

你寫的是 solution.rs，會和工具的外殼一起編成 WebAssembly，在沒有檔案、網路、時鐘、亂數的環境裡跑。
檔案開頭寫 `use crate::Value;`，然後定義：

    pub fn solve(input: &Value) -> Value

input 是一個物件，欄位名稱就是上面函式簽名裡的參數名稱。Value 是外殼定義好的 JSON 值：

    pub enum Value { Null, Bool(bool), Int(i64), Float(f64), Str(String), List(Vec<Value>), Map(Vec<(String, Value)>) }

可以用的方法：input.get("名稱") 取欄位（沒有就回傳 Null）、.as_i64()、.as_f64()、.as_bool()、.as_str()、
.as_list()（回傳 &[Value]）、.as_map()（回傳 &[(String, Value)]）、.is_null()。型別不對時這些方法會 panic。
回傳時可以用 Value::from(...)：支援 i64、i32、usize、f64、bool、String、&str、Vec<T>、Option<T>（None 變 Null），也可以直接組 Value::List / Value::Map。

型別對照（簽名是 Python 寫的）：int → Int；float → Float（整數值也要用 Float，例如 3.0）；str → Str；bool → Bool；
None → Null；list 和 tuple → List；dict → Map（鍵是字串）。整數只到 64 位元。

只能用 Rust 標準函式庫（std、core、alloc）。不准用 unsafe、extern、include!、include_str!、include_bytes!、env!、option_env!、
asm!，不准用 #[path]、#[no_mangle]、#[link] 之類的屬性，不准用 #![...]，不准用 `mod 名稱;` 載入別的檔案（寫在同一個檔裡的 mod {...} 可以）。
每次呼叫都是全新的模組，上一次呼叫留下的東西不會帶到下一次。每次呼叫有運算量和 256 MB 記憶體的上限。

目前的實作：
```rust
// 巴欽第 2 代（Rust）改良：在原本的搜尋上，加入「走到目標轉移後接一段區分字串」的引導填充。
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
        Value::Null => "None".to_string(),
        Value::Bool(b) => {
            if *b {
                "True".to_string()
            } else {
                "False".to_string()
            }
        }
        Value::Int(i) => i.to_string(),
        Value::Float(f) => format!("{:?}", f),
        Value::Str(s) => s.clone(),
        Value::List(l) => {
            let parts: Vec<String> = l.iter().map(vstr).collect();
            format!("[{}]", parts.join(","))
        }
        Value::Map(m) => {
            let parts: Vec<String> = m.iter().map(|(k, x)| format!("{}:{}", k, vstr(x))).collect();
            format!("{{{}}}", parts.join(","))
        }
    }
}

struct Rng {
    s: u64,
}

impl Rng {
    fn new(seed: u64) -> Rng {
        Rng { s: seed ^ 0x5DEE_CE66_D1B4_F00D }
    }
    fn next(&mut self) -> u64 {
        self.s = self.s.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.s;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    fn below(&mut self, n: usize) -> usize {
        if n <= 1 {
            0
        } else {
            (self.next() % (n as u64)) as usize
        }
    }
}

// Emulation of Python's random.Random(seed) (MT19937) for the R3 safety check.
struct Mt {
    mt: Vec<u32>,
    idx: usize,
}

impl Mt {
    fn init_genrand(&mut self, s: u32) {
        self.mt[0] = s;
        for i in 1..624 {
            let prev = self.mt[i - 1];
            self.mt[i] = 1812433253u32
                .wrapping_mul(prev ^ (prev >> 30))
                .wrapping_add(i as u32);
        }
        self.idx = 624;
    }

    fn new(seed: i64) -> Mt {
        let mut n: u64 = seed.unsigned_abs();
        let mut key: Vec<u32> = Vec::new();
        if n == 0 {
            key.push(0);
        }
        while n > 0 {
            key.push((n & 0xffff_ffff) as u32);
            n >>= 32;
        }
        let mut m = Mt { mt: vec![0u32; 624], idx: 624 };
        m.init_genrand(19650218);
        let nn = 624usize;
        let klen = key.len();
        let mut i = 1usize;
        let mut j = 0usize;
        let mut kk = if nn > klen { nn } else { klen };
        while kk > 0 {
            let prev = m.mt[i - 1];
            m.mt[i] = (m.mt[i] ^ (prev ^ (prev >> 30)).wrapping_mul(1664525))
                .wrapping_add(key[j])
                .wrapping_add(j as u32);
            i += 1;
            j += 1;
            if i >= nn {
                m.mt[0] = m.mt[nn - 1];
                i = 1;
            }
            if j >= klen {
                j = 0;
            }
            kk -= 1;
        }
        kk = nn - 1;
        while kk > 0 {
            let prev = m.mt[i - 1];
            m.mt[i] = (m.mt[i] ^ (prev ^ (prev >> 30)).wrapping_mul(1566083941))
                .wrapping_sub(i as u32);
            i += 1;
            if i >= nn {
                m.mt[0] = m.mt[nn - 1];
                i = 1;
            }
            kk -= 1;
        }
        m.mt[0] = 0x8000_0000;
        m.idx = 624;
        m
    }

    fn gen(&mut self) -> u32 {
        const N: usize = 624;
        const M: usize = 397;
        const UPPER: u32 = 0x8000_0000;
        const LOWER: u32 = 0x7fff_ffff;
        let mag = |y: u32| -> u32 {
            if y & 1 == 1 {
                0x9908_b0df
            } else {
                0
            }
        };
        if self.idx >= N {
            for kk in 0..(N - M) {
                let y = (self.mt[kk] & UPPER) | (self.mt[kk + 1] & LOWER);
                self.mt[kk] = self.mt[kk + M] ^ (y >> 1) ^ mag(y);
            }
            for kk in (N - M)..(N - 1) {
                let y = (self.mt[kk] & UPPER) | (self.mt[kk + 1] & LOWER);
                self.mt[kk] = self.mt[kk + M - N] ^ (y >> 1) ^ mag(y);
            }
            let y = (self.mt[N - 1] & UPPER) | (self.mt[0] & LOWER);
            self.mt[N - 1] = self.mt[M - 1] ^ (y >> 1) ^ mag(y);
            self.idx = 0;
        }
        let mut y = self.mt[self.idx];
        self.idx += 1;
        y ^= y >> 11;
        y ^= (y << 7) & 0x9d2c_5680;
        y ^= (y << 15) & 0xefc6_0000;
        y ^= y >> 18;
        y
    }

    fn below(&mut self, n: usize) -> usize {
        if n <= 1 {
            if n == 1 {
                let _ = self.gen();
            }
            return 0;
        }
        let k = 64 - (n as u64).leading_zeros();
        let k = if k > 32 { 32 } else { k };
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
    // dsep[a*n+b]: length of the shortest word after which a and b show different
    // observations (0 if they already differ, INF if equivalent).
    dsep: Vec<usize>,
}

impl Model {
    fn eval(&self, w: &[usize], kills: &mut Vec<usize>, pairs: &mut Vec<usize>) {
        kills.clear();
        pairs.clear();
        let n = self.n;
        let k = self.k;
        let len = w.len();
        let mut q = vec![0usize; len + 1];
        q[0] = self.start;
        for i in 0..len {
            q[i + 1] = self.delta[q[i] * k + w[i]];
        }
        for i in 0..len {
            let p = q[i] * k + w[i];
            if pairs.contains(&p) {
                continue;
            }
            pairs.push(p);
            let t = q[i + 1];
            for tp in 0..n {
                if tp == t || self.cls[tp] == self.cls[t] {
                    continue;
                }
                let mut cur = tp;
                let mut killed = self.obs[cur] != self.obs[t];
                let mut j = i + 1;
                while !killed && j < len {
                    let pp = cur * k + w[j];
                    cur = if pp == p { tp } else { self.delta[pp] };
                    if self.obs[cur] != self.obs[q[j + 1]] {
                        killed = true;
                    }
                    j += 1;
                }
                if killed {
                    kills.push(p * n + tp);
                }
            }
        }
    }
}

// For each reachable (state, event) pair: the wrong targets not yet caught by the deck.
// useful[p] is true when the pair is still unvisited or still has uncaught wrong targets.
fn compute_useful(m: &Model, kc: &[u32], pc: &[u32]) -> (Vec<bool>, Vec<Vec<usize>>) {
    let mut u = vec![false; m.n * m.k];
    let mut tails: Vec<Vec<usize>> = vec![Vec::new(); m.n * m.k];
    for s in 0..m.n {
        if m.dist[m.start * m.n + s] >= INF {
            continue;
        }
        for e in 0..m.k {
            let p = s * m.k + e;
            let t = m.delta[p];
            for tp in 0..m.n {
                if m.cls[tp] != m.cls[t] && kc[p * m.n + tp] == 0 {
                    tails[p].push(tp);
                }
            }
            if pc[p] == 0 || !tails[p].is_empty() {
                u[p] = true;
            }
        }
    }
    (u, tails)
}

// After taking pair p (now at state cur = delta[p]), append a shortest word that
// separates cur from one of the still-uncaught wrong targets of p.
fn append_tail(
    m: &Model,
    rng: &mut Rng,
    w: &mut Vec<usize>,
    used: &mut Vec<usize>,
    cur: usize,
    p: usize,
    tails: &[Vec<usize>],
) -> usize {
    let n = m.n;
    let k = m.k;
    if w.len() >= LEN {
        return cur;
    }
    let rem = LEN - w.len();
    let mut bestd = INF;
    let mut cands: Vec<usize> = Vec::new();
    for &tp in tails[p].iter() {
        let d = m.dsep[cur * n + tp];
        if d == 0 || d >= INF || d > rem {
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
    let tp = cands[rng.below(cands.len())];
    let mut a = cur;
    let mut b = tp;
    while m.obs[a] == m.obs[b] && w.len() < LEN {
        let d = m.dsep[a * n + b];
        if d == 0 || d >= INF {
            break;
        }
        let mut opts: Vec<usize> = Vec::new();
        for e2 in 0..k {
            let na = m.delta[a * k + e2];
            let nb = m.delta[b * k + e2];
            if m.dsep[na * n + nb] + 1 == d {
                opts.push(e2);
            }
        }
        if opts.is_empty() {
            break;
        }
        let e2 = opts[rng.below(opts.len())];
        used.push(a * k + e2);
        w.push(e2);
        a = m.delta[a * k + e2];
        b = m.delta[b * k + e2];
    }
    a
}

fn guided_fill(m: &Model, rng: &mut Rng, w: &mut Vec<usize>, useful: &[bool], tails: &[Vec<usize>]) {
    let n = m.n;
    let k = m.k;
    let mut cur = m.start;
    let mut used: Vec<usize> = Vec::new();
    for &e in w.iter() {
        used.push(cur * k + e);
        cur = m.delta[cur * k + e];
    }
    let use_tails = rng.below(3) != 0;
    while w.len() < LEN {
        let rem = LEN - w.len();
        let mut all: Vec<usize> = Vec::new();
        let mut near: Vec<usize> = Vec::new();
        let mut bd = INF;
        for s in 0..n {
            let d = m.dist[cur * n + s];
            if d >= INF || d + 1 > rem {
                continue;
            }
            for e in 0..k {
                let p = s * k + e;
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
            used.push(cur * k + e);
            w.push(e);
            cur = m.delta[cur * k + e];
            continue;
        }
        let p = if rng.below(4) == 0 {
            all[rng.below(all.len())]
        } else {
            near[rng.below(near.len())]
        };
        let s = p / k;
        let e = p % k;
        while cur != s {
            let d = m.dist[cur * n + s];
            let mut opts: Vec<usize> = Vec::new();
            for e2 in 0..k {
                let nx = m.delta[cur * k + e2];
                if m.dist[nx * n + s] + 1 == d {
                    opts.push(e2);
                }
            }
            if opts.is_empty() {
                break;
            }
            let e2 = opts[rng.below(opts.len())];
            used.push(cur * k + e2);
            w.push(e2);
            cur = m.delta[cur * k + e2];
        }
        if cur == s && w.len() < LEN {
            used.push(p);
            w.push(e);
            cur = m.delta[p];
            if use_tails && rng.below(4) != 0 {
                cur = append_tail(m, rng, w, &mut used, cur, p, tails);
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
        0 => {
            let i = rng.below(LEN);
            w[i] = rng.below(k);
        }
        1 => {
            for _ in 0..2 {
                let i = rng.below(LEN);
                w[i] = rng.below(k);
            }
        }
        2 | 3 => {
            let i = rng.below(LEN);
            w.truncate(i);
            guided_fill(m, rng, &mut w, useful, tails);
        }
        4 => {
            let i = rng.below(LEN);
            w.truncate(i);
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
            let i = rng.below(LEN);
            w.remove(i);
            w.push(rng.below(k));
        }
    }
    w
}

struct Search {
    kc: Vec<u32>,
    pc: Vec<u32>,
    wk: i64,
    wp: i64,
    kbuf: Vec<usize>,
    pbuf: Vec<usize>,
}

impl Search {
    fn score(&mut self, m: &Model, w: &[usize]) -> i64 {
        let mut kb = std::mem::take(&mut self.kbuf);
        let mut pb = std::mem::take(&mut self.pbuf);
        m.eval(w, &mut kb, &mut pb);
        let nk = kb.iter().filter(|&&x| self.kc[x] == 0).count() as i64;
        let np = pb.iter().filter(|&&p| self.pc[p] == 0).count() as i64;
        self.kbuf = kb;
        self.pbuf = pb;
        nk * self.wk + np * self.wp
    }

    fn apply(&mut self, m: &Model, w: &[usize], add: bool) {
        let mut kb = std::mem::take(&mut self.kbuf);
        let mut pb = std::mem::take(&mut self.pbuf);
        m.eval(w, &mut kb, &mut pb);
        for &x in kb.iter() {
            if add {
                self.kc[x] += 1;
            } else {
                self.kc[x] -= 1;
            }
        }
        for &p in pb.iter() {
            if add {
                self.pc[p] += 1;
            } else {
                self.pc[p] -= 1;
            }
        }
        self.kbuf = kb;
        self.pbuf = pb;
    }

    fn slot(
        &mut self,
        m: &Model,
        rng: &mut Rng,
        init: Option<&Vec<usize>>,
        n_init: usize,
        n_iter: usize,
    ) -> Vec<usize> {
        let (useful, tails) = compute_useful(m, &self.kc, &self.pc);
        let mut best: Vec<usize> = match init {
            Some(w) => w.clone(),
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
            if cand.len() != LEN {
                continue;
            }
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
        kc: vec![0u32; m.n * m.k * m.n],
        pc: vec![0u32; m.n * m.k],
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
    for _ in 0..2 {
        for j in 0..DECK {
            let old = deck[j].clone();
            se.apply(m, &old, false);
            let w = se.slot(m, rng, Some(&old), n_init, n_iter);
            se.apply(m, &w, true);
            deck[j] = w;
        }
    }
    deck
}

fn coverage(m: &Model, deck: &[Vec<usize>]) -> usize {
    let mut seen = vec![false; m.n * m.k];
    let mut c = 0;
    for w in deck {
        let mut cur = m.start;
        for &e in w {
            let p = cur * m.k + e;
            if !seen[p] {
                seen[p] = true;
                c += 1;
            }
            cur = m.delta[p];
        }
    }
    c
}

fn intern(name: String, idx: &mut BTreeMap<String, usize>, names: &mut Vec<String>) -> usize {
    if let Some(&i) = idx.get(&name) {
        return i;
    }
    let i = names.len();
    idx.insert(name.clone(), i);
    names.push(name);
    i
}

pub fn solve(input: &Value) -> Value {
    let null = Value::Null;
    let task = mget(input, "task").unwrap_or(&null);
    let seed: i64 = match mget(input, "seed") {
        Some(Value::Int(i)) => *i,
        Some(Value::Float(f)) => *f as i64,
        _ => 0,
    };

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
    let start_name = model
        .and_then(|m| mget(m, "start"))
        .map(vstr)
        .unwrap_or_default();
    let edges = model.and_then(|m| mget(m, "edges"));
    let observe = model.and_then(|m| mget(m, "observe"));

    let mut idx: BTreeMap<String, usize> = BTreeMap::new();
    let mut names: Vec<String> = Vec::new();
    let start = intern(start_name, &mut idx, &mut names);
    if let Some(Value::Map(em)) = edges {
        for (s, row) in em.iter() {
            intern(s.clone(), &mut idx, &mut names);
            if let Value::Map(r) = row {
                for (_, t) in r.iter() {
                    intern(vstr(t), &mut idx, &mut names);
                }
            }
        }
    }
    if let Some(Value::Map(om)) = observe {
        for (s, _) in om.iter() {
            intern(s.clone(), &mut idx, &mut names);
        }
    }
    let n = names.len();

    let mut delta: Vec<usize> = (0..n * k).map(|p| p / k).collect();
    if let Some(Value::Map(em)) = edges {
        for (s, row) in em.iter() {
            let si = idx[s];
            if let Value::Map(r) = row {
                for (ev, t) in r.iter() {
                    if let Some(e) = events.iter().position(|x| x == ev) {
                        delta[si * k + e] = idx[&vstr(t)];
                    }
                }
            }
        }
    }

    let mut obs_str: Vec<String> = vec![String::new(); n];
    if let Some(Value::Map(om)) = observe {
        for (s, v) in om.iter() {
            obs_str[idx[s]] = vstr(v);
        }
    }
    let mut oidx: BTreeMap<String, usize> = BTreeMap::new();
    let mut obs: Vec<usize> = Vec::with_capacity(n);
    for s in obs_str.iter() {
        let l = oidx.len();
        let id = *oidx.entry(s.clone()).or_insert(l);
        obs.push(id);
    }

    // Moore refinement: equivalence classes of states
    let mut cls = obs.clone();
    let mut cnt = oidx.len();
    loop {
        let mut sig: BTreeMap<Vec<usize>, usize> = BTreeMap::new();
        let mut nc = vec![0usize; n];
        for s in 0..n {
            let mut v = Vec::with_capacity(k + 1);
            v.push(cls[s]);
            for e in 0..k {
                v.push(cls[delta[s * k + e]]);
            }
            let l = sig.len();
            nc[s] = *sig.entry(v).or_insert(l);
        }
        let ncnt = sig.len();
        cls = nc;
        if ncnt == cnt {
            break;
        }
        cnt = ncnt;
    }

    // all-pairs shortest distances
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

    // shortest separating word lengths for every pair of states
    let mut dsep = vec![INF; n * n];
    for a in 0..n {
        for b in 0..n {
            if obs[a] != obs[b] {
                dsep[a * n + b] = 0;
            }
        }
    }
    let mut rounds = 0usize;
    loop {
        let mut changed = false;
        for a in 0..n {
            for b in 0..n {
                let cur = dsep[a * n + b];
                if cur == 0 {
                    continue;
                }
                let mut best = cur;
                for e in 0..k {
                    let d = dsep[delta[a * k + e] * n + delta[b * k + e]];
                    if d < INF && d + 1 < best {
                        best = d + 1;
                    }
                }
                if best < cur {
                    dsep[a * n + b] = best;
                    changed = true;
                }
            }
        }
        rounds += 1;
        if !changed || rounds > n * n + 2 {
            break;
        }
    }

    let m = Model { n, k, start, delta, obs, cls, dist, dsep };

    let cost = LEN * n * 6 + 60;
    let total = (15_000_000 / cost).clamp(1200, 12000);
    let per_slot = total / (DECK * 3);
    let n_init = (per_slot / 5).max(8);
    let n_iter = per_slot.saturating_sub(n_init).max(20);

    let mut rng = Rng::new(seed as u64);
    let mut deck = build_deck(&m, &mut rng, 4, 1, n_init, n_iter);

    // R3 safety: compare with the emulated seeded random deck
    let mut mt = Mt::new(seed);
    let mut pydeck: Vec<Vec<usize>> = Vec::new();
    for _ in 0..DECK {
        let mut w = Vec::with_capacity(LEN);
        for _ in 0..LEN {
            let a = &alpha_raw[mt.below(alpha_raw.len())];
            let e = events.iter().position(|x| x == a).unwrap_or(0);
            w.push(e);
        }
        pydeck.push(w);
    }
    let pycov = coverage(&m, &pydeck);
    if coverage(&m, &deck) < pycov {
        let deck2 = build_deck(&m, &mut rng, 1, 50, n_init, n_iter);
        if coverage(&m, &deck2) >= pycov {
            deck = deck2;
        } else {
            deck = pydeck;
        }
    }

    let out: Vec<Value> = deck
        .iter()
        .map(|w| {
            let s: String = w.iter().map(|&e| events[e].as_str()).collect();
            Value::Str(s)
        })
        .collect();
    Value::List(out)
}
```

只回傳一個 ```rust 程式碼區塊。