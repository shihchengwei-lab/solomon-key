你是工匠馬巴斯。請用 Rust 寫出下面這個函式的實作。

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

只回傳一個 ```rust 程式碼區塊，不要解釋。

改良模式：下面是目前已經在用、通過過檢查的版本。請在它的基礎上加強，保留它原本做得到的事，再補上它做不到的；不要整個重寫成別的東西。
```rust
// 巴欽第 2 代（Rust）：AI 在封印契約 examples/bathin 底下用 Rust 從零寫成（第十四輪），編成 WebAssembly 在三角陣裡跑。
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

fn compute_useful(m: &Model, kc: &[u32], pc: &[u32]) -> Vec<bool> {
    let mut u = vec![false; m.n * m.k];
    for s in 0..m.n {
        if m.dist[m.start * m.n + s] >= INF {
            continue;
        }
        for e in 0..m.k {
            let p = s * m.k + e;
            if pc[p] == 0 {
                u[p] = true;
                continue;
            }
            let t = m.delta[p];
            for tp in 0..m.n {
                if m.cls[tp] != m.cls[t] && kc[p * m.n + tp] == 0 {
                    u[p] = true;
                    break;
                }
            }
        }
    }
    u
}

fn guided_fill(m: &Model, rng: &mut Rng, w: &mut Vec<usize>, useful: &[bool]) {
    let n = m.n;
    let k = m.k;
    let mut cur = m.start;
    let mut used: Vec<usize> = Vec::new();
    for &e in w.iter() {
        used.push(cur * k + e);
        cur = m.delta[cur * k + e];
    }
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
        }
    }
    w.truncate(LEN);
}

fn random_word(k: usize, rng: &mut Rng) -> Vec<usize> {
    (0..LEN).map(|_| rng.below(k)).collect()
}

fn mutate(m: &Model, rng: &mut Rng, base: &[usize], useful: &[bool]) -> Vec<usize> {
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
            guided_fill(m, rng, &mut w, useful);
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
        let useful = compute_useful(m, &self.kc, &self.pc);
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
                guided_fill(m, rng, &mut w, &useful);
                w
            };
            let s = self.score(m, &w);
            if s > bs {
                bs = s;
                best = w;
            }
        }
        for _ in 0..n_iter {
            let cand = mutate(m, rng, &best, &useful);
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

    let m = Model { n, k, start, delta, obs, cls, dist };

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

以前交過、沒通過的版本，各自的失敗原因寫在上面。請留下每一版做對的地方，避開每一版做錯的地方。

沒通過的版本 1，失敗原因：
- 題庫公開題的分數 108 沒有比現行版本的 108 高；改良版要贏過現行版本才算數
```rust
// 巴欽第 3 代（Rust）：在第 2 代的基礎上加上「定點補刀」：題單排好後，
// 對每個還沒被抓到的單一轉移錯誤，用（正確版、錯誤版）配對狀態做 BFS 找最短揭穿字串，
// 再把它換進題單中貢獻最少的那一條（只在總分嚴格變好、且覆蓋率不低於隨機題單時接受）。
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

fn compute_useful(m: &Model, kc: &[u32], pc: &[u32]) -> Vec<bool> {
    let mut u = vec![false; m.n * m.k];
    for s in 0..m.n {
        if m.dist[m.start * m.n + s] >= INF {
            continue;
        }
        for e in 0..m.k {
            let p = s * m.k + e;
            if pc[p] == 0 {
                u[p] = true;
                continue;
            }
            let t = m.delta[p];
            for tp in 0..m.n {
                if m.cls[tp] != m.cls[t] && kc[p * m.n + tp] == 0 {
                    u[p] = true;
                    break;
                }
            }
        }
    }
    u
}

fn guided_fill(m: &Model, rng: &mut Rng, w: &mut Vec<usize>, useful: &[bool]) {
    let n = m.n;
    let k = m.k;
    let mut cur = m.start;
    let mut used: Vec<usize> = Vec::new();
    for &e in w.iter() {
        used.push(cur * k + e);
        cur = m.delta[cur * k + e];
    }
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
        }
    }
    w.truncate(LEN);
}

fn random_word(k: usize, rng: &mut Rng) -> Vec<usize> {
    (0..LEN).map(|_| rng.below(k)).collect()
}

fn mutate(m: &Model, rng: &mut Rng, base: &[usize], useful: &[bool]) -> Vec<usize> {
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
            guided_fill(m, rng, &mut w, useful);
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
    evals: usize,
}

impl Search {
    fn new(m: &Model, wk: i64, wp: i64) -> Search {
        Search {
            kc: vec![0u32; m.n * m.k * m.n],
            pc: vec![0u32; m.n * m.k],
            wk,
            wp,
            kbuf: Vec::new(),
            pbuf: Vec::new(),
            evals: 0,
        }
    }

    fn score(&mut self, m: &Model, w: &[usize]) -> i64 {
        let mut kb = std::mem::take(&mut self.kbuf);
        let mut pb = std::mem::take(&mut self.pbuf);
        m.eval(w, &mut kb, &mut pb);
        let nk = kb.iter().filter(|&&x| self.kc[x] == 0).count() as i64;
        let np = pb.iter().filter(|&&p| self.pc[p] == 0).count() as i64;
        self.kbuf = kb;
        self.pbuf = pb;
        self.evals += 1;
        nk * self.wk + np * self.wp
    }

    // What the deck would lose if this word (already in the deck) were removed.
    fn loss(&mut self, m: &Model, w: &[usize]) -> i64 {
        let mut kb = std::mem::take(&mut self.kbuf);
        let mut pb = std::mem::take(&mut self.pbuf);
        m.eval(w, &mut kb, &mut pb);
        let nk = kb.iter().filter(|&&x| self.kc[x] == 1).count() as i64;
        let np = pb.iter().filter(|&&p| self.pc[p] == 1).count() as i64;
        self.kbuf = kb;
        self.pbuf = pb;
        self.evals += 1;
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
        self.evals += 1;
    }

    fn slot(
        &mut self,
        m: &Model,
        rng: &mut Rng,
        init: Option<&Vec<usize>>,
        n_init: usize,
        n_iter: usize,
    ) -> Vec<usize> {
        let useful = compute_useful(m, &self.kc, &self.pc);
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
                guided_fill(m, rng, &mut w, &useful);
                w
            };
            let s = self.score(m, &w);
            if s > bs {
                bs = s;
                best = w;
            }
        }
        for _ in 0..n_iter {
            let cand = mutate(m, rng, &best, &useful);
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
    let mut se = Search::new(m, wk, wp);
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

// BFS over (correct state, mutant state) pairs: shortest word that exposes the
// single-transition mutant "transition p goes to tp".
struct Bfs {
    vis: Vec<u32>,
    par: Vec<usize>,
    pe: Vec<usize>,
    dep: Vec<usize>,
    queue: Vec<usize>,
    stamp: u32,
}

impl Bfs {
    fn new(n: usize) -> Bfs {
        Bfs {
            vis: vec![0u32; n * n],
            par: vec![0usize; n * n],
            pe: vec![0usize; n * n],
            dep: vec![0usize; n * n],
            queue: Vec::new(),
            stamp: 0,
        }
    }

    fn kill_word(&mut self, m: &Model, p: usize, tp: usize, work: &mut usize) -> Option<Vec<usize>> {
        self.stamp += 1;
        let st = self.stamp;
        let n = m.n;
        let k = m.k;
        let root = m.start * n + m.start;
        self.queue.clear();
        self.queue.push(root);
        self.vis[root] = st;
        self.dep[root] = 0;
        let mut h = 0;
        while h < self.queue.len() {
            let node = self.queue[h];
            h += 1;
            let d = self.dep[node];
            if d >= LEN {
                continue;
            }
            let a = node / n;
            let b = node % n;
            for e in 0..k {
                *work += 1;
                let a2 = m.delta[a * k + e];
                let bp = b * k + e;
                let b2 = if bp == p { tp } else { m.delta[bp] };
                if m.obs[a2] != m.obs[b2] {
                    let mut path = vec![e];
                    let mut cur = node;
                    while cur != root {
                        path.push(self.pe[cur]);
                        cur = self.par[cur];
                    }
                    path.reverse();
                    return Some(path);
                }
                let nn = a2 * n + b2;
                if self.vis[nn] != st {
                    self.vis[nn] = st;
                    self.par[nn] = node;
                    self.pe[nn] = e;
                    self.dep[nn] = d + 1;
                    self.queue.push(nn);
                }
            }
        }
        None
    }
}

// Targeted repair: put the shortest exposing word of each still-missed mutant into
// the deck in place of the slot that contributes least, when the total score improves.
fn repair(m: &Model, rng: &mut Rng, deck: &mut Vec<Vec<usize>>, pycov: usize, budget: usize) {
    if deck.len() != DECK || deck.iter().any(|w| w.len() != LEN) {
        return;
    }
    let n = m.n;
    let k = m.k;
    let mut se = Search::new(m, 4, 1);
    for w in deck.iter() {
        se.apply(m, w, true);
    }
    se.evals = 0;

    let mut bfs = Bfs::new(n);
    let mut work: usize = 0;
    const WORK_CAP: usize = 8_000_000;
    let mut targets: Vec<(usize, usize, usize, Vec<usize>)> = Vec::new();
    'outer: for s in 0..n {
        let ds = m.dist[m.start * n + s];
        if ds >= INF || ds + 1 > LEN {
            continue;
        }
        for e in 0..k {
            let p = s * k + e;
            let t = m.delta[p];
            for tp in 0..n {
                if m.cls[tp] == m.cls[t] || se.kc[p * n + tp] > 0 {
                    continue;
                }
                if work > WORK_CAP {
                    break 'outer;
                }
                if let Some(w) = bfs.kill_word(m, p, tp, &mut work) {
                    if w.len() <= LEN {
                        targets.push((w.len(), p, tp, w));
                    }
                }
            }
        }
    }
    if targets.is_empty() {
        return;
    }
    targets.sort_by(|a, b| a.0.cmp(&b.0).then(a.1.cmp(&b.1)).then(a.2.cmp(&b.2)));
    // Alternate shortest and deepest so both kinds get budget.
    let mut order: Vec<usize> = Vec::with_capacity(targets.len());
    let mut lo = 0usize;
    let mut hi = targets.len() - 1;
    let mut from_lo = true;
    loop {
        if lo > hi {
            break;
        }
        if from_lo {
            order.push(lo);
            lo += 1;
        } else {
            order.push(hi);
            if hi == 0 {
                break;
            }
            hi -= 1;
        }
        from_lo = !from_lo;
    }

    let mut losses: Vec<i64> = (0..DECK).map(|j| {
        let w = deck[j].clone();
        se.loss(m, &w)
    }).collect();

    for &ti in order.iter() {
        if se.evals > budget {
            break;
        }
        let (l, p, tp) = (targets[ti].0, targets[ti].1, targets[ti].2);
        if se.kc[p * n + tp] > 0 {
            continue;
        }
        let w0 = targets[ti].3.clone();

        // Build the best word with this forced prefix.
        let mut best: Vec<usize>;
        let mut bs: i64;
        if l >= LEN {
            best = w0.clone();
            best.truncate(LEN);
            bs = se.score(m, &best);
        } else {
            let useful = compute_useful(m, &se.kc, &se.pc);
            best = w0.clone();
            guided_fill(m, rng, &mut best, &useful);
            bs = se.score(m, &best);
            for c in 0..3 {
                let mut w = w0.clone();
                if c == 2 {
                    while w.len() < LEN {
                        w.push(rng.below(k));
                    }
                } else {
                    guided_fill(m, rng, &mut w, &useful);
                }
                if w.len() != LEN {
                    continue;
                }
                let s = se.score(m, &w);
                if s > bs {
                    bs = s;
                    best = w;
                }
            }
            for _ in 0..10 {
                let mut cand = best.clone();
                let i = l + rng.below(LEN - l);
                if rng.below(2) == 0 {
                    cand[i] = rng.below(k);
                } else {
                    cand.truncate(i);
                    guided_fill(m, rng, &mut cand, &useful);
                }
                if cand.len() != LEN {
                    continue;
                }
                let s = se.score(m, &cand);
                if s >= bs {
                    bs = s;
                    best = cand;
                }
            }
        }
        if best.len() != LEN {
            continue;
        }
        let _ = bs;

        // Try the slots that contribute least.
        let mut ord: Vec<usize> = (0..DECK).collect();
        ord.sort_by_key(|&j| (losses[j], j));
        let mut best_gain: i64 = 0;
        let mut best_j: Option<usize> = None;
        for &j in ord.iter().take(3) {
            let old = deck[j].clone();
            se.apply(m, &old, false);
            let g = se.score(m, &best) - losses[j];
            se.apply(m, &old, true);
            if g > best_gain {
                best_gain = g;
                best_j = Some(j);
            }
        }
        if let Some(j) = best_j {
            let old = deck[j].clone();
            se.apply(m, &old, false);
            se.apply(m, &best, true);
            deck[j] = best.clone();
            if coverage(m, deck) < pycov {
                se.apply(m, &best, false);
                se.apply(m, &old, true);
                deck[j] = old;
            } else {
                for jj in 0..DECK {
                    let w = deck[jj].clone();
                    losses[jj] = se.loss(m, &w);
                }
            }
        }
    }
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

    let m = Model { n, k, start, delta, obs, cls, dist };

    let cost = LEN * n * 6 + 60;
    let total = (15_000_000 / cost).clamp(1200, 12000);
    let per_slot = total / (DECK * 3);
    let n_init = (per_slot / 5).max(8);
    let n_iter = per_slot.saturating_sub(n_init).max(20);

    // The seeded random deck (Python random.Random emulation) for R3.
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

    let mut rng = Rng::new(seed as u64);
    let mut deck = build_deck(&m, &mut rng, 4, 1, n_init, n_iter);

    // R3 safety
    if coverage(&m, &deck) < pycov {
        let deck2 = build_deck(&m, &mut rng, 1, 50, n_init, n_iter);
        if coverage(&m, &deck2) >= pycov {
            deck = deck2;
        } else {
            deck = pydeck.clone();
        }
    }

    // Targeted repair for mutants the search missed (deep or unlucky ones).
    let budget = (total / 2).max(400);
    repair(&m, &mut rng, &mut deck, pycov, budget);

    if coverage(&m, &deck) < pycov {
        deck = pydeck;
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

沒通過的版本 2，失敗原因：
- 題庫公開題的分數 100 沒有比現行版本的 108 高；改良版要贏過現行版本才算數
```rust
// 巴欽第 3 代（Rust）：在第 2 代的基礎上加強。
// 1. 先對每個單一轉移錯誤（轉移 p 改去 tp）用（正確版、錯誤版）配對狀態做 BFS，求最短揭穿字串長度 L；
//    12 步內揭穿不了的錯不再計分，越深的錯權重越高（4 + 2*(L-6)）。
// 2. 搜尋時一部分候選字串用「還沒抓到的錯」的最短揭穿字串當開頭，再用 guided_fill 補滿。
// 3. 同一個錯被第二條字串抓到時給小額加分（換個情境再抓一次，對多轉移的錯比較穩）。
// 4. 題單排好後做定點補刀：對還沒抓到的錯（深的優先），把揭穿字串換進 14 格中淨得分最高的一格，
//    只在總分嚴格變好、且覆蓋率不低於隨機題單時接受。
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

struct Target {
    p: usize,
    tp: usize,
    w: Vec<usize>,
}

fn depth_weight(l: usize) -> i64 {
    4 + 2 * (l.saturating_sub(6) as i64)
}

fn compute_useful(m: &Model, kc: &[u32], pc: &[u32], mw: &[i64]) -> Vec<bool> {
    let mut u = vec![false; m.n * m.k];
    for s in 0..m.n {
        if m.dist[m.start * m.n + s] >= INF {
            continue;
        }
        for e in 0..m.k {
            let p = s * m.k + e;
            if pc[p] == 0 {
                u[p] = true;
                continue;
            }
            let t = m.delta[p];
            for tp in 0..m.n {
                let x = p * m.n + tp;
                if m.cls[tp] != m.cls[t] && kc[x] == 0 && mw[x] > 0 {
                    u[p] = true;
                    break;
                }
            }
        }
    }
    u
}

fn guided_fill(m: &Model, rng: &mut Rng, w: &mut Vec<usize>, useful: &[bool]) {
    let n = m.n;
    let k = m.k;
    let mut cur = m.start;
    let mut used: Vec<usize> = Vec::new();
    for &e in w.iter() {
        used.push(cur * k + e);
        cur = m.delta[cur * k + e];
    }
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
        }
    }
    w.truncate(LEN);
}

fn random_word(k: usize, rng: &mut Rng) -> Vec<usize> {
    (0..LEN).map(|_| rng.below(k)).collect()
}

fn mutate(m: &Model, rng: &mut Rng, base: &[usize], useful: &[bool]) -> Vec<usize> {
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
            guided_fill(m, rng, &mut w, useful);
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

struct Search<'a> {
    kc: Vec<u32>,
    pc: Vec<u32>,
    wk: i64,
    wp: i64,
    mw: &'a [i64],
    tg: &'a [Target],
    kbuf: Vec<usize>,
    pbuf: Vec<usize>,
    evals: usize,
}

impl<'a> Search<'a> {
    fn new(m: &Model, wk: i64, wp: i64, mw: &'a [i64], tg: &'a [Target]) -> Search<'a> {
        Search {
            kc: vec![0u32; m.n * m.k * m.n],
            pc: vec![0u32; m.n * m.k],
            wk,
            wp,
            mw,
            tg,
            kbuf: Vec::new(),
            pbuf: Vec::new(),
            evals: 0,
        }
    }

    // Value this word would add to the current deck.
    fn score(&mut self, m: &Model, w: &[usize]) -> i64 {
        let mut kb = std::mem::take(&mut self.kbuf);
        let mut pb = std::mem::take(&mut self.pbuf);
        m.eval(w, &mut kb, &mut pb);
        let mut nk: i64 = 0;
        for &x in kb.iter() {
            nk += match self.kc[x] {
                0 => self.mw[x],
                1 => self.mw[x] / 4,
                _ => 0,
            };
        }
        let np = pb.iter().filter(|&&p| self.pc[p] == 0).count() as i64;
        self.kbuf = kb;
        self.pbuf = pb;
        self.evals += 1;
        nk * self.wk + np * self.wp
    }

    // What the deck would lose if this word (already in the deck) were removed.
    fn loss(&mut self, m: &Model, w: &[usize]) -> i64 {
        let mut kb = std::mem::take(&mut self.kbuf);
        let mut pb = std::mem::take(&mut self.pbuf);
        m.eval(w, &mut kb, &mut pb);
        let mut nk: i64 = 0;
        for &x in kb.iter() {
            nk += match self.kc[x] {
                1 => self.mw[x],
                2 => self.mw[x] / 4,
                _ => 0,
            };
        }
        let np = pb.iter().filter(|&&p| self.pc[p] == 1).count() as i64;
        self.kbuf = kb;
        self.pbuf = pb;
        self.evals += 1;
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
        self.evals += 1;
    }

    fn open_targets(&self, m: &Model) -> Vec<usize> {
        let n = m.n;
        (0..self.tg.len())
            .filter(|&i| {
                let x = self.tg[i].p * n + self.tg[i].tp;
                self.kc[x] == 0 && self.mw[x] > 0
            })
            .collect()
    }

    fn slot(
        &mut self,
        m: &Model,
        rng: &mut Rng,
        init: Option<&Vec<usize>>,
        n_init: usize,
        n_iter: usize,
    ) -> Vec<usize> {
        let useful = compute_useful(m, &self.kc, &self.pc, self.mw);
        let open = self.open_targets(m);
        let tg = self.tg;
        let mw = self.mw;
        let n = m.n;
        let mut best: Vec<usize> = match init {
            Some(w) => w.clone(),
            None => random_word(m.k, rng),
        };
        let mut bs = self.score(m, &best);
        for c in 0..n_init {
            let w = if c % 5 == 4 {
                random_word(m.k, rng)
            } else if (c % 5 == 2 || c % 5 == 0) && !open.is_empty() {
                let a = open[rng.below(open.len())];
                let b = open[rng.below(open.len())];
                let wa = mw[tg[a].p * n + tg[a].tp];
                let wb = mw[tg[b].p * n + tg[b].tp];
                let ti = if wa >= wb { a } else { b };
                let mut w = tg[ti].w.clone();
                w.truncate(LEN);
                guided_fill(m, rng, &mut w, &useful);
                w
            } else {
                let mut w = Vec::new();
                guided_fill(m, rng, &mut w, &useful);
                w
            };
            if w.len() != LEN {
                continue;
            }
            let s = self.score(m, &w);
            if s > bs {
                bs = s;
                best = w;
            }
        }
        for _ in 0..n_iter {
            let cand = mutate(m, rng, &best, &useful);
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

fn build_deck(m: &Model, rng: &mut Rng, se: &mut Search, n_init: usize, n_iter: usize) -> Vec<Vec<usize>> {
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

// BFS over (correct state, mutant state) pairs: shortest word that exposes the
// single-transition mutant "transition p goes to tp".
struct Bfs {
    vis: Vec<u32>,
    par: Vec<usize>,
    pe: Vec<usize>,
    dep: Vec<usize>,
    queue: Vec<usize>,
    stamp: u32,
}

impl Bfs {
    fn new(n: usize) -> Bfs {
        Bfs {
            vis: vec![0u32; n * n],
            par: vec![0usize; n * n],
            pe: vec![0usize; n * n],
            dep: vec![0usize; n * n],
            queue: Vec::new(),
            stamp: 0,
        }
    }

    fn kill_word(&mut self, m: &Model, p: usize, tp: usize, work: &mut usize) -> Option<Vec<usize>> {
        self.stamp += 1;
        let st = self.stamp;
        let n = m.n;
        let k = m.k;
        let root = m.start * n + m.start;
        self.queue.clear();
        self.queue.push(root);
        self.vis[root] = st;
        self.dep[root] = 0;
        let mut h = 0;
        while h < self.queue.len() {
            let node = self.queue[h];
            h += 1;
            let d = self.dep[node];
            if d >= LEN {
                continue;
            }
            let a = node / n;
            let b = node % n;
            for e in 0..k {
                *work += 1;
                let a2 = m.delta[a * k + e];
                let bp = b * k + e;
                let b2 = if bp == p { tp } else { m.delta[bp] };
                if m.obs[a2] != m.obs[b2] {
                    let mut path = vec![e];
                    let mut cur = node;
                    while cur != root {
                        path.push(self.pe[cur]);
                        cur = self.par[cur];
                    }
                    path.reverse();
                    return Some(path);
                }
                let nn = a2 * n + b2;
                if self.vis[nn] != st {
                    self.vis[nn] = st;
                    self.par[nn] = node;
                    self.pe[nn] = e;
                    self.dep[nn] = d + 1;
                    self.queue.push(nn);
                }
            }
        }
        None
    }
}

// Targeted repair: put the exposing word of each still-missed mutant (deepest first)
// into the slot where it gains the most, only when the total weighted score strictly improves
// and coverage stays at or above the seeded random deck's.
fn repair(m: &Model, rng: &mut Rng, se: &mut Search, deck: &mut Vec<Vec<usize>>, pycov: usize, budget: usize) {
    if deck.len() != DECK || deck.iter().any(|w| w.len() != LEN) {
        return;
    }
    let n = m.n;
    let k = m.k;
    let tg = se.tg;
    let mw = se.mw;
    let mut order = se.open_targets(m);
    if order.is_empty() {
        return;
    }
    order.sort_by(|&a, &b| {
        let xa = tg[a].p * n + tg[a].tp;
        let xb = tg[b].p * n + tg[b].tp;
        mw[xb]
            .cmp(&mw[xa])
            .then(tg[b].w.len().cmp(&tg[a].w.len()))
            .then(a.cmp(&b))
    });
    let start_evals = se.evals;
    let mut losses: Vec<i64> = (0..DECK)
        .map(|j| {
            let w = deck[j].clone();
            se.loss(m, &w)
        })
        .collect();

    for &ti in order.iter() {
        if se.evals - start_evals > budget {
            break;
        }
        let x = tg[ti].p * n + tg[ti].tp;
        if se.kc[x] > 0 {
            continue;
        }
        let mut w0 = tg[ti].w.clone();
        w0.truncate(LEN);
        let l = w0.len();

        let useful = compute_useful(m, &se.kc, &se.pc, mw);
        let mut best: Vec<usize> = w0.clone();
        guided_fill(m, rng, &mut best, &useful);
        let mut bs = if best.len() == LEN { se.score(m, &best) } else { i64::MIN };
        if l < LEN {
            for c in 0..3 {
                let mut w = w0.clone();
                if c == 2 {
                    while w.len() < LEN {
                        w.push(rng.below(k));
                    }
                } else {
                    guided_fill(m, rng, &mut w, &useful);
                }
                if w.len() != LEN {
                    continue;
                }
                let s = se.score(m, &w);
                if s > bs {
                    bs = s;
                    best = w;
                }
            }
            if best.len() == LEN {
                for _ in 0..10 {
                    let mut cand = best.clone();
                    let i = l + rng.below(LEN - l);
                    if rng.below(2) == 0 {
                        cand[i] = rng.below(k);
                    } else {
                        cand.truncate(i);
                        guided_fill(m, rng, &mut cand, &useful);
                    }
                    if cand.len() != LEN {
                        continue;
                    }
                    let s = se.score(m, &cand);
                    if s >= bs {
                        bs = s;
                        best = cand;
                    }
                }
            }
        }
        if best.len() != LEN {
            continue;
        }

        let mut best_gain: i64 = 0;
        let mut best_j: Option<usize> = None;
        for j in 0..DECK {
            let old = deck[j].clone();
            se.apply(m, &old, false);
            let g = se.score(m, &best) - losses[j];
            se.apply(m, &old, true);
            if g > best_gain {
                best_gain = g;
                best_j = Some(j);
            }
        }
        if let Some(j) = best_j {
            let old = deck[j].clone();
            se.apply(m, &old, false);
            se.apply(m, &best, true);
            deck[j] = best.clone();
            if coverage(m, deck) < pycov {
                se.apply(m, &best, false);
                se.apply(m, &old, true);
                deck[j] = old;
            } else {
                for jj in 0..DECK {
                    let w = deck[jj].clone();
                    losses[jj] = se.loss(m, &w);
                }
            }
        }
    }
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

    let m = Model { n, k, start, delta, obs, cls, dist };

    // Per-mutant weights from the shortest exposing word (BFS on state pairs).
    let mut mw: Vec<i64> = vec![4i64; n * k * n];
    let mut targets: Vec<Target> = Vec::new();
    {
        let mut bfs = Bfs::new(n);
        let mut work: usize = 0;
        const WORK_CAP: usize = 8_000_000;
        'outer: for s in 0..n {
            let ds = m.dist[m.start * n + s];
            if ds >= INF || ds + 1 > LEN {
                continue;
            }
            for e in 0..k {
                let p = s * k + e;
                let t = m.delta[p];
                for tp in 0..n {
                    if m.cls[tp] == m.cls[t] {
                        continue;
                    }
                    if work > WORK_CAP {
                        break 'outer;
                    }
                    let x = p * n + tp;
                    match bfs.kill_word(&m, p, tp, &mut work) {
                        Some(w) if w.len() <= LEN => {
                            mw[x] = depth_weight(w.len());
                            targets.push(Target { p, tp, w });
                        }
                        _ => {
                            mw[x] = 0;
                        }
                    }
                }
            }
        }
    }

    let cost = LEN * n * 6 + 60;
    let total = (15_000_000 / cost).clamp(1200, 12000);
    let per_slot = total / (DECK * 3);
    let n_init = (per_slot / 5).max(8);
    let n_iter = per_slot.saturating_sub(n_init).max(20);

    // The seeded random deck (Python random.Random emulation) for R3.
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

    let mut rng = Rng::new(seed as u64);
    let mut deck = {
        let mut se = Search::new(&m, 1, 1, &mw, &targets);
        build_deck(&m, &mut rng, &mut se, n_init, n_iter)
    };

    // R3 safety
    if coverage(&m, &deck) < pycov {
        let mut se2 = Search::new(&m, 1, 200, &mw, &targets);
        let deck2 = build_deck(&m, &mut rng, &mut se2, n_init, n_iter);
        if coverage(&m, &deck2) >= pycov {
            deck = deck2;
        } else {
            deck = pydeck.clone();
        }
    }

    // Targeted repair for mutants the search missed (deep or unlucky ones).
    {
        let mut se = Search::new(&m, 1, 1, &mw, &targets);
        for w in deck.iter() {
            se.apply(&m, w, true);
        }
        let budget = (total / 2).max(400);
        repair(&m, &mut rng, &mut se, &mut deck, pycov, budget);
    }

    if deck.len() != DECK || deck.iter().any(|w| w.len() != LEN) || coverage(&m, &deck) < pycov {
        deck = pydeck;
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

上一版沒有通過，原因如下：
- 題庫公開題的分數 100 沒有比現行版本的 108 高；改良版要贏過現行版本才算數

克羅賽量出這一版在公開題上漏掉的錯（「太深」表示最短也要走到接近每條題目的長度才看得出來，「不穩」表示換個種子就會漏）：
- 全漏但不深｜match1/reading-room 的「capacity」：最短 4 步看得出來（題單每條 12 步），3/3 個種子漏掉（389, 457, 509）
- 不穩｜match1/reading-room 的「closed-admission」：最短 6 步看得出來（題單每條 12 步），2/3 個種子漏掉（457, 509）
- 全漏但不深｜match1/reading-room 的「reopen」：最短 5 步看得出來（題單每條 12 步），3/3 個種子漏掉（389, 457, 509）
- 不穩｜match2/vending 的「capacity」：最短 5 步看得出來（題單每條 12 步），2/3 個種子漏掉（613, 701）
- 不穩｜match2/vending 的「price」：最短 3 步看得出來（題單每條 12 步），1/3 個種子漏掉（787）
- 太深｜match2/vending 的「sold-out」：最短 12 步看得出來（題單每條 12 步），3/3 個種子漏掉（613, 701, 787）
- 合計：全漏但不深 2 個、不穩 3 個、太深 1 個

更早幾次也被擋過的原因（別再犯）：
- 題庫公開題的分數 108 沒有比現行版本的 108 高；改良版要贏過現行版本才算數