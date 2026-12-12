//! Word-graph HMM Viterbi with skips, repeats and garbage, per-phone confidence, checkpointed traceback.
//!
//! Graph: boundary i (0..=N) sits before word i. Each boundary has a silence state and a garbage state (both self-looping).
//! Word i has one or more pronunciation variants, each a chain of phones, each phone `d` states (min duration d frames,
//! the last state self-loops). "Ready for word i" R_i collects: silence i, garbage i, the end of word i-1, the end of
//! word k >= i or the silence / garbage after it (a repeat: jump back, cost `rep_pen`, at most `rep_back` words back) and R_{i-1} (skip word i-1, cost
//! `skip_pen`). Garbage is a free phone loop: its emission is the best class emission minus `garb_pen` per frame, and
//! entering it costs `garb_enter`. A missed word is therefore either skipped or covered by garbage; extra speech is garbage.
//!
//! Traceback memory: instead of a T x S backpointer table, the DP vector is stored every `block` frames and the
//! backpointers of one block are recomputed when the traceback reaches it (memory O((T/block + block) S), time 2x forward).

pub const NEG: f32 = -1e18;

#[derive(Clone, Debug)]
pub struct Params {
    pub alpha: f32,
    pub d: usize,
    pub skip_pen: f32,
    pub rep_pen: f32,
    pub rep_back: usize,
    pub garb_pen: f32,
    pub garb_enter: f32,
    pub garb_on: bool,
}

impl Params {
    /// Strict forced alignment: no skips, repeats or garbage (the M0 behaviour).
    pub fn strict(alpha: f32, d: usize) -> Params {
        Params { alpha, d, skip_pen: 1e9, rep_pen: 1e9, rep_back: 0, garb_pen: 0.0, garb_enter: 0.0, garb_on: false }
    }
    pub fn robust(alpha: f32, d: usize) -> Params {
        Params { alpha, d, skip_pen: DEFAULT_SKIP, rep_pen: DEFAULT_REP, rep_back: 12, garb_pen: DEFAULT_GARB, garb_enter: DEFAULT_GARB_ENTER, garb_on: true }
    }
}
// Chosen on the dev speakers (coordinate search, run 48915156302; see README).
pub const DEFAULT_SKIP: f32 = 16.0;
pub const DEFAULT_REP: f32 = 12.0;
pub const DEFAULT_GARB: f32 = 2.0;
pub const DEFAULT_GARB_ENTER: f32 = 12.0;

/// words[i][v] = phone class ids of variant v of word i.
pub type Words = Vec<Vec<Vec<u16>>>;

const K_SIL: u8 = 0;
const K_GAR: u8 = 1;
const K_PH: u8 = 2;

pub struct Compiled {
    s: usize,
    nw: usize,
    d: usize,
    kind: Vec<u8>,
    cls: Vec<u16>,
    sub: Vec<u16>,
    meta: Vec<(u32, u16, u16)>, // word, variant, phone
    first: Vec<bool>,
    sil: Vec<usize>,
    gar: Vec<usize>,
    firsts: Vec<Vec<usize>>,
    ends: Vec<Vec<usize>>,
}

pub fn compile(words: &Words, d: usize) -> Compiled {
    assert!(d >= 2, "min duration must be at least 2 states");
    let nw = words.len();
    let mut c = Compiled { s: 0, nw, d, kind: vec![], cls: vec![], sub: vec![], meta: vec![], first: vec![], sil: vec![], gar: vec![], firsts: vec![], ends: vec![] };
    let push = |c: &mut Compiled, kind: u8, cls: u16, sub: u16, meta: (u32, u16, u16), first: bool| -> usize {
        c.kind.push(kind);
        c.cls.push(cls);
        c.sub.push(sub);
        c.meta.push(meta);
        c.first.push(first);
        c.kind.len() - 1
    };
    for i in 0..=nw {
        let s = push(&mut c, K_SIL, 0, 0, (i as u32, 0, 0), false);
        c.sil.push(s);
        let g = push(&mut c, K_GAR, 0, 0, (i as u32, 0, 0), false);
        c.gar.push(g);
        if i < nw {
            let (mut fs, mut es) = (vec![], vec![]);
            for (v, ph) in words[i].iter().enumerate() {
                assert!(!ph.is_empty(), "empty pronunciation");
                for (p, &cl) in ph.iter().enumerate() {
                    for j in 0..d {
                        let id = push(&mut c, K_PH, cl, j as u16, (i as u32, v as u16, p as u16), p == 0 && j == 0);
                        if p == 0 && j == 0 {
                            fs.push(id);
                        }
                        if p + 1 == ph.len() && j == d - 1 {
                            es.push(id);
                        }
                    }
                }
            }
            c.firsts.push(fs);
            c.ends.push(es);
        }
    }
    c.s = c.kind.len();
    c
}

#[derive(Default)]
pub struct Scratch {
    endbest: Vec<(f32, u32)>,
    rep: Vec<(f32, u32)>,
}

impl Compiled {
    pub fn n_states(&self) -> usize {
        self.s
    }

    fn init(&self) -> Vec<f32> {
        let mut v = vec![NEG; self.s + 1];
        v[self.s] = 0.0;
        v
    }

    /// One frame. prev, nx: length S + 1 (the last entry is the virtual start). e: class emissions of the frame.
    fn step(&self, p: &Params, sc: &mut Scratch, prev: &[f32], e: &[f32], nx: &mut [f32], mut bp: Option<&mut [u32]>) {
        let s_v = self.s as u32;
        let d = self.d;
        let gem = e.iter().cloned().fold(NEG, f32::max) - p.garb_pen;
        sc.endbest.clear();
        for k in 0..self.nw {
            let mut best = (NEG, 0u32);
            for &s in &self.ends[k] {
                if prev[s] > best.0 {
                    best = (prev[s], s as u32);
                }
            }
            sc.endbest.push(best);
        }
        // sources of a repeat jump back: the end of word k or the silence / garbage that follows it
        sc.rep.clear();
        for k in 0..self.nw {
            let mut best = sc.endbest[k];
            for s in [self.sil[k + 1], self.gar[k + 1]] {
                if prev[s] > best.0 {
                    best = (prev[s], s as u32);
                }
            }
            sc.rep.push(best);
        }
        let mut r_prev = (NEG, s_v);
        for i in 0..=self.nw {
            let pin = if i > 0 { sc.endbest[i - 1] } else { (prev[self.s], s_v) };
            // silence
            let si = self.sil[i];
            let (mut b, mut f) = (prev[si], si as u32);
            if pin.0 > b {
                b = pin.0;
                f = pin.1;
            }
            nx[si] = b + e[0];
            if let Some(bp) = bp.as_deref_mut() {
                bp[si] = f;
            }
            // garbage
            let gi = self.gar[i];
            if p.garb_on {
                let (mut b2, mut f2) = (prev[gi], gi as u32);
                let (mut ent, mut ef) = (prev[si], si as u32);
                if pin.0 > ent {
                    ent = pin.0;
                    ef = pin.1;
                }
                if ent - p.garb_enter > b2 {
                    b2 = ent - p.garb_enter;
                    f2 = ef;
                }
                nx[gi] = b2 + gem;
                if let Some(bp) = bp.as_deref_mut() {
                    bp[gi] = f2;
                }
            } else {
                nx[gi] = NEG;
            }
            if i == self.nw {
                break;
            }
            // ready for word i
            let (mut rb, mut rf) = (prev[si], si as u32);
            if prev[gi] > rb {
                rb = prev[gi];
                rf = gi as u32;
            }
            if pin.0 > rb {
                rb = pin.0;
                rf = pin.1;
            }
            if p.rep_back > 0 {
                let hi = (i + p.rep_back + 1).min(self.nw);
                for k in i..hi {
                    let c = sc.rep[k].0 - p.rep_pen;
                    if c > rb {
                        rb = c;
                        rf = sc.rep[k].1;
                    }
                }
            }
            if r_prev.0 - p.skip_pen > rb {
                rb = r_prev.0 - p.skip_pen;
                rf = r_prev.1;
            }
            r_prev = (rb, rf);
            for &f0 in &self.firsts[i] {
                let (mut b3, mut f3) = (rb, rf);
                if d == 1 && prev[f0] > b3 {
                    b3 = prev[f0];
                    f3 = f0 as u32;
                }
                nx[f0] = b3 + e[self.cls[f0] as usize];
                if let Some(bp) = bp.as_deref_mut() {
                    bp[f0] = f3;
                }
            }
        }
        for s in 0..self.s {
            if self.kind[s] != K_PH || self.first[s] {
                continue;
            }
            let (mut b, mut f) = (prev[s - 1], (s - 1) as u32);
            if self.sub[s] as usize == d - 1 && prev[s] > b {
                b = prev[s];
                f = s as u32;
            }
            nx[s] = b + e[self.cls[s] as usize];
            if let Some(bp) = bp.as_deref_mut() {
                bp[s] = f;
            }
        }
        nx[self.s] = NEG;
    }

    fn final_state(&self, p: &Params, last: &[f32], sc: &mut Scratch) -> usize {
        let mut best = (NEG * 2.0, 0usize);
        let nw = self.nw;
        sc.endbest.clear();
        for k in 0..nw {
            for &s in &self.ends[k] {
                let v = last[s] - p.skip_pen * (nw - 1 - k) as f32;
                if v > best.0 {
                    best = (v, s);
                }
            }
        }
        for k in 0..=nw {
            let pen = p.skip_pen * (nw - k) as f32;
            for &s in &[self.sil[k], self.gar[k]] {
                let v = last[s] - pen;
                if v > best.0 {
                    best = (v, s);
                }
            }
        }
        best.1
    }

    /// Viterbi path: state id per frame. em is T x C row-major. `block` frames between checkpoints.
    pub fn decode(&self, p: &Params, em: &[f32], t: usize, c: usize, block: usize) -> Vec<u32> {
        assert!(t > 0 && em.len() >= t * c);
        let block = block.max(1);
        let sv = self.s + 1;
        let mut sc = Scratch::default();
        let mut ck: Vec<Vec<f32>> = vec![];
        let mut prev = self.init();
        let mut nx = vec![NEG; sv];
        for ti in 0..t {
            if ti % block == 0 {
                ck.push(prev.clone());
            }
            self.step(p, &mut sc, &prev, &em[ti * c..(ti + 1) * c], &mut nx, None);
            std::mem::swap(&mut prev, &mut nx);
        }
        let mut cur = self.final_state(p, &prev, &mut sc) as u32;
        let mut path = vec![0u32; t];
        let mut bp = vec![0u32; block * self.s];
        for b in (0..ck.len()).rev() {
            let (lo, hi) = (b * block, ((b + 1) * block).min(t));
            let mut pv = ck[b].clone();
            for ti in lo..hi {
                let row = &mut bp[(ti - lo) * self.s..(ti - lo + 1) * self.s];
                self.step(p, &mut sc, &pv, &em[ti * c..(ti + 1) * c], &mut nx, Some(row));
                std::mem::swap(&mut pv, &mut nx);
            }
            for ti in (lo..hi).rev() {
                path[ti] = cur;
                cur = bp[(ti - lo) * self.s + cur as usize];
            }
            ck[b] = vec![];
        }
        path
    }

    /// Decode peak working set in bytes (for reporting): checkpoints plus one block of backpointers.
    pub fn working_bytes(&self, t: usize, block: usize) -> usize {
        ((t + block - 1) / block) * (self.s + 1) * 4 + block * self.s * 4
    }
}

pub fn default_block(t: usize) -> usize {
    ((t as f64).sqrt().ceil() as usize).max(16)
}

#[derive(Clone, Debug)]
pub struct PhoneSeg {
    pub kind: u8, // 0 silence, 1 garbage, 2 phone
    pub word: u32,
    pub var: u16,
    pub phone: u16,
    pub start: u32, // frames, end exclusive
    pub end: u32,
    pub conf_post: f32, // mean posterior of the assigned class over the segment
    pub conf_gop: f32,  // mean (log post of the assigned class - best log post), <= 0
}

#[derive(Clone, Debug)]
pub struct WordVisit {
    pub word: u32,
    pub var: u16,
    pub n_phones: u16,
    pub start: u32,
    pub end: u32,
    pub conf_mean: f32,
    pub conf_min: f32,
}

pub struct Alignment {
    pub segs: Vec<PhoneSeg>,
    pub visits: Vec<WordVisit>,
    pub path: Vec<u32>,
}

/// Turn the state path into segments with confidences. lp = log posteriors (T x C).
pub fn segments(g: &Compiled, path: &[u32], lp: &[f32], c: usize) -> Alignment {
    let mut segs: Vec<PhoneSeg> = vec![];
    let mut cur: Option<(usize, u32)> = None; // (state meta source, start frame)
    let mut acc = (0f32, 0f32);
    let flush = |segs: &mut Vec<PhoneSeg>, st: usize, start: u32, end: u32, acc: (f32, f32)| {
        let n = (end - start) as f32;
        let (w, v, ph) = g.meta[st];
        segs.push(PhoneSeg { kind: g.kind[st], word: w, var: v, phone: ph, start, end, conf_post: acc.0 / n, conf_gop: acc.1 / n });
    };
    for (t, &s) in path.iter().enumerate() {
        let s = s as usize;
        let new = match cur {
            None => true,
            Some((q, _)) => g.kind[q] != g.kind[s] || g.meta[q] != g.meta[s] || (g.kind[s] == K_PH && g.sub[s] == 0),
        };
        if new {
            if let Some((q, st)) = cur {
                flush(&mut segs, q, st, t as u32, acc);
            }
            cur = Some((s, t as u32));
            acc = (0.0, 0.0);
        }
        if g.kind[s] == K_PH {
            let row = &lp[t * c..(t + 1) * c];
            let best = row.iter().cloned().fold(f32::MIN, f32::max);
            let l = row[g.cls[s] as usize];
            acc.0 += l.exp();
            acc.1 += l - best;
        }
    }
    if let Some((q, st)) = cur {
        flush(&mut segs, q, st, path.len() as u32, acc);
    }
    let mut visits: Vec<WordVisit> = vec![];
    let mut open: Option<WordVisit> = None;
    let (mut sum, mut cnt) = (0f32, 0f32);
    for sg in &segs {
        if sg.kind != K_PH {
            continue;
        }
        if sg.phone == 0 {
            if let Some(mut v) = open.take() {
                v.conf_mean = sum / cnt;
                visits.push(v);
            }
            open = Some(WordVisit { word: sg.word, var: sg.var, n_phones: 0, start: sg.start, end: sg.end, conf_mean: 0.0, conf_min: 1.0 });
            sum = 0.0;
            cnt = 0.0;
        }
        if let Some(v) = open.as_mut() {
            v.n_phones += 1;
            v.end = sg.end;
            v.conf_min = v.conf_min.min(sg.conf_post);
            sum += sg.conf_post;
            cnt += 1.0;
        }
    }
    if let Some(mut v) = open.take() {
        v.conf_mean = sum / cnt;
        visits.push(v);
    }
    Alignment { segs, visits, path: path.to_vec() }
}

/// Emission scores: log posterior minus alpha * log prior.
pub fn emissions(lp: &[f32], t: usize, c: usize, log_prior: &[f32], alpha: f32) -> Vec<f32> {
    let mut em = vec![0f32; t * c];
    for ti in 0..t {
        for k in 0..c {
            em[ti * c + k] = lp[ti * c + k] - alpha * log_prior[k];
        }
    }
    em
}

pub fn align(g: &Compiled, p: &Params, lp: &[f32], t: usize, c: usize, log_prior: &[f32]) -> Alignment {
    let em = emissions(lp, t, c, log_prior, p.alpha);
    let path = g.decode(p, &em, t, c, default_block(t));
    segments(g, &path, lp, c)
}
