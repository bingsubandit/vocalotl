//! M3b estimators on token records (`tokens.rs`): `m0avg` (the frozen M1 v2 method) and HSTW (`hstw.rs`) on the same tokens, token
//! weights, precision-weighted fusion and the multi-frame DAP fallback. Everything here is deterministic and WASM-compatible.

use crate::ceiling::{AveragedFitCriterion, CeilingCriterion};
use crate::estimate::{estimate, Residuals};
use crate::formants::CEILINGS;
use crate::hstw::{self, HarmonicScratch, Rows, Templates};
use crate::lpc::{levinson, poles_to_formants, DapScratch};
use crate::scale::{huber, median, Rng};
use crate::tokens::Token;

// ---- weighted robust helpers -----------------------------------------------------------------------------------------------

fn wmedian(x: &[f64], w: &[f64]) -> f64 {
    let mut o: Vec<usize> = (0..x.len()).collect();
    o.sort_by(|&a, &b| x[a].partial_cmp(&x[b]).unwrap());
    let tot: f64 = w.iter().sum();
    let mut c = 0.0;
    for (k, &i) in o.iter().enumerate() {
        c += w[i];
        if c >= 0.5 * tot {
            if (c - 0.5 * tot).abs() < 1e-12 * tot && k + 1 < o.len() {
                return 0.5 * (x[i] + x[o[k + 1]]);
            }
            return x[i];
        }
    }
    f64::NAN
}

/// Huber location with inverse-variance weights (the benchmark's `whuber`): z = |x - mu| sqrt(w), scale 1.4826 median(z).
pub fn whuber(x: &[f64], w: &[f64]) -> f64 {
    let (mut xs, mut ws) = (vec![], vec![]);
    for (a, b) in x.iter().zip(w) {
        if a.is_finite() && *b > 0.0 {
            xs.push(*a);
            ws.push(*b);
        }
    }
    if xs.is_empty() {
        return f64::NAN;
    }
    let mut mu = wmedian(&xs, &ws);
    for _ in 0..30 {
        let mut z: Vec<f64> = xs.iter().zip(&ws).map(|(a, b)| (a - mu).abs() * b.sqrt()).collect();
        let sc = 1.4826 * median(&mut z) + 1e-9;
        let (mut sw, mut swx) = (0.0, 0.0);
        for (a, b) in xs.iter().zip(&ws) {
            let h = (1.345 * sc / ((a - mu).abs() * b.sqrt()).max(1e-12)).min(1.0) * b;
            sw += h;
            swx += h * a;
        }
        let new = swx / sw;
        if (new - mu).abs() < 1e-9 {
            mu = new;
            break;
        }
        mu = new;
    }
    mu
}

// ---- norms and m0avg ---------------------------------------------------------------------------------------------------------

#[derive(Clone, Debug)]
pub struct Norms {
    pub names: Vec<String>,
    /// ln Hz of F1..F3 of the reference speaker, per vowel.
    pub mu: Vec<[f64; 3]>,
}

impl Norms {
    pub fn index(&self, l: &str) -> Option<usize> {
        self.names.iter().position(|n| n == l)
    }
}

/// d[c][token] residual values (frames x 3) of the tokens at ceiling c; tokens without norm get empty vectors.
fn residuals(tokens: &[&Token], nm: &Norms) -> Vec<Vec<Vec<f64>>> {
    (0..CEILINGS.len())
        .map(|c| {
            tokens
                .iter()
                .map(|t| match nm.index(&t.label) {
                    Some(vi) if t.formants.len() > c => t.formants[c]
                        .iter()
                        .flat_map(|f| (0..3).map(move |k| (f[k] as f64).ln() - nm.mu[vi][k]))
                        .collect(),
                    _ => vec![],
                })
                .collect()
        })
        .collect()
}

#[derive(Clone, Debug)]
pub struct M0 {
    pub log_s: f64,
    pub best: usize,
    pub weights: Vec<f64>,
}

fn wscore(d: &[Vec<f64>], tw: &[f64]) -> f64 {
    let (mut x, mut w, mut tot, mut fin) = (vec![], vec![], 0.0, 0.0);
    for (v, &t) in d.iter().zip(tw) {
        tot += t * v.len() as f64;
        for a in v {
            if a.is_finite() {
                x.push(*a);
                w.push(t);
                fin += t;
            }
        }
    }
    if x.len() < 10 {
        return 9.0;
    }
    let m = wmedian(&x, &w);
    let dev: Vec<f64> = x.iter().map(|a| (a - m).abs()).collect();
    1.4826 * wmedian(&dev, &w) + 0.5 * (1.0 - fin / tot)
}

/// `m0avg` of the M1 v2 round on token records. With `tw` the pooling and the score use the token weights.
pub fn m0avg(tokens: &[&Token], nm: &Norms, tw: Option<&[f64]>) -> Option<M0> {
    let d = residuals(tokens, nm);
    let n = tokens.iter().filter(|t| nm.index(&t.label).is_some()).count();
    if n < 3 {
        return None;
    }
    match tw {
        None => {
            let r: Residuals = d.iter().map(|c| c.iter().map(|v| v.as_slice()).collect()).collect();
            let e = estimate(&AveragedFitCriterion, &r);
            e.log_s.is_finite().then_some(M0 {
                log_s: e.log_s,
                best: e.best,
                weights: e.weights,
            })
        }
        Some(tw) => {
            let scores: Vec<f64> = d.iter().map(|c| wscore(c, tw)).collect();
            let wts = AveragedFitCriterion.weights(&scores, n);
            let (mut sw, mut swx) = (0.0, 0.0);
            for c in 0..d.len() {
                if wts[c] < 1e-12 {
                    continue;
                }
                let (mut x, mut w) = (vec![], vec![]);
                for (v, &t) in d[c].iter().zip(tw) {
                    for a in v {
                        x.push(*a);
                        w.push(t);
                    }
                }
                let s = whuber(&x, &w);
                if s.is_finite() {
                    sw += wts[c];
                    swx += wts[c] * s;
                }
            }
            if sw <= 0.0 {
                return None;
            }
            let best = (0..wts.len()).fold(0, |b, i| if wts[i] > wts[b] { i } else { b });
            Some(M0 {
                log_s: swx / sw,
                best,
                weights: wts,
            })
        }
    }
}

/// Residuals of every token at every ceiling, computed once, for `m0avg` over many selections of the same tokens (the bootstrap).
pub struct TokenResiduals {
    d: Vec<Vec<Vec<f64>>>,
    has_norm: Vec<bool>,
}

impl TokenResiduals {
    pub fn new(tokens: &[&Token], nm: &Norms) -> TokenResiduals {
        TokenResiduals {
            d: residuals(tokens, nm),
            has_norm: tokens.iter().map(|t| nm.index(&t.label).is_some()).collect(),
        }
    }

    /// `m0avg(tokens[idx], nm, None)` (the draw `idx` may repeat tokens).
    pub fn m0avg(&self, idx: &[usize]) -> Option<M0> {
        let n = idx.iter().filter(|&&i| self.has_norm[i]).count();
        if n < 3 {
            return None;
        }
        let r: Residuals = self
            .d
            .iter()
            .map(|c| idx.iter().map(|&i| c[i].as_slice()).collect())
            .collect();
        let e = estimate(&AveragedFitCriterion, &r);
        e.log_s.is_finite().then_some(M0 {
            log_s: e.log_s,
            best: e.best,
            weights: e.weights,
        })
    }
}

/// Per-token median residual at ceiling `c` minus `log_s` (the token's own deviation from the reading), NaN if none.
pub fn token_dev(tokens: &[&Token], nm: &Norms, c: usize, log_s: f64) -> Vec<f64> {
    let d = residuals(tokens, nm);
    d[c].iter()
        .map(|v| {
            let mut f: Vec<f64> = v.iter().cloned().filter(|x| x.is_finite()).collect();
            if f.len() < 3 {
                f64::NAN
            } else {
                median(&mut f) - log_s
            }
        })
        .collect()
}

/// Alternating Huber fit of the vowel norms on training readings (the M1 v2 `fit_norms`): the mean log s over `groups` (speakers) is 0.
/// `units[i]` are the tokens of one reading, `group[i]` its speaker index.
pub fn fit_norms(units: &[Vec<&Token>], group: &[usize], names: &[String], iters: usize) -> Norms {
    let nv = names.len();
    let mut mu = vec![[0.0; 3]; nv];
    for v in 0..nv {
        for k in 0..3 {
            let mut x: Vec<f64> = vec![];
            for u in units {
                for t in u.iter().filter(|t| t.label == names[v]) {
                    for f in &t.formants[1] {
                        if f[k].is_finite() {
                            x.push((f[k] as f64).ln());
                        }
                    }
                }
            }
            mu[v][k] = median(&mut x);
        }
    }
    let mut nm = Norms {
        names: names.to_vec(),
        mu,
    };
    let ng = group.iter().max().map_or(0, |m| m + 1);
    for _ in 0..iters {
        let est: Vec<Option<M0>> = units.iter().map(|u| m0avg(u, &nm, None)).collect();
        let mut gs = vec![(0.0, 0usize); ng];
        for (e, &g) in est.iter().zip(group) {
            if let Some(e) = e {
                gs[g].0 += e.log_s;
                gs[g].1 += 1;
            }
        }
        let gm: Vec<f64> = gs.iter().filter(|(_, n)| *n > 0).map(|(s, n)| s / *n as f64).collect();
        let c = gm.iter().sum::<f64>() / gm.len().max(1) as f64;
        let mut res: Vec<Vec<Vec<f64>>> = vec![vec![vec![]; 3]; nv];
        for (u, e) in units.iter().zip(&est) {
            let Some(e) = e else { continue };
            for t in u {
                let Some(vi) = nm.index(&t.label) else { continue };
                for f in &t.formants[e.best] {
                    for k in 0..3 {
                        if f[k].is_finite() {
                            res[vi][k].push((f[k] as f64).ln() - (e.log_s - c));
                        }
                    }
                }
            }
        }
        for v in 0..nv {
            for k in 0..3 {
                let h = huber(&res[v][k]);
                if h.is_finite() {
                    nm.mu[v][k] = h;
                }
            }
        }
    }
    nm
}

// ---- token weights ---------------------------------------------------------------------------------------------------------------

/// Inverse-variance token weights: Gamma GLM (log link) of the token's squared deviation from its reading on the covariates
/// below, fitted by Fisher scoring (for the gamma family with log link the working weights are 1). Linear predictor clipped to its
/// training range, weight 1/exp(eta) scaled to mean 1 on the training tokens.
#[derive(Clone, Debug)]
pub struct WeightModel {
    pub beta: Vec<f64>,
    pub mean: Vec<f64>,
    pub sd: Vec<f64>,
    pub lo: f64,
    pub hi: f64,
    pub norm: f64,
}

pub const N_COV: usize = 2 + 3 + 1 + 7 + 7;

pub fn covariates(t: &Token) -> [f64; N_COV] {
    let mut x = [0.0; N_COV];
    x[0] = (t.dur.max(0.01)).ln();
    x[1] = (t.f0.max(40.0) as f64).ln();
    if t.stress == 0 {
        x[2] = 1.0;
    }
    if t.stress == 2 {
        x[3] = 1.0;
    }
    if t.stress < 0 {
        x[4] = 1.0;
    }
    if t.conf.is_finite() {
        let c = (t.conf as f64).clamp(1e-3, 1.0 - 1e-3);
        x[5] = (c / (1.0 - c)).ln();
    }
    if (1..8).contains(&t.prev) {
        x[6 + (t.prev as usize - 1)] = 1.0;
    }
    if (1..8).contains(&t.next) {
        x[13 + (t.next as usize - 1)] = 1.0;
    }
    x
}

impl WeightModel {
    pub fn fit(tokens: &[&Token], y: &[f64], ridge: f64) -> Option<WeightModel> {
        let rows: Vec<usize> = (0..tokens.len()).filter(|&i| y[i].is_finite()).collect();
        if rows.len() < 50 {
            return None;
        }
        let x: Vec<[f64; N_COV]> = rows.iter().map(|&i| covariates(tokens[i])).collect();
        let n = rows.len() as f64;
        let mean: Vec<f64> = (0..N_COV).map(|k| x.iter().map(|r| r[k]).sum::<f64>() / n).collect();
        let sd: Vec<f64> = (0..N_COV)
            .map(|k| ((x.iter().map(|r| (r[k] - mean[k]).powi(2)).sum::<f64>() / n).sqrt()).max(1e-9))
            .collect();
        let p = N_COV + 1;
        let z: Vec<Vec<f64>> = x
            .iter()
            .map(|r| {
                std::iter::once(1.0)
                    .chain((0..N_COV).map(|k| (r[k] - mean[k]) / sd[k]))
                    .collect()
            })
            .collect();
        let yy: Vec<f64> = rows.iter().map(|&i| y[i] + 1e-8).collect();
        let mut beta = vec![0.0; p];
        beta[0] = (yy.iter().sum::<f64>() / n).ln();
        for _ in 0..25 {
            let eta: Vec<f64> = z
                .iter()
                .map(|r| r.iter().zip(&beta).map(|(a, b)| a * b).sum::<f64>().clamp(-30.0, 30.0))
                .collect();
            // working response eta + (y - mu)/mu, weights 1
            let wz: Vec<f64> = (0..z.len())
                .map(|i| eta[i] + (yy[i] - eta[i].exp()) / eta[i].exp())
                .collect();
            let mut a = vec![0.0; p * p];
            let mut b = vec![0.0; p];
            for i in 0..z.len() {
                for j in 0..p {
                    b[j] += z[i][j] * wz[i];
                    for k in 0..p {
                        a[j * p + k] += z[i][j] * z[i][k];
                    }
                }
            }
            for j in 1..p {
                a[j * p + j] += ridge * n;
            }
            if !solve(&mut a, &mut b, p) {
                return None;
            }
            let d: f64 = b.iter().zip(&beta).map(|(u, v)| (u - v).abs()).sum();
            beta = b;
            if d < 1e-6 {
                break;
            }
        }
        let eta: Vec<f64> = z
            .iter()
            .map(|r| r.iter().zip(&beta).map(|(a, b)| a * b).sum())
            .collect();
        let (lo, hi) = (
            eta.iter().cloned().fold(f64::INFINITY, f64::min),
            eta.iter().cloned().fold(f64::NEG_INFINITY, f64::max),
        );
        let norm = eta.iter().map(|e| (-e).exp()).sum::<f64>() / n;
        Some(WeightModel {
            beta,
            mean,
            sd,
            lo,
            hi,
            norm,
        })
    }

    pub fn weight(&self, t: &Token) -> f64 {
        let x = covariates(t);
        let mut eta = self.beta[0];
        for k in 0..N_COV {
            eta += self.beta[k + 1] * (x[k] - self.mean[k]) / self.sd[k];
        }
        (-eta.clamp(self.lo, self.hi)).exp() / self.norm
    }

    pub fn weights(&self, tokens: &[&Token]) -> Vec<f64> {
        tokens.iter().map(|t| self.weight(t)).collect()
    }
}

fn solve(a: &mut [f64], b: &mut [f64], n: usize) -> bool {
    // Gaussian elimination with partial pivoting (small systems)
    for c in 0..n {
        let mut p = c;
        for r in c + 1..n {
            if a[r * n + c].abs() > a[p * n + c].abs() {
                p = r;
            }
        }
        if a[p * n + c].abs() < 1e-12 {
            return false;
        }
        if p != c {
            for k in 0..n {
                a.swap(c * n + k, p * n + k);
            }
            b.swap(c, p);
        }
        for r in c + 1..n {
            let f = a[r * n + c] / a[c * n + c];
            for k in c..n {
                a[r * n + k] -= f * a[c * n + k];
            }
            b[r] -= f * b[c];
        }
    }
    for c in (0..n).rev() {
        let mut s = b[c];
        for k in c + 1..n {
            s -= a[c * n + k] * b[k];
        }
        b[c] = s / a[c * n + c];
    }
    true
}

// ---- multi-frame DAP --------------------------------------------------------------------------------------------------------------

/// Multi-frame discrete all-pole fit (after Wang and Quatieri 2010, high-pitch formant estimation by pooling the harmonics of
/// several frames whose F0 differs, and El-Jaroudi and Makhoul 1991): the harmonic samples of all frames of a token (each frame's
/// level normalised by its mean dB) form one denser sampled spectrum, to which an order-10 DAP model is fitted by the EM-IS iteration
/// of `lpc::lp_dap`, at each M0 ceiling (sampling rate 2 x ceiling, the same 50 Hz pre-emphasis). Returns F1..F3 per ceiling (one
/// "frame" per token) or None when the samples cover fewer than 12 grid bins.
pub fn mf_dap_formants(t: &Token, scratch: &mut DapScratch) -> Option<Vec<Vec<[f32; 3]>>> {
    const G: usize = 257;
    let mut out = vec![];
    for &c in CEILINGS.iter() {
        let fs2 = 2.0 * c;
        let al = (-2.0 * std::f64::consts::PI * 50.0 / fs2).exp();
        let mut sum = vec![0.0; G];
        let mut cnt = vec![0usize; G];
        for fr in &t.frames {
            let ok: Vec<usize> = (0..fr.db.len()).filter(|&h| fr.snr[h] >= 0.0).collect();
            if ok.len() < 4 {
                continue;
            }
            let mean = ok.iter().map(|&h| fr.db[h] as f64).sum::<f64>() / ok.len() as f64;
            for &h in &ok {
                let f = (h + 1) as f64 * fr.f0 as f64;
                if f >= 0.97 * c {
                    continue;
                }
                let w = 2.0 * std::f64::consts::PI * f / fs2;
                let pre = 1.0 + al * al - 2.0 * al * w.cos();
                let g = ((w / std::f64::consts::PI * (G - 1) as f64).round() as usize).min(G - 1);
                sum[g] += (fr.db[h] as f64 - mean) * std::f64::consts::LN_10 / 10.0 + pre.ln();
                cnt[g] += 1;
            }
        }
        let bins: Vec<usize> = (0..G).filter(|&g| cnt[g] > 0).collect();
        if bins.len() < 12 {
            return None;
        }
        let lp: Vec<f64> = bins.iter().map(|&g| sum[g] / cnt[g] as f64).collect();
        let pk: Vec<f64> = lp.iter().map(|v| v.exp()).collect();
        let mut pt = vec![0.0; G];
        let mut j = 0;
        for g in 0..G {
            while j + 1 < bins.len() && bins[j + 1] <= g {
                j += 1;
            }
            let v = if g <= bins[0] {
                lp[0]
            } else if g >= bins[bins.len() - 1] {
                lp[lp.len() - 1]
            } else {
                let tt = (g - bins[j]) as f64 / (bins[j + 1] - bins[j]) as f64;
                lp[j] + tt * (lp[j + 1] - lp[j])
            };
            pt[g] = v.exp();
        }
        let tabs = &scratch.tabs;
        let mut a = vec![0.0; 11];
        for _ in 0..8 {
            let r: Vec<f64> = (0..=10)
                .map(|n| {
                    let mut acc = pt[0] + if n % 2 == 0 { pt[G - 1] } else { -pt[G - 1] };
                    for kk in 1..G - 1 {
                        acc += 2.0 * pt[kk] * tabs.cos[(kk * n) % 512];
                    }
                    acc / 512.0
                })
                .collect();
            let (an, e) = levinson(&r, 10);
            a = an;
            for kk in 0..G {
                let (mut re, mut im) = (0.0, 0.0);
                for (m, am) in a.iter().enumerate() {
                    re += am * tabs.cos[(kk * m) % 512];
                    im -= am * tabs.sin[(kk * m) % 512];
                }
                pt[kk] = e / (re * re + im * im + 1e-20);
            }
            for (&g, &pv) in bins.iter().zip(&pk) {
                pt[g] = pv;
            }
        }
        match poles_to_formants(&a, fs2, 3) {
            Some((f, _)) => out.push(vec![[f[0] as f32, f[1] as f32, f[2] as f32]]),
            None => out.push(vec![[f32::NAN; 3]]),
        }
    }
    Some(out)
}

/// The token with its formants replaced by the multi-frame DAP result.
pub fn mf_token(t: &Token, scratch: &mut DapScratch) -> Option<Token> {
    let f = mf_dap_formants(t, scratch)?;
    let mut o = t.clone();
    o.formants = f;
    o.frames = vec![];
    Some(o)
}

// ---- readings, bootstrap, fusion ------------------------------------------------------------------------------------------------

/// Trained components of one fold or of the frozen method.
pub struct Models {
    pub norms: Norms,
    pub tmpl: Templates,
    pub wm: Option<WeightModel>,
    pub mf_norms: Option<Norms>,
}

#[derive(Clone, Copy, Debug, Default)]
pub struct Reading {
    pub n_tokens: usize,
    pub m0: f64,
    pub hs: f64,
    pub m0w: f64,
    pub hsw: f64,
    pub mf: f64,
    /// BLUE weight of m0avg in the fusion of m0avg and HSTW (full reading); weighted pair likewise.
    pub lam: f64,
    pub lamw: f64,
    pub fuse: f64,
    pub fusew: f64,
    pub sd_m0: f64,
    pub sd_hs: f64,
    pub corr: f64,
    pub neff_ceil: f64,
    pub ceil: f64,
}

fn var_cov(a: &[f64], b: &[f64]) -> (f64, f64, f64) {
    let n = a.len() as f64;
    let (ma, mb) = (a.iter().sum::<f64>() / n, b.iter().sum::<f64>() / n);
    let va = a.iter().map(|x| (x - ma).powi(2)).sum::<f64>() / (n - 1.0);
    let vb = b.iter().map(|x| (x - mb).powi(2)).sum::<f64>() / (n - 1.0);
    let c = a.iter().zip(b).map(|(x, y)| (x - ma) * (y - mb)).sum::<f64>() / (n - 1.0);
    (va, vb, c)
}

/// BLUE weight of the first estimator for two correlated estimators: (vb - c) / (va + vb - 2c), clipped to [0, 1].
pub fn blue(va: f64, vb: f64, c: f64) -> f64 {
    let d = va + vb - 2.0 * c;
    if d <= 1e-12 {
        0.5
    } else {
        ((vb - c) / d).clamp(0.0, 1.0)
    }
}

impl Models {
    fn hs_one(&self, rows: &Rows, sel: &[usize], range: Option<(f64, f64)>) -> f64 {
        hstw::fit(rows, &self.tmpl, sel, range).map_or(f64::NAN, |f| f.theta)
    }

    /// m0avg and HSTW (and weighted versions) on the same tokens, no bootstrap: for halves, with the BLUE weights of the full reading.
    pub fn quick(&self, toks: &[&Token], lam: f64, lamw: f64) -> Reading {
        let tw = self.wm.as_ref().map(|w| w.weights(toks));
        let rows = hstw::build_rows(toks, &self.tmpl, None);
        let all: Vec<usize> = (0..rows.spans.len()).collect();
        let m0 = m0avg(toks, &self.norms, None);
        let hs = self.hs_one(&rows, &all, None);
        let (mut m0w, mut hsw) = (f64::NAN, f64::NAN);
        if let Some(tw) = &tw {
            m0w = m0avg(toks, &self.norms, Some(tw)).map_or(f64::NAN, |e| e.log_s);
            let roww = hstw::build_rows(toks, &self.tmpl, Some(tw));
            hsw = self.hs_one(&roww, &all, None);
        }
        let m0v = m0.as_ref().map_or(f64::NAN, |e| e.log_s);
        Reading {
            n_tokens: toks.len(),
            m0: m0v,
            hs,
            m0w,
            hsw,
            lam,
            lamw,
            fuse: lam * m0v + (1.0 - lam) * hs,
            fusew: lamw * m0w + (1.0 - lamw) * hsw,
            ..Reading::default()
        }
    }

    /// Full reading with `boot` token-bootstrap draws (the same draws for every estimator) for the BLUE weights.
    pub fn full(&self, toks: &[&Token], boot: usize, seed: u64) -> Reading {
        let tw = self.wm.as_ref().map(|w| w.weights(toks));
        let rows = hstw::build_rows(toks, &self.tmpl, None);
        let roww = tw.as_ref().map(|w| hstw::build_rows(toks, &self.tmpl, Some(w)));
        let all_tok: Vec<usize> = (0..toks.len()).collect();
        let all_sp = hstw::spans_of(&rows, &all_tok);
        let m0 = m0avg(toks, &self.norms, None);
        let hs = self.hs_one(&rows, &all_sp, None);
        let m0w = tw.as_ref().and_then(|w| m0avg(toks, &self.norms, Some(w)));
        let hsw = roww.as_ref().map_or(f64::NAN, |r| self.hs_one(r, &all_sp, None));
        let (m0v, m0wv) = (
            m0.as_ref().map_or(f64::NAN, |e| e.log_s),
            m0w.as_ref().map_or(f64::NAN, |e| e.log_s),
        );
        let mut rng = Rng(seed);
        let (mut a, mut b, mut aw, mut bw) = (vec![], vec![], vec![], vec![]);
        if m0v.is_finite() && hs.is_finite() {
            for _ in 0..boot {
                let idx: Vec<usize> = (0..toks.len()).map(|_| rng.below(toks.len())).collect();
                let sub: Vec<&Token> = idx.iter().map(|&i| toks[i]).collect();
                let sel = hstw::spans_of(&rows, &idx);
                let r = (hs - 0.12, hs + 0.12);
                let (x, y) = (
                    m0avg(&sub, &self.norms, None).map(|e| e.log_s),
                    hstw::fit(&rows, &self.tmpl, &sel, Some(r)).map(|f| f.theta),
                );
                if let (Some(x), Some(y)) = (x, y) {
                    a.push(x);
                    b.push(y);
                }
                if let (Some(tw), Some(rw)) = (&tw, &roww) {
                    let tws: Vec<f64> = idx.iter().map(|&i| tw[i]).collect();
                    let x = m0avg(&sub, &self.norms, Some(&tws)).map(|e| e.log_s);
                    let y = hstw::fit(rw, &self.tmpl, &sel, Some(r)).map(|f| f.theta);
                    if let (Some(x), Some(y)) = (x, y) {
                        aw.push(x);
                        bw.push(y);
                    }
                }
            }
        }
        let (mut lam, mut sd_m0, mut sd_hs, mut corr) = (0.5, f64::NAN, f64::NAN, f64::NAN);
        if a.len() > 8 {
            let (va, vb, c) = var_cov(&a, &b);
            lam = blue(va, vb, c);
            sd_m0 = va.sqrt();
            sd_hs = vb.sqrt();
            corr = c / (va * vb).sqrt();
        }
        let lamw = if aw.len() > 8 {
            let (va, vb, c) = var_cov(&aw, &bw);
            blue(va, vb, c)
        } else {
            0.5
        };
        Reading {
            n_tokens: toks.len(),
            m0: m0v,
            hs,
            m0w: m0wv,
            hsw,
            lam,
            lamw,
            fuse: lam * m0v + (1.0 - lam) * hs,
            fusew: lamw * m0wv + (1.0 - lamw) * hsw,
            sd_m0,
            sd_hs,
            corr,
            neff_ceil: m0
                .as_ref()
                .map_or(f64::NAN, |e| 1.0 / e.weights.iter().map(|w| w * w).sum::<f64>()),
            ceil: m0.as_ref().map_or(f64::NAN, |e| CEILINGS[e.best]),
            mf: f64::NAN,
        }
    }

    /// [`Models::full`] reduced to what the unweighted fuse reading uses (`m0`, `hs`, `lam`, `sd_m0`, `sd_hs`, `corr`, `fuse`, `neff_ceil`,
    /// `ceil`, `n_tokens`; the token-weighted fields stay NaN or default), with the per-token residuals and the per-frame HSTW costs of
    /// the bootstrap grid computed once instead of per draw. Same draws, same values.
    pub fn full_fuse(&self, toks: &[&Token], boot: usize, seed: u64) -> Reading {
        let rows = hstw::build_rows(toks, &self.tmpl, None);
        let all_tok: Vec<usize> = (0..toks.len()).collect();
        let all_sp = hstw::spans_of(&rows, &all_tok);
        let res = TokenResiduals::new(toks, &self.norms);
        let m0 = res.m0avg(&all_tok);
        let hs = self.hs_one(&rows, &all_sp, None);
        let m0v = m0.as_ref().map_or(f64::NAN, |e| e.log_s);
        let mut rng = Rng(seed);
        let (mut a, mut b) = (vec![], vec![]);
        if m0v.is_finite() && hs.is_finite() {
            let grid = hstw::GridCosts::new(&rows, &self.tmpl, (hs - 0.12, hs + 0.12));
            for _ in 0..boot {
                let idx: Vec<usize> = (0..toks.len()).map(|_| rng.below(toks.len())).collect();
                let sel = hstw::spans_of(&rows, &idx);
                let (x, y) = (res.m0avg(&idx).map(|e| e.log_s), grid.fit(&sel).map(|f| f.theta));
                if let (Some(x), Some(y)) = (x, y) {
                    a.push(x);
                    b.push(y);
                }
            }
        }
        let (mut lam, mut sd_m0, mut sd_hs, mut corr) = (0.5, f64::NAN, f64::NAN, f64::NAN);
        if a.len() > 8 {
            let (va, vb, c) = var_cov(&a, &b);
            lam = blue(va, vb, c);
            sd_m0 = va.sqrt();
            sd_hs = vb.sqrt();
            corr = c / (va * vb).sqrt();
        }
        Reading {
            n_tokens: toks.len(),
            m0: m0v,
            hs,
            m0w: f64::NAN,
            hsw: f64::NAN,
            lam,
            lamw: 0.5,
            fuse: lam * m0v + (1.0 - lam) * hs,
            fusew: f64::NAN,
            sd_m0,
            sd_hs,
            corr,
            neff_ceil: m0
                .as_ref()
                .map_or(f64::NAN, |e| 1.0 / e.weights.iter().map(|w| w * w).sum::<f64>()),
            ceil: m0.as_ref().map_or(f64::NAN, |e| CEILINGS[e.best]),
            mf: f64::NAN,
        }
    }

    /// Multi-frame DAP fallback estimate of a reading (m0avg on the multi-frame formants with their own norms).
    pub fn mf(&self, toks: &[&Token]) -> f64 {
        let Some(nm) = &self.mf_norms else { return f64::NAN };
        let mut sc = DapScratch::default();
        let conv: Vec<Token> = toks.iter().filter_map(|t| mf_token(t, &mut sc)).collect();
        let r: Vec<&Token> = conv.iter().collect();
        m0avg(&r, nm, None).map_or(f64::NAN, |e| e.log_s)
    }
}

pub fn harmonic_scratch() -> HarmonicScratch {
    HarmonicScratch::default()
}

// ---- model files ---------------------------------------------------------------------------------------------------------------

fn arr(v: &[f64]) -> String {
    format!("[{}]", v.iter().map(|x| format!("{x}")).collect::<Vec<_>>().join(","))
}

impl Norms {
    pub fn to_json(&self) -> String {
        let o: Vec<String> = self
            .names
            .iter()
            .zip(&self.mu)
            .map(|(n, m)| format!("{}:{}", crate::json::string(n), arr(m)))
            .collect();
        format!("{{{}}}", o.join(","))
    }
    pub fn from_value(v: &crate::json::Value) -> Option<Norms> {
        let crate::json::Value::Obj(o) = v else { return None };
        let mut n = Norms {
            names: vec![],
            mu: vec![],
        };
        for (k, a) in o {
            let a = a.as_arr()?;
            n.names.push(k.clone());
            n.mu.push([a[0].as_f64()?, a[1].as_f64()?, a[2].as_f64()?]);
        }
        Some(n)
    }
}

impl WeightModel {
    pub fn to_json(&self) -> String {
        format!(
            "{{\"beta\":{},\"mean\":{},\"sd\":{},\"lo\":{},\"hi\":{},\"norm\":{}}}",
            arr(&self.beta),
            arr(&self.mean),
            arr(&self.sd),
            self.lo,
            self.hi,
            self.norm
        )
    }
    pub fn from_value(v: &crate::json::Value) -> Option<WeightModel> {
        let g = |k: &str| -> Option<Vec<f64>> { Some(v.get(k)?.as_arr()?.iter().filter_map(|x| x.as_f64()).collect()) };
        Some(WeightModel {
            beta: g("beta")?,
            mean: g("mean")?,
            sd: g("sd")?,
            lo: v.get("lo")?.as_f64()?,
            hi: v.get("hi")?.as_f64()?,
            norm: v.get("norm")?.as_f64()?,
        })
    }
}

impl Models {
    pub fn to_json(&self) -> String {
        format!(
            "{{\"norms\":{},\"templates\":{},\"weights\":{},\"mf_norms\":{}}}",
            self.norms.to_json(),
            self.tmpl.to_json(),
            self.wm.as_ref().map_or("null".to_string(), |w| w.to_json()),
            self.mf_norms.as_ref().map_or("null".to_string(), |w| w.to_json())
        )
    }
    pub fn from_json(s: &str) -> Result<Models, String> {
        let v = crate::json::parse(s)?;
        let t = v.get("templates").ok_or("templates")?;
        // re-serialise the templates object through its own parser: find it by text
        let _ = t;
        let ts = {
            let i = s.find("\"templates\":").ok_or("templates")? + "\"templates\":".len();
            let mut d = 0;
            let b = s.as_bytes();
            let mut j = i;
            loop {
                match b[j] {
                    b'{' => d += 1,
                    b'}' => {
                        d -= 1;
                        if d == 0 {
                            break;
                        }
                    }
                    _ => {}
                }
                j += 1;
            }
            &s[i..=j]
        };
        Ok(Models {
            norms: Norms::from_value(v.get("norms").ok_or("norms")?).ok_or("norms")?,
            tmpl: Templates::from_json(ts)?,
            wm: v.get("weights").and_then(WeightModel::from_value),
            mf_norms: v.get("mf_norms").and_then(Norms::from_value),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::hstw::tests::token;

    #[test]
    fn weighted_huber_with_equal_weights_is_the_plain_huber() {
        let x: Vec<f64> = (0..41)
            .map(|i| ((i * 37 % 41) as f64 - 20.0) / 7.0 + if i == 5 { 40.0 } else { 0.0 })
            .collect();
        let w = vec![2.0; x.len()];
        assert!((whuber(&x, &w) - huber(&x)).abs() < 1e-6);
    }

    #[test]
    fn blue_weights() {
        assert!((blue(1.0, 1.0, 0.0) - 0.5).abs() < 1e-12);
        assert!((blue(1.0, 3.0, 0.0) - 0.75).abs() < 1e-12);
        assert_eq!(blue(1.0, 1.0, 1.0), 0.5); // identical estimators: any weight
        assert_eq!(blue(1.0, 4.0, 2.0), 1.0); // b adds nothing beyond a: clipped
    }

    #[test]
    fn weight_model_downweights_noisy_covariates() {
        // squared deviation grows with 1/duration: short tokens must get less weight
        let mut toks = vec![];
        let mut y = vec![];
        for i in 0..400 {
            let mut t = token("a", 1.0, &[120.0], 700.0, 1200.0, 0.0, 50.0);
            t.dur = 0.04 + 0.0006 * i as f64;
            y.push(0.01 / (t.dur * 10.0).powi(2) * (1.0 + 0.3 * ((i * 7 % 11) as f64 / 11.0 - 0.5)));
            toks.push(t);
        }
        let refs: Vec<&Token> = toks.iter().collect();
        let wm = WeightModel::fit(&refs, &y, 1e-4).unwrap();
        assert!(wm.weight(&toks[0]) < 0.5 * wm.weight(&toks[399]));
        let mean = wm.weights(&refs).iter().sum::<f64>() / 400.0;
        assert!((mean - 1.0).abs() < 0.05, "{mean}");
    }

    #[test]
    fn multi_frame_dap_finds_the_first_formant_at_high_f0() {
        // two resonances at 700 and 1200 Hz (scale 1), F0 280 Hz drifting across frames: single frames hold only a few harmonics
        let f0s: Vec<f64> = (0..8).map(|i| 250.0 + 8.0 * i as f64).collect();
        let t = token("a", 1.0, &f0s, 700.0, 1200.0, 0.0, 50.0);
        let mut sc = DapScratch::default();
        let f = mf_dap_formants(&t, &mut sc).expect("fit");
        let f1 = f[2][0][0];
        assert!(f1 > 550.0 && f1 < 850.0, "F1 {f1}");
    }
}
