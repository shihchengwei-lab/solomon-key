// 巴欽第 4 代（Rust）：以第 3 代為底改良。第 3 代的流程與亂數呼叫順序完全保留（題單 A / 打磨 B / 覆蓋率退路）。
// 之後加兩道補抓，兩道都只在「依（抓到的單一錯轉移數、走過的組合數、重複抓到數）嚴格變好」且 R3 仍成立時才採用：
// 1. 定點替換：對題單還沒抓到的錯，算出最短見證字串（最短路到該狀態 → 該事件 → 在正確版×錯誤版乘積上 BFS
//    找最短分辨尾巴），可串接其他未抓到錯的見證；換掉損失最小的一條，只有抓到的錯淨增加才換。
// 2. 鎖定重排：很深的錯（例如剛好 12 步才看得出來）整條字串都被見證佔滿，單換一條一定會掉別的錯。
//    這一步把見證字串放進損失最小的位置並鎖住，再讓其他字串重新搜尋把掉的錯撿回來，整體更好才採用。
// 巴欽第 3 代（Rust）：AI 在封印契約 examples/bathin2（每題 6 個種子）底下，以第 2 代為底改良，再經扎岡精煉（第十九輪）。
// 巴欽第 2 代（Rust），扎岡整理版：行為與原版相同（同樣的亂數呼叫順序、同樣的題單）。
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

fn entries<'a>(v: Option<&'a Value>, key: &str) -> &'a [(String, Value)] {
    match v.and_then(|m| mget(m, key)) {
        Some(Value::Map(x)) => x.as_slice(),
        _ => &[],
    }
}

// Python-style str() of a value.
fn vstr(v: &Value) -> String {
    match v {
        Value::Null => "None".to_string(),
        Value::Bool(b) => (if *b { "True" } else { "False" }).to_string(),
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

// Index of `key` in first-seen order.
fn intern<K: Ord>(key: K, idx: &mut BTreeMap<K, usize>) -> usize {
    let l = idx.len();
    *idx.entry(key).or_insert(l)
}

// SplitMix64 for the search.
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
    fn new(seed: i64) -> Mt {
        let mut key: Vec<u32> = Vec::new();
        let mut n = seed.unsigned_abs();
        loop {
            key.push(n as u32);
            n >>= 32;
            if n == 0 {
                break;
            }
        }
        let mut mt = vec![0u32; 624];
        mt[0] = 19650218;
        for i in 1..624 {
            mt[i] = 1812433253u32.wrapping_mul(mt[i - 1] ^ (mt[i - 1] >> 30)).wrapping_add(i as u32);
        }
        let (mut i, mut j) = (1usize, 0usize);
        for _ in 0..624usize.max(key.len()) {
            let p = mt[i - 1];
            mt[i] = (mt[i] ^ (p ^ (p >> 30)).wrapping_mul(1664525))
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
            let p = mt[i - 1];
            mt[i] = (mt[i] ^ (p ^ (p >> 30)).wrapping_mul(1566083941)).wrapping_sub(i as u32);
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
}

impl Model {
    // pairs: distinct (state,event) pairs walked by w (as state*k+event).
    // kills: faults "pair p goes to tp instead" (as p*n+tp) that w would reveal.
    fn eval(&self, w: &[usize], kills: &mut Vec<usize>, pairs: &mut Vec<usize>) {
        kills.clear();
        pairs.clear();
        let (n, k) = (self.n, self.k);
        let mut q = Vec::with_capacity(w.len() + 1);
        let mut cur = self.start;
        q.push(cur);
        for &e in w {
            cur = self.delta[cur * k + e];
            q.push(cur);
        }
        for i in 0..w.len() {
            let p = q[i] * k + w[i];
            if pairs.contains(&p) {
                continue;
            }
            pairs.push(p);
            let t = q[i + 1];
            for tp in 0..n {
                if self.cls[tp] == self.cls[t] {
                    continue;
                }
                let killed = self.obs[tp] != self.obs[t] || {
                    let mut cur = tp;
                    (i + 1..w.len()).any(|j| {
                        let pp = cur * k + w[j];
                        cur = if pp == p { tp } else { self.delta[pp] };
                        self.obs[cur] != self.obs[q[j + 1]]
                    })
                };
                if killed {
                    kills.push(p * n + tp);
                }
            }
        }
    }

    fn run(&self, w: &[usize]) -> usize {
        let mut cur = self.start;
        for &e in w {
            cur = self.delta[cur * self.k + e];
        }
        cur
    }
}

// Extend w to LEN events, steering toward reachable useful pairs not yet walked.
fn guided_fill(m: &Model, rng: &mut Rng, w: &mut Vec<usize>, useful: &[bool]) {
    let (n, k) = (m.n, m.k);
    while w.len() < LEN {
        let mut cur = m.start;
        let mut used = Vec::new();
        for &e in w.iter() {
            used.push(cur * k + e);
            cur = m.delta[cur * k + e];
        }
        let rem = LEN - w.len();
        let (mut all, mut near, mut bd) = (Vec::new(), Vec::new(), INF);
        for s in 0..n {
            let d = m.dist[cur * n + s];
            if d >= rem {
                continue;
            }
            for p in s * k..s * k + k {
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
            w.push(rng.below(k));
            continue;
        }
        let p = if rng.below(4) == 0 {
            all[rng.below(all.len())]
        } else {
            near[rng.below(near.len())]
        };
        let s = p / k;
        while cur != s {
            let d = m.dist[cur * n + s];
            let opts: Vec<usize> = (0..k).filter(|&e| m.dist[m.delta[cur * k + e] * n + s] + 1 == d).collect();
            if opts.is_empty() {
                break;
            }
            let e = opts[rng.below(opts.len())];
            w.push(e);
            cur = m.delta[cur * k + e];
        }
        if cur == s && w.len() < LEN {
            w.push(p % k);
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
        r @ 0..=1 => {
            for _ in 0..=r {
                let i = rng.below(LEN);
                w[i] = rng.below(k);
            }
        }
        2 | 3 => {
            w.truncate(rng.below(LEN));
            guided_fill(m, rng, &mut w, useful);
        }
        4 => {
            let i = rng.below(LEN);
            for x in &mut w[i..] {
                *x = rng.below(k);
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

// Greedy deck search: kc/pc count how often each fault / pair is already covered by the deck.
struct Search {
    kc: Vec<u32>,
    pc: Vec<u32>,
    wk: i64,
    wp: i64,
    n_init: usize,
    n_iter: usize,
    kb: Vec<usize>,
    pb: Vec<usize>,
}

impl Search {
    fn new(m: &Model, wk: i64, wp: i64, n_init: usize, n_iter: usize) -> Search {
        Search {
            kc: vec![0; m.n * m.k * m.n],
            pc: vec![0; m.n * m.k],
            wk,
            wp,
            n_init,
            n_iter,
            kb: Vec::new(),
            pb: Vec::new(),
        }
    }

    // Marginal score of w: new faults caught and new pairs walked, weighted.
    fn score(&mut self, m: &Model, w: &[usize]) -> i64 {
        m.eval(w, &mut self.kb, &mut self.pb);
        let nk = self.kb.iter().filter(|&&x| self.kc[x] == 0).count() as i64;
        let np = self.pb.iter().filter(|&&p| self.pc[p] == 0).count() as i64;
        nk * self.wk + np * self.wp
    }

    fn apply(&mut self, m: &Model, w: &[usize], add: bool) {
        m.eval(w, &mut self.kb, &mut self.pb);
        let bump = |c: &mut u32| if add { *c += 1 } else { *c -= 1 };
        for &x in &self.kb {
            bump(&mut self.kc[x]);
        }
        for &p in &self.pb {
            bump(&mut self.pc[p]);
        }
    }

    fn useful(&self, m: &Model) -> Vec<bool> {
        useful_of(m, &self.kc, &self.pc)
    }

    fn slot(&mut self, m: &Model, rng: &mut Rng, init: Option<&[usize]>) -> Vec<usize> {
        let useful = self.useful(m);
        let mut best = match init {
            Some(w) => w.to_vec(),
            None => random_word(m.k, rng),
        };
        let mut bs = self.score(m, &best);
        for c in 0..self.n_init {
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
        for _ in 0..self.n_iter {
            let cand = mutate(m, rng, &best, &useful);
            let s = self.score(m, &cand);
            if s >= bs {
                bs = s;
                best = cand;
            }
        }
        best
    }

    // One pass over the deck. Normally each word is re-searched starting from itself;
    // with `fresh`, a brand-new word replaces it only if its marginal score is strictly higher.
    fn refine(&mut self, m: &Model, rng: &mut Rng, deck: &mut [Vec<usize>], fresh: bool) {
        for w in deck.iter_mut() {
            self.apply(m, &w[..], false);
            let new = if fresh {
                let s_old = self.score(m, &w[..]);
                let cand = self.slot(m, rng, None);
                if self.score(m, &cand) > s_old {
                    cand
                } else {
                    w.clone()
                }
            } else {
                self.slot(m, rng, Some(&w[..]))
            };
            self.apply(m, &new, true);
            *w = new;
        }
    }

    // Like a non-fresh refine pass, but locked words are kept exactly as they are.
    fn refine_locked(&mut self, m: &Model, rng: &mut Rng, deck: &mut [Vec<usize>], locked: &[bool]) {
        for (i, w) in deck.iter_mut().enumerate() {
            if locked[i] {
                continue;
            }
            self.apply(m, &w[..], false);
            let new = self.slot(m, rng, Some(&w[..]));
            self.apply(m, &new, true);
            *w = new;
        }
    }
}

// Reachable pairs still worth walking: never walked, or with an uncaught fault.
fn useful_of(m: &Model, kc: &[u32], pc: &[u32]) -> Vec<bool> {
    let mut u = vec![false; m.n * m.k];
    for s in 0..m.n {
        if m.dist[m.start * m.n + s] >= INF {
            continue;
        }
        for p in s * m.k..s * m.k + m.k {
            let t = m.delta[p];
            u[p] = pc[p] == 0 || (0..m.n).any(|tp| m.cls[tp] != m.cls[t] && kc[p * m.n + tp] == 0);
        }
    }
    u
}

fn build_deck(m: &Model, rng: &mut Rng, wk: i64, wp: i64, n_init: usize, n_iter: usize) -> Vec<Vec<usize>> {
    let mut se = Search::new(m, wk, wp, n_init, n_iter);
    let mut deck = Vec::new();
    for _ in 0..DECK {
        let w = se.slot(m, rng, None);
        se.apply(m, &w, true);
        deck.push(w);
    }
    for _ in 0..2 {
        se.refine(m, rng, &mut deck, false);
    }
    deck
}

fn polish(m: &Model, rng: &mut Rng, base: &[Vec<usize>], n_init: usize, n_iter: usize) -> Vec<Vec<usize>> {
    let mut se = Search::new(m, 4, 1, n_init, n_iter);
    let mut deck = base.to_vec();
    for w in &deck {
        se.apply(m, w, true);
    }
    for pass in 0..3 {
        se.refine(m, rng, &mut deck, pass % 2 == 1);
    }
    deck
}

// (distinct faults caught, distinct pairs walked, faults caught at least twice)
fn deck_metric(m: &Model, deck: &[Vec<usize>]) -> (usize, usize, usize) {
    let mut kc = vec![0u32; m.n * m.k * m.n];
    let mut pc = vec![false; m.n * m.k];
    let (mut kb, mut pb) = (Vec::new(), Vec::new());
    for w in deck {
        m.eval(w, &mut kb, &mut pb);
        for &x in &kb {
            kc[x] += 1;
        }
        for &p in &pb {
            pc[p] = true;
        }
    }
    (
        kc.iter().filter(|&&c| c > 0).count(),
        pc.iter().filter(|&&b| b).count(),
        kc.iter().filter(|&&c| c > 1).count(),
    )
}

// Number of distinct (state,event) pairs walked by the deck (rule R3).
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
    seen.iter().filter(|&&b| b).count()
}

// How many words of the deck catch each fault.
fn fault_counts(m: &Model, deck: &[Vec<usize>]) -> Vec<u32> {
    let mut kc = vec![0u32; m.n * m.k * m.n];
    let (mut kb, mut pb) = (Vec::new(), Vec::new());
    for w in deck {
        m.eval(w, &mut kb, &mut pb);
        for &x in &kb {
            kc[x] += 1;
        }
    }
    kc
}

// Append a shortest path from `cur` to `s` (random tie-break). False if unreachable.
fn path_to(m: &Model, rng: &mut Rng, mut cur: usize, s: usize, w: &mut Vec<usize>) -> bool {
    let (n, k) = (m.n, m.k);
    if m.dist[cur * n + s] >= INF {
        return false;
    }
    while cur != s {
        let d = m.dist[cur * n + s];
        let opts: Vec<usize> = (0..k).filter(|&e| m.dist[m.delta[cur * k + e] * n + s] + 1 == d).collect();
        if opts.is_empty() {
            return false;
        }
        let e = opts[rng.below(opts.len())];
        w.push(e);
        cur = m.delta[cur * k + e];
    }
    true
}

// Shortest witnesses (total length, fault id, distinguishing tail) of faults uncaught by kc
// that fit in LEN steps.
fn witnesses(m: &Model, kc: &[u32]) -> Vec<(usize, usize, Vec<usize>)> {
    let (n, k) = (m.n, m.k);
    let mut seen = vec![0u32; n * n];
    let mut dep = vec![0usize; n * n];
    let mut par = vec![(0usize, 0usize); n * n];
    let mut stamp = 0u32;
    let mut budget: i64 = 20_000_000;
    let mut queue: Vec<usize> = Vec::new();
    let mut targets: Vec<(usize, usize, Vec<usize>)> = Vec::new();
    'outer: for s in 0..n {
        let d0 = m.dist[m.start * n + s];
        if d0 + 1 > LEN {
            continue;
        }
        let lim = LEN - 1 - d0;
        for e in 0..k {
            let p = s * k + e;
            let t = m.delta[p];
            for tp in 0..n {
                if m.cls[tp] == m.cls[t] || kc[p * n + tp] > 0 {
                    continue;
                }
                if budget <= 0 {
                    break 'outer;
                }
                stamp += 1;
                queue.clear();
                let st = t * n + tp;
                seen[st] = stamp;
                dep[st] = 0;
                queue.push(st);
                let mut found = if m.obs[t] != m.obs[tp] { Some(st) } else { None };
                let mut h = 0;
                while found.is_none() && h < queue.len() {
                    let x = queue[h];
                    h += 1;
                    if dep[x] >= lim {
                        continue;
                    }
                    let (a, b) = (x / n, x % n);
                    for ev in 0..k {
                        let a2 = m.delta[a * k + ev];
                        let pb = b * k + ev;
                        let b2 = if pb == p { tp } else { m.delta[pb] };
                        let y = a2 * n + b2;
                        if seen[y] == stamp {
                            continue;
                        }
                        seen[y] = stamp;
                        dep[y] = dep[x] + 1;
                        par[y] = (x, ev);
                        queue.push(y);
                        budget -= 1;
                        if m.obs[a2] != m.obs[b2] {
                            found = Some(y);
                            break;
                        }
                    }
                }
                if let Some(mut y) = found {
                    let mut suf = Vec::new();
                    while y != st {
                        let (x, ev) = par[y];
                        suf.push(ev);
                        y = x;
                    }
                    suf.reverse();
                    targets.push((d0 + 1 + suf.len(), p * n + tp, suf));
                }
            }
        }
    }
    targets
}

// A word that starts with the shortest witness of targets[first], optionally chains
// witnesses of other uncaught faults, then fills the rest toward useful pairs.
fn chain(
    m: &Model,
    rng: &mut Rng,
    targets: &[(usize, usize, Vec<usize>)],
    first: usize,
    kc: &[u32],
    useful: &[bool],
    link: bool,
) -> Vec<usize> {
    let (n, k) = (m.n, m.k);
    let fid = targets[first].1;
    let p = fid / n;
    let mut w = Vec::new();
    path_to(m, rng, m.start, p / k, &mut w);
    w.push(p % k);
    w.extend_from_slice(&targets[first].2);
    let mut used = vec![fid];
    while link && w.len() < LEN {
        let cur = m.run(&w);
        let rem = LEN - w.len();
        let mut pick: Option<(usize, usize)> = None;
        for _ in 0..40 {
            let i = rng.below(targets.len());
            let f2 = targets[i].1;
            if kc[f2] > 0 || used.contains(&f2) {
                continue;
            }
            let st2 = (f2 / n) / k;
            let d = m.dist[cur * n + st2];
            if d >= INF {
                continue;
            }
            let c = d + 1 + targets[i].2.len();
            if c > rem {
                continue;
            }
            if pick.map_or(true, |(bc, _)| c < bc) {
                pick = Some((c, i));
            }
        }
        match pick {
            None => break,
            Some((_, i)) => {
                let f2 = targets[i].1;
                let p2 = f2 / n;
                if !path_to(m, rng, cur, p2 / k, &mut w) {
                    break;
                }
                w.push(p2 % k);
                w.extend_from_slice(&targets[i].2);
                used.push(f2);
            }
        }
    }
    if w.len() < LEN {
        guided_fill(m, rng, &mut w, useful);
    }
    w.truncate(LEN);
    w
}

// Targeted patching: swap in witness words for uncaught faults whenever that strictly
// increases the number of faults caught while keeping R3.
fn patch(m: &Model, rng: &mut Rng, deck: &mut Vec<Vec<usize>>, pycov: usize, targets: &[(usize, usize, Vec<usize>)]) {
    if targets.is_empty() {
        return;
    }
    let n = m.n;
    let nf = n * m.k * n;
    let mut kc = vec![0u32; nf];
    let mut pc = vec![0u32; n * m.k];
    let mut kbs: Vec<Vec<usize>> = Vec::new();
    let mut pbs: Vec<Vec<usize>> = Vec::new();
    for w in deck.iter() {
        let (mut kb, mut pb) = (Vec::new(), Vec::new());
        m.eval(w, &mut kb, &mut pb);
        for &x in &kb {
            kc[x] += 1;
        }
        for &q in &pb {
            pc[q] += 1;
        }
        kbs.push(kb);
        pbs.push(pb);
    }
    let mut cov = pc.iter().filter(|&&c| c > 0).count();

    // Deepest witnesses first (they are the ones random search misses), random tie-break.
    let mut order: Vec<(usize, u64, usize)> =
        targets.iter().enumerate().map(|(i, t)| (LEN - t.0, rng.next(), i)).collect();
    order.sort();

    let mut mark = vec![0u32; nf];
    let mut pmark = vec![0u32; n * m.k];
    let mut ms = 0u32;
    let mut evals = 0usize;
    let cap = 1500usize;
    let (mut kb, mut pb) = (Vec::new(), Vec::new());
    for _round in 0..2 {
        for &(_, _, ti) in &order {
            if evals >= cap {
                return;
            }
            let fid = targets[ti].1;
            if kc[fid] > 0 {
                continue;
            }
            let useful = useful_of(m, &kc, &pc);
            let mut best: Option<(i64, usize, usize, Vec<usize>, Vec<usize>, Vec<usize>)> = None;
            for v in 0..3 {
                evals += 1;
                let w = chain(m, rng, targets, ti, &kc, &useful, v > 0);
                m.eval(&w, &mut kb, &mut pb);
                ms += 1;
                for &x in &kb {
                    mark[x] = ms;
                }
                for &q in &pb {
                    pmark[q] = ms;
                }
                let gained = kb.iter().filter(|&&x| kc[x] == 0).count() as i64;
                let pg = pb.iter().filter(|&&q| pc[q] == 0).count();
                for j in 0..deck.len() {
                    let lost = kbs[j].iter().filter(|&&x| kc[x] == 1 && mark[x] != ms).count() as i64;
                    let pl = pbs[j].iter().filter(|&&q| pc[q] == 1 && pmark[q] != ms).count();
                    let nc = cov + pg - pl;
                    if nc < pycov {
                        continue;
                    }
                    let d = gained - lost;
                    if d <= 0 {
                        continue;
                    }
                    if best.as_ref().map_or(true, |b| (d, nc) > (b.0, b.1)) {
                        best = Some((d, nc, j, w.clone(), kb.clone(), pb.clone()));
                    }
                }
            }
            if let Some((_, _, j, w, kbn, pbn)) = best {
                for &x in &kbs[j] {
                    kc[x] -= 1;
                }
                for &q in &pbs[j] {
                    pc[q] -= 1;
                }
                for &x in &kbn {
                    kc[x] += 1;
                }
                for &q in &pbn {
                    pc[q] += 1;
                }
                cov = pc.iter().filter(|&&c| c > 0).count();
                deck[j] = w;
                kbs[j] = kbn;
                pbs[j] = pbn;
            }
        }
    }
}

// Lock-and-reoptimize: for deep uncaught faults, put a witness word in the slot that loses
// the least, lock it, re-search every unlocked word around it, and keep the result only if the
// whole deck gets strictly better (deck_metric) and still keeps R3.
fn relock(
    m: &Model,
    rng: &mut Rng,
    deck: &mut Vec<Vec<usize>>,
    pycov: usize,
    targets: &[(usize, usize, Vec<usize>)],
    n_init: usize,
    n_iter: usize,
) {
    if targets.is_empty() || deck.len() < 2 {
        return;
    }
    let (n, k) = (m.n, m.k);
    let nf = n * k * n;
    let mut order: Vec<(usize, u64, usize)> =
        targets.iter().enumerate().map(|(i, t)| (LEN - t.0, rng.next(), i)).collect();
    order.sort();
    let mut locked = vec![false; deck.len()];
    let mut best_metric = deck_metric(m, deck);
    let ri = (n_init / 2).max(8);
    let rt = (n_iter / 2).max(20);
    let max_tries = 4usize;
    let mut tries = 0usize;
    let (mut kb, mut pb) = (Vec::new(), Vec::new());
    for &(_, _, ti) in &order {
        if tries >= max_tries {
            break;
        }
        if locked.iter().filter(|&&b| b).count() + 1 >= deck.len() {
            break;
        }
        let fid = targets[ti].1;
        let mut kc = vec![0u32; nf];
        let mut pc = vec![0u32; n * k];
        let mut kbs: Vec<Vec<usize>> = Vec::new();
        for w in deck.iter() {
            m.eval(w, &mut kb, &mut pb);
            for &x in &kb {
                kc[x] += 1;
            }
            for &q in &pb {
                pc[q] += 1;
            }
            kbs.push(kb.clone());
        }
        if kc[fid] > 0 {
            continue;
        }
        let useful = useful_of(m, &kc, &pc);
        let w = chain(m, rng, targets, ti, &kc, &useful, true);
        m.eval(&w, &mut kb, &mut pb);
        if !kb.contains(&fid) {
            continue;
        }
        let mut inw = vec![false; nf];
        for &x in &kb {
            inw[x] = true;
        }
        let mut pick: Option<(usize, usize)> = None;
        for j in 0..deck.len() {
            if locked[j] {
                continue;
            }
            let lost = kbs[j].iter().filter(|&&x| kc[x] == 1 && !inw[x]).count();
            if pick.map_or(true, |(bl, _)| lost < bl) {
                pick = Some((lost, j));
            }
        }
        let j = match pick {
            Some((_, j)) => j,
            None => break,
        };
        tries += 1;
        let mut cand = deck.clone();
        cand[j] = w;
        let mut lk = locked.clone();
        lk[j] = true;
        let mut se = Search::new(m, 4, 1, ri, rt);
        for x in &cand {
            se.apply(m, x, true);
        }
        se.refine_locked(m, rng, &mut cand, &lk);
        if coverage(m, &cand) >= pycov {
            let mt = deck_metric(m, &cand);
            if mt > best_metric {
                best_metric = mt;
                *deck = cand;
                locked = lk;
            }
        }
    }
}

pub fn solve(input: &Value) -> Value {
    let null = Value::Null;
    let task = mget(input, "task").unwrap_or(&null);
    let seed: i64 = match mget(input, "seed") {
        Some(Value::Int(i)) => *i,
        Some(Value::Float(f)) => *f as i64,
        _ => 0,
    };

    // Alphabet (with duplicates, as the random deck draws from it) and distinct events.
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

    // States, numbered in first-seen order: start, edges (sources then targets), observe.
    let model = mget(task, "model");
    let start_name = model.and_then(|m| mget(m, "start")).map(vstr).unwrap_or_default();
    let edges = entries(model, "edges");
    let observe = entries(model, "observe");
    let mut idx: BTreeMap<String, usize> = BTreeMap::new();
    let start = intern(start_name, &mut idx);
    for (s, row) in edges {
        intern(s.clone(), &mut idx);
        if let Value::Map(r) = row {
            for (_, t) in r {
                intern(vstr(t), &mut idx);
            }
        }
    }
    for (s, _) in observe {
        intern(s.clone(), &mut idx);
    }
    let n = idx.len();

    // Transitions; missing ones stay in place.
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

    // Observations as small integers.
    let mut obs_str = vec![String::new(); n];
    for (s, v) in observe {
        obs_str[idx[s]] = vstr(v);
    }
    let mut oidx: BTreeMap<String, usize> = BTreeMap::new();
    let obs: Vec<usize> = obs_str.into_iter().map(|s| intern(s, &mut oidx)).collect();

    // Moore refinement: equivalence classes of states.
    let mut cls = obs.clone();
    let mut cnt = oidx.len();
    loop {
        let mut sig: BTreeMap<Vec<usize>, usize> = BTreeMap::new();
        let nc: Vec<usize> = (0..n)
            .map(|s| {
                let mut v = vec![cls[s]];
                v.extend((0..k).map(|e| cls[delta[s * k + e]]));
                intern(v, &mut sig)
            })
            .collect();
        cls = nc;
        if sig.len() == cnt {
            break;
        }
        cnt = sig.len();
    }

    // All-pairs shortest distances (BFS from each state).
    let mut dist = vec![INF; n * n];
    for a in 0..n {
        let row = &mut dist[a * n..(a + 1) * n];
        row[a] = 0;
        let mut queue = vec![a];
        let mut h = 0;
        while h < queue.len() {
            let x = queue[h];
            h += 1;
            for e in 0..k {
                let y = delta[x * k + e];
                if row[y] >= INF {
                    row[y] = row[x] + 1;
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
    let deck_a = build_deck(&m, &mut rng, 4, 1, n_init, n_iter);

    // R3 safety: the seeded random deck as Python would draw it.
    let mut mt = Mt::new(seed);
    let mut pydeck: Vec<Vec<usize>> = Vec::new();
    for _ in 0..DECK {
        let mut w = Vec::with_capacity(LEN);
        for _ in 0..LEN {
            let a = &alpha_raw[mt.below(alpha_raw.len())];
            w.push(events.iter().position(|x| x == a).unwrap_or(0));
        }
        pydeck.push(w);
    }
    let pycov = coverage(&m, &pydeck);

    let deck = if coverage(&m, &deck_a) >= pycov {
        let deck_b = polish(&m, &mut rng, &deck_a, n_init, n_iter);
        if coverage(&m, &deck_b) >= pycov && deck_metric(&m, &deck_b) > deck_metric(&m, &deck_a) {
            deck_b
        } else {
            deck_a
        }
    } else {
        let deck2 = build_deck(&m, &mut rng, 1, 50, n_init, n_iter);
        if coverage(&m, &deck2) >= pycov {
            deck2
        } else {
            pydeck
        }
    };

    // Targeted patching for faults the search left uncaught (deep or unstable ones),
    // then lock-and-reoptimize for the deep ones a single swap cannot afford.
    let mut deck = deck;
    let kc0 = fault_counts(&m, &deck);
    let targets = witnesses(&m, &kc0);
    patch(&m, &mut rng, &mut deck, pycov, &targets);
    relock(&m, &mut rng, &mut deck, pycov, &targets, n_init, n_iter);

    Value::List(
        deck.iter()
            .map(|w| Value::Str(w.iter().map(|&e| events[e].as_str()).collect()))
            .collect(),
    )
}
