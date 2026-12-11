//! Linear prediction: autocorrelation, Burg, discrete all-pole (DAP); root solving to formants.
//! All predictors are returned as `a[0..=p]`, `a[0] = 1` (A(z) = sum a_k z^-k), like the Python spike.

use crate::fft::Fft;

/// `numpy.hanning(n)` (symmetric).
pub fn hanning(n: usize) -> Vec<f64> {
    if n == 1 {
        return vec![1.0];
    }
    (0..n)
        .map(|i| 0.5 - 0.5 * (2.0 * std::f64::consts::PI * i as f64 / (n as f64 - 1.0)).cos())
        .collect()
}

/// Levinson-Durbin as in the spike: returns (a, error).
pub fn levinson(r: &[f64], p: usize) -> (Vec<f64>, f64) {
    let mut a = vec![0.0; p + 1];
    a[0] = 1.0;
    let mut e = r[0] + 1e-12;
    let mut tmp = vec![0.0; p + 1];
    for i in 1..=p {
        let mut acc = r[i];
        for j in 1..i {
            acc += a[j] * r[i - j];
        }
        let k = -acc / e;
        tmp[..i].copy_from_slice(&a[..i]);
        for j in 1..i {
            a[j] = tmp[j] + k * tmp[i - j];
        }
        a[i] = k;
        e *= 1.0 - k * k;
    }
    (a, e)
}

/// Autocorrelation LP of a (pre-emphasised) frame: Hann window, order p.
pub fn lp_autocorr(fr: &[f64], p: usize) -> Option<Vec<f64>> {
    if fr.len() < p + 2 {
        return None;
    }
    let w = hanning(fr.len());
    let s: Vec<f64> = fr.iter().zip(&w).map(|(a, b)| a * b).collect();
    let r: Vec<f64> = (0..=p).map(|k| dot(&s[..s.len() - k], &s[k..])).collect();
    Some(levinson(&r, p).0)
}

/// Dot product written so that LLVM auto-vectorises it (simd128 on WASM with `+simd128`).
#[inline]
pub fn dot(a: &[f64], b: &[f64]) -> f64 {
    let n = a.len().min(b.len());
    let mut acc = [0.0f64; 4];
    let chunks = n / 4;
    for c in 0..chunks {
        for l in 0..4 {
            acc[l] += a[c * 4 + l] * b[c * 4 + l];
        }
    }
    let mut s = acc[0] + acc[1] + acc[2] + acc[3];
    for i in chunks * 4..n {
        s += a[i] * b[i];
    }
    s
}

/// Burg's method with the Praat conventions (Gaussian window supplied by the caller).
pub fn lp_burg(x: &[f64], p: usize) -> Option<Vec<f64>> {
    let n = x.len();
    if n < p + 2 {
        return None;
    }
    let mut ef = x.to_vec();
    let mut eb = x.to_vec();
    let mut a = vec![0.0; p + 1];
    a[0] = 1.0;
    let mut tmp = vec![0.0; p + 1];
    for m in 1..=p {
        let mut num = 0.0;
        let mut den = 0.0;
        for i in m..n {
            num += ef[i] * eb[i - 1];
            den += ef[i] * ef[i] + eb[i - 1] * eb[i - 1];
        }
        if den <= 0.0 {
            return None;
        }
        let k = -2.0 * num / den;
        tmp[..m].copy_from_slice(&a[..m]);
        for j in 1..m {
            a[j] = tmp[j] + k * tmp[m - j];
        }
        a[m] = k;
        for i in (m..n).rev() {
            let f = ef[i];
            let b = eb[i - 1];
            ef[i] = f + k * b;
            eb[i] = b + k * f;
        }
    }
    Some(a)
}

/// Praat's Gaussian analysis window (physical length 2 x the nominal window).
pub fn praat_gaussian(n: usize) -> Vec<f64> {
    let edge = (-12.0f64).exp();
    let imid = 0.5 * (n as f64 + 1.0);
    (1..=n)
        .map(|i| {
            let d = i as f64 - imid;
            ((-48.0 * d * d / ((n as f64 + 1.0) * (n as f64 + 1.0))).exp() - edge) / (1.0 - edge)
        })
        .collect()
}

/// Discrete all-pole model (El-Jaroudi and Makhoul 1991): EM-style Itakura-Saito fit to the harmonic peaks.
/// `fft` must have size 1024. Returns None when F0 leaves no harmonic below the Nyquist frequency.
pub fn lp_dap(
    fr: &[f64],
    p: usize,
    f0: f64,
    fs2: f64,
    iters: usize,
    fft: &Fft,
    ws: &mut DapScratch,
) -> Option<Vec<f64>> {
    const NF: usize = 1024;
    const G: usize = 257;
    if !(f0.is_finite() && f0 > 0.0) || fr.len() < 2 {
        return None;
    }
    let w = hanning(fr.len());
    let s: Vec<f64> = fr.iter().zip(&w).map(|(a, b)| a * b).collect();
    let DapScratch { x: xs, tabs } = ws;
    fft.power(&s, xs);
    let df = fs2 / NF as f64;
    let k = ((fs2 / 2.0 - 0.3 * f0) / f0).floor();
    if k < 1.0 {
        return None;
    }
    let k = k as usize;
    let half = ((0.2 * f0 / df) as usize).max(1);
    let hf: Vec<f64> = (1..=k).map(|i| f0 * i as f64).collect();
    let pk: Vec<f64> = hf
        .iter()
        .map(|&f| {
            let i = (f / df).round_ties_even() as usize;
            let lo = i.saturating_sub(half);
            let hi = (i + half + 1).min(xs.len());
            xs[lo.min(hi)..hi].iter().cloned().fold(f64::NEG_INFINITY, f64::max) + 1e-12
        })
        .collect();
    if pk.iter().any(|v| !v.is_finite()) {
        return None;
    }
    let hw: Vec<f64> = hf.iter().map(|&f| 2.0 * std::f64::consts::PI * f / fs2).collect();
    let lp: Vec<f64> = pk.iter().map(|v| v.ln()).collect();
    // initial envelope: log-linear interpolation on the grid (np.interp clamps at both ends)
    let mut pt = vec![0.0; G];
    let mut j = 0;
    for (g, ptv) in pt.iter_mut().enumerate() {
        let x = std::f64::consts::PI * g as f64 / (G - 1) as f64;
        while j + 1 < hw.len() && hw[j + 1] <= x {
            j += 1;
        }
        let v = if x <= hw[0] {
            lp[0]
        } else if x >= hw[hw.len() - 1] {
            lp[lp.len() - 1]
        } else {
            let t = (x - hw[j]) / (hw[j + 1] - hw[j]);
            lp[j] + t * (lp[j + 1] - lp[j])
        };
        *ptv = v.exp();
    }
    let gi: Vec<usize> = hw
        .iter()
        .map(|&h| {
            ((h / std::f64::consts::PI * (G - 1) as f64)
                .round_ties_even()
                .clamp(0.0, (G - 1) as f64)) as usize
        })
        .collect();
    let mut a = vec![0.0; p + 1];
    for _ in 0..iters {
        // r[n] = irfft(Pt, 512)[n]
        let r: Vec<f64> = (0..=p)
            .map(|n| {
                let mut acc = pt[0] + if n % 2 == 0 { pt[G - 1] } else { -pt[G - 1] };
                for kk in 1..G - 1 {
                    acc += 2.0 * pt[kk] * tabs.cos[(kk * n) % 512];
                }
                acc / 512.0
            })
            .collect();
        let (an, e) = levinson(&r, p);
        a = an;
        for kk in 0..G {
            let mut re = 0.0;
            let mut im = 0.0;
            for (m, am) in a.iter().enumerate() {
                re += am * tabs.cos[(kk * m) % 512];
                im -= am * tabs.sin[(kk * m) % 512];
            }
            pt[kk] = e / (re * re + im * im + 1e-20);
        }
        for (g, &pv) in gi.iter().zip(&pk) {
            pt[*g] = pv;
        }
    }
    Some(a)
}

pub struct Tables {
    pub cos: Vec<f64>,
    pub sin: Vec<f64>,
}

pub struct DapScratch {
    pub x: Vec<f64>,
    pub tabs: Tables,
}

impl Default for DapScratch {
    fn default() -> Self {
        let cos = (0..512)
            .map(|k| (2.0 * std::f64::consts::PI * k as f64 / 512.0).cos())
            .collect();
        let sin = (0..512)
            .map(|k| (2.0 * std::f64::consts::PI * k as f64 / 512.0).sin())
            .collect();
        DapScratch {
            x: Vec::new(),
            tabs: Tables { cos, sin },
        }
    }
}

/// Roots of a polynomial given as `a[0] x^n + ... + a[n]` (numpy order) by Aberth-Ehrlich iteration.
pub fn poly_roots(a: &[f64]) -> Vec<(f64, f64)> {
    let mut a = a;
    while a.len() > 1 && a[0] == 0.0 {
        a = &a[1..];
    }
    let mut end = a.len();
    while end > 1 && a[end - 1] == 0.0 {
        end -= 1;
    }
    let zeros = a.len() - end;
    let a = &a[..end];
    let n = a.len() - 1;
    let mut out: Vec<(f64, f64)> = Vec::with_capacity(n + zeros);
    if n >= 1 {
        let c: Vec<f64> = a.iter().map(|v| v / a[0]).collect();
        let bound = 1.0 + c[1..].iter().fold(0.0f64, |m, v| m.max(v.abs()));
        let rad = bound.clamp(0.5, 2.0);
        let mut z: Vec<(f64, f64)> = (0..n)
            .map(|k| {
                let th = 2.0 * std::f64::consts::PI * (k as f64 + 0.25) / n as f64;
                (rad * 0.9 * th.cos(), rad * 0.9 * th.sin())
            })
            .collect();
        let mul = |a: (f64, f64), b: (f64, f64)| (a.0 * b.0 - a.1 * b.1, a.0 * b.1 + a.1 * b.0);
        let div = |a: (f64, f64), b: (f64, f64)| {
            let d = b.0 * b.0 + b.1 * b.1;
            ((a.0 * b.0 + a.1 * b.1) / d, (a.1 * b.0 - a.0 * b.1) / d)
        };
        for _ in 0..200 {
            let mut maxstep = 0.0f64;
            for i in 0..n {
                // Horner for p and p'
                let mut pv = (c[0], 0.0);
                let mut dv = (0.0, 0.0);
                for &ck in &c[1..] {
                    dv = (mul(dv, z[i]).0 + pv.0, mul(dv, z[i]).1 + pv.1);
                    pv = (mul(pv, z[i]).0 + ck, mul(pv, z[i]).1);
                }
                if pv.0 == 0.0 && pv.1 == 0.0 {
                    continue;
                }
                let ratio = div(pv, if dv == (0.0, 0.0) { (1e-300, 0.0) } else { dv });
                let mut s = (0.0, 0.0);
                for j in 0..n {
                    if j != i {
                        let d = (z[i].0 - z[j].0, z[i].1 - z[j].1);
                        let inv = div((1.0, 0.0), if d == (0.0, 0.0) { (1e-300, 0.0) } else { d });
                        s = (s.0 + inv.0, s.1 + inv.1);
                    }
                }
                let denom = (1.0 - mul(ratio, s).0, -mul(ratio, s).1);
                let step = div(ratio, denom);
                z[i] = (z[i].0 - step.0, z[i].1 - step.1);
                maxstep = maxstep.max(step.0.abs().max(step.1.abs()));
            }
            if maxstep < 1e-14 {
                break;
            }
        }
        out.extend(z);
    }
    out.extend(std::iter::repeat_n((0.0, 0.0), zeros));
    out
}

/// Poles of A(z) to the lowest `nform` formant frequencies and bandwidths (Hz), as in the spike.
pub fn poles_to_formants(a: &[f64], fs: f64, nform: usize) -> Option<(Vec<f64>, Vec<f64>)> {
    let roots = poly_roots(a);
    let mut fb: Vec<(f64, f64)> = roots
        .iter()
        .filter(|r| r.1 > 1e-6)
        .map(|r| {
            let f = r.1.atan2(r.0) * fs / (2.0 * std::f64::consts::PI);
            let bw = -(r.0 * r.0 + r.1 * r.1).sqrt().ln() * fs / std::f64::consts::PI;
            (f, bw)
        })
        .filter(|(f, _)| *f > 50.0 && *f < fs / 2.0 - 50.0)
        .collect();
    fb.sort_by(|x, y| x.0.partial_cmp(&y.0).unwrap());
    if fb.len() < nform {
        return None;
    }
    fb.truncate(nform);
    Some((fb.iter().map(|x| x.0).collect(), fb.iter().map(|x| x.1).collect()))
}
