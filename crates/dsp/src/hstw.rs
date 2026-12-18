//! HSTW: harmonic sliding-template warp (M3b). Maximum-likelihood speaker scale from the harmonic amplitudes of every aligned vowel
//! frame, against per-vowel log-frequency envelope templates. No ceiling and no formant peak is picked.
//!
//! Model (frame t, harmonic h at frequency f = h F0_t, u = ln f, x = u - ln 1000):
//!   y_th = g_t + b_t x + T_v(u - theta) + e_th,     theta = ln s,
//! with y the harmonic amplitude in dB, `g_t` (gain) and `b_t` (tilt) free per frame (closed form), T_v the template of vowel v,
//! e Student-t (nu = 4, scale from the harmonic's own variance). The variance of a harmonic is the template misfit `sigma_t^2` plus
//! the amplitude variance of a sinusoid in noise, `K / rho` with rho the harmonic-to-valley power ratio and K = 2 (10 log10 e)^2
//! (dB power error of a sinusoid of SNR rho: relative power error 2 Re(n)/A has variance 2/rho). A harmonic with rho < 1 (peak not above the
//! noise between harmonics: the peak says nothing about the sinusoid) has weight 0: this masks the harmonics outside a phone or
//! codec band without a band parameter. Inference follows Lee and Rose 1998 (maximum-likelihood warp), Nearey and Assmann 2007 and
//! Turner et al. 2009 (probabilistic sliding template), El-Jaroudi and Makhoul 1991 (harmonic-sampled fitting).
//!
//! Templates are cubic B-splines on a uniform log-frequency grid, fitted by penalised alternating least squares ([`train`]). They are
//! defined up to the frame nuisance (constant and slope), which is projected out; the gauge of `theta` is the training mean.

use crate::fft::Fft;
use crate::json::{num, parse, string, Value};
use crate::lpc::hanning;
use crate::tokens::Token;

/// Reference frequency of the tilt term.
pub fn u0() -> f64 {
    1000.0f64.ln()
}
/// Highest harmonic frequency used (Hz).
pub const FMAX_HZ: f64 = 5000.0;
/// Variance (dB^2) of the dB power of a sinusoid at SNR rho is K / rho, K = 2 (10 log10 e)^2 = 37.7 (relative power error 2 Re(n)/A, variance 2/rho).
pub const K_SNR: f64 = 4.342944819032518 * 4.342944819032518 * 2.0;
const NU: f64 = 4.0;
pub const THETA_RANGE: f64 = 0.5;
pub(crate) const GRID_STEP: f64 = 0.02;

/// One frame of harmonic amplitudes: refined F0 and dB amplitude and SNR (dB, peak over the mean power between harmonics) of h = 1, 2, ...
#[derive(Clone, Debug)]
pub struct HFrame {
    pub f0: f32,
    pub db: Vec<f32>,
    pub snr: Vec<f32>,
}

#[derive(Default)]
pub struct HarmonicScratch {
    ffts: Vec<(usize, Fft)>,
    power: Vec<f64>,
}

fn peak(db: &[f64], df: f64, lo: f64, hi: f64) -> Option<(f64, f64)> {
    let a = (lo / df).ceil().max(1.0) as usize;
    let b = ((hi / df).floor() as usize).min(db.len() - 2);
    if a > b {
        return None;
    }
    let mut best = a;
    for i in a..=b {
        if db[i] > db[best] {
            best = i;
        }
    }
    let (p, q, r) = (db[best - 1], db[best], db[best + 1]);
    let den = p - 2.0 * q + r;
    if den >= 0.0 {
        return Some((q, best as f64 * df));
    }
    let d = (0.5 * (p - r) / den).clamp(-0.5, 0.5);
    Some((q - 0.25 * (p - r) * d, (best as f64 + d) * df))
}

/// Mean power (linear) of the bins in [lo, hi] Hz.
fn mean_power(power: &[f64], df: f64, lo: f64, hi: f64) -> f64 {
    let a = (lo / df).ceil().max(0.0) as usize;
    let b = ((hi / df).floor() as usize).min(power.len() - 1);
    if a > b {
        return f64::NAN;
    }
    power[a..=b].iter().sum::<f64>() / (b - a + 1) as f64
}

/// Harmonic amplitudes of the frame centred on sample `centre`: Hann window of at least 25 ms and three periods, 4x zero padding, per
/// harmonic the highest bin within 0.1 F0 of h F0 (parabolic interpolation), F0 refined by least squares on the first six peaks.
pub fn harmonic_frame(x: &[f64], fs: u32, centre: usize, f0: f64, ws: &mut HarmonicScratch) -> Option<HFrame> {
    if !(f0 > 40.0) {
        return None;
    }
    let fsf = fs as f64;
    let len = ((0.025 * fsf) as usize).max((3.0 * fsf / f0).ceil() as usize);
    if len > x.len() {
        return None;
    }
    let start = centre.saturating_sub(len / 2).min(x.len() - len);
    let win = hanning(len);
    let seg: Vec<f64> = x[start..start + len].iter().zip(&win).map(|(v, w)| v * w).collect();
    let n = (4 * len).next_power_of_two();
    let df = fsf / n as f64;
    if !ws.ffts.iter().any(|(m, _)| *m == n) {
        ws.ffts.push((n, Fft::new(n)));
    }
    let fft = &ws.ffts.iter().find(|(m, _)| *m == n).unwrap().1;
    let mut power = std::mem::take(&mut ws.power);
    fft.power(&seg, &mut power);
    let db: Vec<f64> = power.iter().map(|p| 10.0 * (p + 1e-20).log10()).collect();
    let band = 0.1 * f0;
    let (mut sh2, mut shf) = (0.0, 0.0);
    for h in 1..=6 {
        if let Some((_, f)) = peak(&db, df, h as f64 * f0 - band, h as f64 * f0 + band) {
            sh2 += (h * h) as f64;
            shf += h as f64 * f;
        }
    }
    let f0r = if sh2 > 0.0 && (shf / sh2 / f0 - 1.0).abs() < 0.05 {
        shf / sh2
    } else {
        f0
    };
    let fmax = FMAX_HZ.min(0.45 * fsf);
    let (mut dbs, mut snr) = (Vec::new(), Vec::new());
    let mut h = 1;
    while (h as f64 + 0.5) * f0r <= fmax {
        let c = h as f64 * f0r;
        let Some((a, _)) = peak(&db, df, c - band, c + band) else {
            break;
        };
        let v1 = mean_power(&power, df, c - 0.7 * f0r, c - 0.3 * f0r);
        let v2 = mean_power(&power, df, c + 0.3 * f0r, c + 0.7 * f0r);
        let v = match (v1.is_finite(), v2.is_finite()) {
            (true, true) => 0.5 * (v1 + v2),
            (true, false) => v1,
            (false, true) => v2,
            _ => f64::NAN,
        };
        let s = if v > 0.0 { a - 10.0 * (v + 1e-20).log10() } else { 0.0 };
        dbs.push(a as f32);
        snr.push(s as f32);
        h += 1;
    }
    ws.power = power;
    if dbs.len() < 6 {
        return None;
    }
    Some(HFrame {
        f0: f0r as f32,
        db: dbs,
        snr,
    })
}

// ---- templates ---------------------------------------------------------------------------------------------------------

#[derive(Clone, Debug)]
pub struct Templates {
    pub lo: f64,
    pub dx: f64,
    pub nc: usize,
    pub names: Vec<String>,
    pub coef: Vec<Vec<f64>>,
    /// Template misfit sd (dB).
    pub sigma_t: f64,
}

impl Templates {
    pub fn new(names: Vec<String>) -> Templates {
        let (lo, hi, dx) = (
            60.0f64.ln() - THETA_RANGE - 0.1,
            6000.0f64.ln() + THETA_RANGE + 0.1,
            0.15,
        );
        let nc = ((hi - lo) / dx).ceil() as usize + 3;
        let n = names.len();
        Templates {
            lo,
            dx,
            nc,
            names,
            coef: vec![vec![0.0; nc]; n],
            sigma_t: 6.0,
        }
    }

    pub fn index(&self, label: &str) -> Option<usize> {
        self.names.iter().position(|n| n == label)
    }

    /// First coefficient index and the four cubic B-spline weights at v = ln f - theta (flat outside the domain).
    #[inline]
    pub fn basis(&self, v: f64) -> (usize, [f64; 4]) {
        let x = ((v - self.lo) / self.dx).clamp(0.0, (self.nc - 3) as f64 - 1e-9);
        let i = x.floor() as usize;
        let t = x - i as f64;
        let t2 = t * t;
        let t3 = t2 * t;
        (
            i,
            [
                (1.0 - t).powi(3) / 6.0,
                (3.0 * t3 - 6.0 * t2 + 4.0) / 6.0,
                (-3.0 * t3 + 3.0 * t2 + 3.0 * t + 1.0) / 6.0,
                t3 / 6.0,
            ],
        )
    }

    #[inline]
    pub fn eval(&self, vi: usize, v: f64) -> f64 {
        let (i, b) = self.basis(v);
        let c = &self.coef[vi];
        c[i] * b[0] + c[i + 1] * b[1] + c[i + 2] * b[2] + c[i + 3] * b[3]
    }

    pub fn to_json(&self) -> String {
        let co: Vec<String> = self
            .coef
            .iter()
            .zip(&self.names)
            .map(|(c, n)| {
                format!(
                    "{}:[{}]",
                    string(n),
                    c.iter().map(|v| format!("{v:.5}")).collect::<Vec<_>>().join(",")
                )
            })
            .collect();
        format!(
            "{{\"lo\":{},\"dx\":{},\"nc\":{},\"sigma_t\":{},\"templates\":{{{}}}}}",
            num(self.lo),
            num(self.dx),
            self.nc,
            num(self.sigma_t),
            co.join(",")
        )
    }

    pub fn from_json(s: &str) -> Result<Templates, String> {
        let v = parse(s)?;
        let f = |k: &str| v.get(k).and_then(Value::as_f64).ok_or(format!("missing {k}"));
        let (mut names, mut coef) = (vec![], vec![]);
        if let Some(Value::Obj(o)) = v.get("templates") {
            for (k, a) in o {
                names.push(k.clone());
                coef.push(
                    a.as_arr()
                        .ok_or("template array")?
                        .iter()
                        .map(|x| x.as_f64().unwrap_or(0.0))
                        .collect(),
                );
            }
        }
        Ok(Templates {
            lo: f("lo")?,
            dx: f("dx")?,
            nc: f("nc")? as usize,
            names,
            coef,
            sigma_t: f("sigma_t")?,
        })
    }
}

// ---- frame rows ----------------------------------------------------------------------------------------------------------

/// Flattened harmonic observations of a set of tokens.
#[derive(Default, Clone)]
pub struct Rows {
    pub u: Vec<f64>,
    pub y: Vec<f64>,
    /// 1 / variance of the observation (dB^-2), including the token weight; 0 = masked.
    pub w: Vec<f64>,
    /// (start, end, vowel index, token index in the input slice) of each frame.
    pub spans: Vec<(usize, usize, usize, usize)>,
    /// Spans of each token.
    pub tok_spans: Vec<Vec<usize>>,
}

/// Token weight `tw[i]` (1 if None) multiplies the precision of every harmonic of token i. Tokens whose vowel has no template are skipped.
pub fn build_rows(tokens: &[&Token], tmpl: &Templates, tw: Option<&[f64]>) -> Rows {
    let mut r = Rows {
        tok_spans: vec![vec![]; tokens.len()],
        ..Rows::default()
    };
    let s2 = tmpl.sigma_t * tmpl.sigma_t;
    for (ti, t) in tokens.iter().enumerate() {
        let Some(vi) = tmpl.index(&t.label) else { continue };
        let tws = tw.map_or(1.0, |w| w[ti]);
        for f in &t.frames {
            let a = r.u.len();
            for h in 0..f.db.len() {
                let rho = 10f64.powf(f.snr[h] as f64 / 10.0);
                r.u.push(((h + 1) as f64 * f.f0 as f64).ln());
                r.y.push(f.db[h] as f64);
                r.w.push(if rho >= 1.0 { tws / (s2 + K_SNR / rho) } else { 0.0 });
            }
            r.tok_spans[ti].push(r.spans.len());
            r.spans.push((a, r.u.len(), vi, ti));
        }
    }
    r
}

/// Weighted LS of z on [1, x] with weights `w`; returns (g, b). Falls back to the weighted mean if x has no spread.
#[inline]
fn wls2(x: &[f64], z: &[f64], w: &[f64]) -> (f64, f64) {
    let (mut s0, mut s1, mut s2, mut t0, mut t1) = (0.0, 0.0, 0.0, 0.0, 0.0);
    for i in 0..x.len() {
        s0 += w[i];
        s1 += w[i] * x[i];
        s2 += w[i] * x[i] * x[i];
        t0 += w[i] * z[i];
        t1 += w[i] * x[i] * z[i];
    }
    if s0 <= 0.0 {
        return (0.0, 0.0);
    }
    let det = s0 * s2 - s1 * s1;
    if det.abs() < 1e-12 * s0 * s2.max(1e-12) {
        return (t0 / s0, 0.0);
    }
    ((s2 * t0 - s1 * t1) / det, (s0 * t1 - s1 * t0) / det)
}

/// Negative log-likelihood (nats, up to constants) of one frame at theta, gain and tilt profiled out with two Student-t IRLS passes.
pub(crate) fn frame_cost(r: &Rows, sp: (usize, usize, usize, usize), tm: &Templates, theta: f64, buf: &mut Vec<f64>) -> f64 {
    let (a, b, vi, _) = sp;
    let n = b - a;
    let u0 = u0();
    buf.clear();
    buf.resize(4 * n, 0.0);
    let (x, rest) = buf.split_at_mut(n);
    let (z, rest) = rest.split_at_mut(n);
    let (w0, rw) = rest.split_at_mut(n);
    let mut neff = 0.0;
    for i in 0..n {
        let u = r.u[a + i];
        x[i] = u - u0;
        z[i] = r.y[a + i] - tm.eval(vi, u - theta);
        w0[i] = r.w[a + i];
        rw[i] = w0[i];
        if w0[i] > 0.0 {
            neff += 1.0;
        }
    }
    if neff < 5.0 {
        return 0.0;
    }
    let (mut g, mut bb) = wls2(x, z, rw);
    for _ in 0..2 {
        for i in 0..n {
            let e = z[i] - g - bb * x[i];
            rw[i] = w0[i] * (NU + 1.0) / (NU + w0[i] * e * e);
        }
        let q = wls2(x, z, rw);
        g = q.0;
        bb = q.1;
    }
    let mut c = 0.0;
    for i in 0..n {
        if w0[i] > 0.0 {
            let e = z[i] - g - bb * x[i];
            c += 0.5 * (NU + 1.0) * (1.0 + w0[i] * e * e / NU).ln();
        }
    }
    c
}

#[derive(Clone, Copy, Debug)]
pub struct HstwFit {
    /// ln s relative to the training gauge.
    pub theta: f64,
    /// 1 / J'' (nats), a lower bound of the variance (frames overlap and harmonics are correlated).
    pub curv_var: f64,
    pub cost: f64,
    pub n_frames: usize,
}

/// Total cost over the selected spans (with repeats) at theta.
pub fn cost_at(r: &Rows, tm: &Templates, sel: &[usize], theta: f64, buf: &mut Vec<f64>) -> f64 {
    sel.iter().map(|&i| frame_cost(r, r.spans[i], tm, theta, buf)).sum()
}

/// Minimise over theta: grid of 0.02 over `range` (default +-0.5), then a parabola through the best grid point and its neighbours.
pub fn fit(r: &Rows, tm: &Templates, sel: &[usize], range: Option<(f64, f64)>) -> Option<HstwFit> {
    if sel.is_empty() {
        return None;
    }
    let (lo, hi) = range.unwrap_or((-THETA_RANGE, THETA_RANGE));
    let n = ((hi - lo) / GRID_STEP).round() as usize;
    let mut buf = Vec::new();
    let c: Vec<f64> = (0..=n)
        .map(|k| cost_at(r, tm, sel, lo + k as f64 * GRID_STEP, &mut buf))
        .collect();
    Some(fit_from_costs(lo, &c, sel.len()))
}

/// The grid search of [`fit`] on the costs `c[k]` at theta `lo + k * GRID_STEP`.
pub(crate) fn fit_from_costs(lo: f64, c: &[f64], n_sel: usize) -> HstwFit {
    let mut best = 0;
    for k in 0..c.len() {
        if c[k] < c[best] {
            best = k;
        }
    }
    let (k0, k1) = (best.saturating_sub(1), (best + 1).min(c.len() - 1));
    let th = lo + best as f64 * GRID_STEP;
    if k1 - k0 < 2 {
        return HstwFit {
            theta: th,
            curv_var: f64::NAN,
            cost: c[best],
            n_frames: n_sel,
        };
    }
    let (p, q, s) = (c[k0], c[best], c[k1]);
    let den = p - 2.0 * q + s;
    let (d, cv) = if den > 1e-12 {
        (0.5 * (p - s) / den, GRID_STEP * GRID_STEP / den)
    } else {
        (0.0, f64::NAN)
    };
    HstwFit {
        theta: th + d.clamp(-1.0, 1.0) * GRID_STEP,
        curv_var: cv,
        cost: q,
        n_frames: n_sel,
    }
}

/// Cost of every frame of `Rows` on the theta grid of one `range`, computed once, for many fits over the same grid with different frame
/// selections (the token bootstrap: every draw fits on the same grid, and a frame's cost at a theta does not depend on the draw).
/// `fit` gives exactly what [`fit`] gives for the same rows, selection and range: the same per-frame costs summed in the same order.
pub struct GridCosts {
    lo: f64,
    /// `tab[k][i]`: cost of span `i` at theta `lo + k * GRID_STEP`.
    tab: Vec<Vec<f64>>,
}

impl GridCosts {
    pub fn new(r: &Rows, tm: &Templates, range: (f64, f64)) -> GridCosts {
        let (lo, hi) = range;
        let n = ((hi - lo) / GRID_STEP).round() as usize;
        let mut buf = Vec::new();
        let tab = (0..=n)
            .map(|k| {
                let th = lo + k as f64 * GRID_STEP;
                r.spans.iter().map(|&sp| frame_cost(r, sp, tm, th, &mut buf)).collect()
            })
            .collect();
        GridCosts { lo, tab }
    }

    pub fn fit(&self, sel: &[usize]) -> Option<HstwFit> {
        if sel.is_empty() {
            return None;
        }
        let c: Vec<f64> = self.tab.iter().map(|t| sel.iter().map(|&i| t[i]).sum()).collect();
        Some(fit_from_costs(self.lo, &c, sel.len()))
    }
}

/// theta of all frames of the given tokens (all of `r`'s spans of tokens in `tok_sel`).
pub fn spans_of(r: &Rows, tok_sel: &[usize]) -> Vec<usize> {
    tok_sel.iter().flat_map(|&t| r.tok_spans[t].iter().cloned()).collect()
}

// ---- training ------------------------------------------------------------------------------------------------------------

/// One speaker (or reading) of the training set: its known or current theta and the tokens (indices into the token slice).
pub struct TrainUnit {
    pub theta: f64,
    pub tokens: Vec<usize>,
}

fn cholesky_solve(a: &mut [f64], b: &mut [f64], n: usize) -> bool {
    for i in 0..n {
        for j in 0..=i {
            let mut s = a[i * n + j];
            for k in 0..j {
                s -= a[i * n + k] * a[j * n + k];
            }
            if i == j {
                if s <= 1e-12 {
                    return false;
                }
                a[i * n + i] = s.sqrt();
            } else {
                a[i * n + j] = s / a[j * n + j];
            }
        }
    }
    for i in 0..n {
        let mut s = b[i];
        for k in 0..i {
            s -= a[i * n + k] * b[k];
        }
        b[i] = s / a[i * n + i];
    }
    for i in (0..n).rev() {
        let mut s = b[i];
        for k in i + 1..n {
            s -= a[k * n + i] * b[k];
        }
        b[i] = s / a[i * n + i];
    }
    true
}

/// Fit the templates of `names` on the training units: alternating least squares between the frame nuisance (gain, tilt) and the
/// template coefficients, second-difference penalty `lambda` (relative to the mean diagonal of the normal equations), `iters` rounds,
/// Student-t weights, constant and slope of each template projected out. `sigma_t` is re-estimated at the end.
pub fn train(
    tokens: &[&Token],
    units: &[TrainUnit],
    names: Vec<String>,
    tw: Option<&[f64]>,
    lambda: f64,
    iters: usize,
) -> Templates {
    let mut tm = Templates::new(names);
    let nc = tm.nc;
    let nv = tm.names.len();
    let all: Vec<usize> = (0..tokens.len()).collect();
    let _ = all;
    let u0 = u0();
    let mut theta_of_tok = vec![0.0; tokens.len()];
    let mut in_train = vec![false; tokens.len()];
    for un in units {
        for &t in &un.tokens {
            theta_of_tok[t] = un.theta;
            in_train[t] = true;
        }
    }
    let sel_tok: Vec<usize> = (0..tokens.len()).filter(|&t| in_train[t]).collect();
    for round in 0..iters {
        let rows = build_rows(tokens, &tm, tw);
        let mut a = vec![vec![0.0; nc * nc]; nv];
        let mut rhs = vec![vec![0.0; nc]; nv];
        for &ti in &sel_tok {
            for &si in &rows.tok_spans[ti] {
                let (s0, s1, vi, _) = rows.spans[si];
                let th = theta_of_tok[ti];
                let n = s1 - s0;
                let x: Vec<f64> = (s0..s1).map(|i| rows.u[i] - u0).collect();
                let z: Vec<f64> = (s0..s1).map(|i| rows.y[i] - tm.eval(vi, rows.u[i] - th)).collect();
                let w0: Vec<f64> = rows.w[s0..s1].to_vec();
                if w0.iter().filter(|&&v| v > 0.0).count() < 5 {
                    continue;
                }
                let (mut g, mut b) = wls2(&x, &z, &w0);
                let mut rw = w0.clone();
                for _ in 0..2 {
                    for i in 0..n {
                        let e = z[i] - g - b * x[i];
                        rw[i] = w0[i] * (NU + 1.0) / (NU + w0[i] * e * e);
                    }
                    let q = wls2(&x, &z, &rw);
                    g = q.0;
                    b = q.1;
                }
                for i in 0..n {
                    if rw[i] <= 0.0 {
                        continue;
                    }
                    // regress the part of y not explained by gain and tilt on the template basis
                    let target = rows.y[s0 + i] - g - b * x[i];
                    let (i0, bs) = tm.basis(rows.u[s0 + i] - th);
                    for p in 0..4 {
                        rhs[vi][i0 + p] += rw[i] * bs[p] * target;
                        for q in 0..4 {
                            a[vi][(i0 + p) * nc + i0 + q] += rw[i] * bs[p] * bs[q];
                        }
                    }
                }
            }
        }
        for vi in 0..nv {
            let tr: f64 = (0..nc).map(|k| a[vi][k * nc + k]).sum::<f64>() / nc as f64;
            if tr <= 0.0 {
                continue;
            }
            let mut m = a[vi].clone();
            // second-difference penalty and a tiny ridge
            for k in 1..nc - 1 {
                let l = lambda * tr;
                m[(k - 1) * nc + k - 1] += l;
                m[k * nc + k] += 4.0 * l;
                m[(k + 1) * nc + k + 1] += l;
                m[(k - 1) * nc + k] -= 2.0 * l;
                m[k * nc + k - 1] -= 2.0 * l;
                m[k * nc + k + 1] -= 2.0 * l;
                m[(k + 1) * nc + k] -= 2.0 * l;
                m[(k - 1) * nc + k + 1] += l;
                m[(k + 1) * nc + k - 1] += l;
            }
            for k in 0..nc {
                m[k * nc + k] += 1e-6 * tr;
            }
            let mut b = rhs[vi].clone();
            if cholesky_solve(&mut m, &mut b, nc) {
                tm.coef[vi] = b;
            }
        }
        // project constant and slope out of each template, weighted by the data density of its vowel
        let rows = build_rows(tokens, &tm, tw);
        let mut mom = vec![[0.0f64; 5]; nv]; // s0 s1 s2 t0 t1
        for &ti in &sel_tok {
            for &si in &rows.tok_spans[ti] {
                let (s0, s1, vi, _) = rows.spans[si];
                for i in s0..s1 {
                    if rows.w[i] <= 0.0 {
                        continue;
                    }
                    let v = rows.u[i] - theta_of_tok[ti] - u0;
                    let t = tm.eval(vi, v + u0);
                    let m = &mut mom[vi];
                    m[0] += rows.w[i];
                    m[1] += rows.w[i] * v;
                    m[2] += rows.w[i] * v * v;
                    m[3] += rows.w[i] * t;
                    m[4] += rows.w[i] * v * t;
                }
            }
        }
        for vi in 0..nv {
            let m = mom[vi];
            let det = m[0] * m[2] - m[1] * m[1];
            if m[0] <= 0.0 || det.abs() < 1e-9 {
                continue;
            }
            let (c0, c1) = ((m[2] * m[3] - m[1] * m[4]) / det, (m[0] * m[4] - m[1] * m[3]) / det);
            // linear function c0 + c1 (v - u0) on the spline grid: Greville abscissa of coefficient k is x = k - 1, v = lo + x dx
            for k in 0..nc {
                let v = tm.lo + (k as f64 - 1.0) * tm.dx;
                tm.coef[vi][k] -= c0 + c1 * (v - u0);
            }
        }
        if round + 1 == iters {
            // sigma_t: robust spread of the standardised residuals minus the noise part
            let rows = build_rows(tokens, &tm, tw);
            let mut ex: Vec<f64> = Vec::new();
            for &ti in &sel_tok {
                for &si in &rows.tok_spans[ti] {
                    let (s0, s1, vi, _) = rows.spans[si];
                    let th = theta_of_tok[ti];
                    let x: Vec<f64> = (s0..s1).map(|i| rows.u[i] - u0).collect();
                    let z: Vec<f64> = (s0..s1).map(|i| rows.y[i] - tm.eval(vi, rows.u[i] - th)).collect();
                    let w0: Vec<f64> = rows.w[s0..s1].to_vec();
                    if w0.iter().filter(|&&v| v > 0.0).count() < 5 {
                        continue;
                    }
                    let (g, b) = wls2(&x, &z, &w0);
                    for i in 0..s1 - s0 {
                        if w0[i] > 0.0 {
                            let e = z[i] - g - b * x[i];
                            let tws = tw.map_or(1.0, |w| w[ti]);
                            let var_noise = 1.0 / w0[i] * tws - tm.sigma_t * tm.sigma_t; // = K / rho
                            ex.push(e * e - var_noise.max(0.0));
                        }
                    }
                }
            }
            if !ex.is_empty() {
                let m = crate::scale::median(&mut ex);
                tm.sigma_t = (m / 0.4549).max(1.0).sqrt();
            }
        }
    }
    tm
}

// ---- tests --------------------------------------------------------------------------------------------------------------------

#[cfg(test)]
pub mod tests {
    use super::*;

    /// A synthetic "speaker": harmonic frames whose amplitudes follow a vowel envelope with two resonances scaled by s.
    pub fn env_db(f: f64, s: f64, f1: f64, f2: f64) -> f64 {
        let r = |f: f64, fc: f64, bw: f64| {
            -10.0
                * (((f * f - fc * fc).powi(2) + (bw * f).powi(2)) / (fc * fc * (fc * fc + bw * bw)))
                    .max(1e-9)
                    .log10()
                * 2.0
                / 2.0
        };
        r(f, f1 * s, 80.0 * s) + r(f, f2 * s, 120.0 * s)
    }

    pub fn token(label: &str, s: f64, f0s: &[f64], f1: f64, f2: f64, tilt: f64, gain: f64) -> Token {
        let frames = f0s
            .iter()
            .map(|&f0| {
                let n = (4800.0 / f0).floor() as usize;
                let db: Vec<f32> = (1..=n)
                    .map(|h| (gain + tilt * (h as f64 * f0 / 1000.0).ln() + env_db(h as f64 * f0, s, f1, f2)) as f32)
                    .collect();
                HFrame {
                    f0: f0 as f32,
                    db: db.clone(),
                    snr: vec![30.0; db.len()],
                }
            })
            .collect();
        Token {
            label: label.into(),
            start: 0.0,
            dur: 0.1,
            stress: 1,
            conf: 1.0,
            prev: 0,
            next: 0,
            utt: 0,
            sess: 0,
            half: 0,
            f0: f0s[0] as f32,
            formants: vec![],
            frames,
        }
    }

    const VOW: [(&str, f64, f64); 4] = [
        ("a", 700.0, 1200.0),
        ("i", 300.0, 2300.0),
        ("u", 320.0, 800.0),
        ("e", 450.0, 1900.0),
    ];

    fn speaker(s: f64, f0c: f64, k: usize) -> Vec<Token> {
        let mut out = vec![];
        for rep in 0..k {
            for (j, (l, f1, f2)) in VOW.iter().enumerate() {
                let f0s: Vec<f64> = (0..8)
                    .map(|i| f0c * (1.0 + 0.01 * (i as f64 + rep as f64 + j as f64)))
                    .collect();
                out.push(token(l, s, &f0s, *f1, *f2, -4.0 + rep as f64, 60.0 - 3.0 * rep as f64));
            }
        }
        out
    }

    #[test]
    fn trained_templates_recover_the_scale_of_held_out_speakers() {
        // training: 12 speakers with known scales; held out: speakers at other scales and F0
        let mut toks: Vec<Token> = vec![];
        let mut units = vec![];
        let scales = [0.82, 0.88, 0.93, 0.97, 1.0, 1.03, 1.07, 1.12, 1.18, 0.9, 1.05, 1.0];
        let mean: f64 = scales.iter().map(|s: &f64| s.ln()).sum::<f64>() / scales.len() as f64;
        for (i, &s) in scales.iter().enumerate() {
            let t = speaker(s, 100.0 + 20.0 * (i % 5) as f64, 3);
            let a = toks.len();
            toks.extend(t);
            units.push(TrainUnit {
                theta: s.ln() - mean,
                tokens: (a..toks.len()).collect(),
            });
        }
        let refs: Vec<&Token> = toks.iter().collect();
        let tm = train(
            &refs,
            &units,
            VOW.iter().map(|v| v.0.to_string()).collect(),
            None,
            1e-3,
            4,
        );
        for &(s, f0c) in &[(0.9, 110.0), (1.1, 190.0), (1.0, 260.0), (0.85, 300.0)] {
            let t = speaker(s, f0c, 2);
            let r: Vec<&Token> = t.iter().collect();
            let rows = build_rows(&r, &tm, None);
            let sel: Vec<usize> = (0..rows.spans.len()).collect();
            let f = fit(&rows, &tm, &sel, None).unwrap();
            let want = s.ln() - mean;
            assert!(
                (f.theta - want).abs() < 0.02,
                "s {s} f0 {f0c}: got {} want {want}",
                f.theta
            );
        }
    }

    #[test]
    fn masked_harmonics_do_not_move_the_estimate() {
        let toks = speaker(1.0, 120.0, 3);
        let units = vec![TrainUnit {
            theta: 0.0,
            tokens: (0..toks.len()).collect(),
        }];
        let refs: Vec<&Token> = toks.iter().collect();
        let tm = train(
            &refs,
            &units,
            VOW.iter().map(|v| v.0.to_string()).collect(),
            None,
            1e-3,
            3,
        );
        let mut t = speaker(1.0, 120.0, 1);
        for tk in t.iter_mut() {
            for f in tk.frames.iter_mut() {
                for h in 0..f.db.len() {
                    if (h + 1) as f32 * f.f0 > 3400.0 {
                        f.db[h] = 20.0; // phone band edge: noise floor, SNR 0 dB
                        f.snr[h] = -2.0;
                    }
                }
            }
        }
        let r: Vec<&Token> = t.iter().collect();
        let rows = build_rows(&r, &tm, None);
        let sel: Vec<usize> = (0..rows.spans.len()).collect();
        let f = fit(&rows, &tm, &sel, None).unwrap();
        assert!(f.theta.abs() < 0.03, "{}", f.theta);
    }

    #[test]
    fn harmonic_amplitudes_are_accurate_up_to_high_f0() {
        // sinusoids at h F0 with a two-resonance envelope, F0 gliding 3% over the frame, SNR 30 dB white noise
        let fs = 16000u32;
        for &f0 in &[100.0, 150.0, 200.0, 250.0, 300.0, 350.0, 400.0] {
            let n = 1600;
            let mut ph = 0.0f64;
            let mut x = vec![0.0; n];
            let mut rng = crate::scale::Rng(7);
            let nh = (4800.0 / f0) as usize;
            let amp: Vec<f64> = (1..=nh)
                .map(|h| 10f64.powf(env_db(h as f64 * f0, 1.0, 700.0, 1200.0) / 20.0))
                .collect();
            for i in 0..n {
                let f = f0 * (1.0 + 0.03 * (i as f64 / n as f64 - 0.5));
                ph += 2.0 * std::f64::consts::PI * f / fs as f64;
                let mut v = 0.0;
                for h in 1..=nh {
                    v += amp[h - 1] * (h as f64 * ph).cos();
                }
                x[i] = v + 0.03 * ((rng.next_u64() % 2000) as f64 / 1000.0 - 1.0) * amp[0];
            }
            let mut ws = HarmonicScratch::default();
            let fr = harmonic_frame(&x, fs, n / 2, f0, &mut ws).expect("frame");
            let mut err: Vec<f64> = (0..fr.db.len().min(nh))
                .map(|h| fr.db[h] as f64 - 20.0 * amp[h].log10())
                .collect();
            let m = err.iter().sum::<f64>() / err.len() as f64;
            for e in err.iter_mut() {
                *e = (*e - m).abs();
            }
            let med = crate::scale::median(&mut err.clone());
            let max = err.iter().cloned().fold(0.0, f64::max);
            println!(
                "f0 {f0}: {} harmonics, median |error| {med:.2} dB, max {max:.2} dB",
                err.len()
            );
            assert!(med < 2.5, "f0 {f0}: median {med}");
        }
    }

    #[test]
    fn template_json_round_trip() {
        let mut tm = Templates::new(vec!["a".into()]);
        tm.coef[0][3] = 1.25;
        let b = Templates::from_json(&tm.to_json()).unwrap();
        assert_eq!(b.nc, tm.nc);
        assert!((b.coef[0][3] - 1.25).abs() < 1e-4);
        assert_eq!(b.names, vec!["a".to_string()]);
    }
}
