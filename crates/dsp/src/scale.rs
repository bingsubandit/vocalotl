//! Speaker scale model: log F_ijv = log s + log mu_i(v) + e, Huber-pooled over tokens, bootstrap CI over tokens.

/// Median (mean of the two middle values for an even count). Permutes `x` (selection, not a full sort); NaN panics as the sort did.
pub fn median(x: &mut [f64]) -> f64 {
    if x.is_empty() {
        return f64::NAN;
    }
    let n = x.len();
    let cmp = |a: &f64, b: &f64| a.partial_cmp(b).unwrap();
    let (lo, hi, _) = x.select_nth_unstable_by(n / 2, cmp);
    let hi = *hi;
    if n % 2 == 1 {
        hi
    } else {
        let lo = lo.iter().cloned().fold(f64::NEG_INFINITY, f64::max);
        0.5 * (lo + hi)
    }
}

/// numpy-style percentile (linear interpolation), q in 0..=100. Permutes `x`.
pub fn percentile(x: &mut [f64], q: f64) -> f64 {
    if x.is_empty() {
        return f64::NAN;
    }
    let cmp = |a: &f64, b: &f64| a.partial_cmp(b).unwrap();
    let pos = q / 100.0 * (x.len() - 1) as f64;
    let lo = pos.floor() as usize;
    let hi = pos.ceil() as usize;
    let (left, vhi, _) = x.select_nth_unstable_by(hi, cmp);
    let vhi = *vhi;
    let vlo = if lo == hi { vhi } else { left.iter().cloned().fold(f64::NEG_INFINITY, f64::max) };
    vlo + (pos - lo as f64) * (vhi - vlo)
}

/// Huber location estimate exactly as in the spike (k = 1.345, MAD scale, 30 reweighting steps). NaNs are dropped.
pub fn huber(x: &[f64]) -> f64 {
    let x: Vec<f64> = x.iter().cloned().filter(|v| v.is_finite()).collect();
    if x.is_empty() {
        return f64::NAN;
    }
    let k = 1.345;
    let mut dev = x.clone();
    let mut mu = median(&mut dev);
    for _ in 0..30 {
        dev.clear();
        dev.extend(x.iter().map(|v| (v - mu).abs()));
        let sc = 1.4826 * median(&mut dev) + 1e-9;
        let (mut sw, mut swx) = (0.0, 0.0);
        for v in &x {
            let w = (k * sc / (v - mu).abs().max(1e-12)).min(1.0);
            sw += w;
            swx += w * v;
        }
        mu = swx / sw;
    }
    mu
}

/// SplitMix64: tiny deterministic generator for the bootstrap.
pub struct Rng(pub u64);

impl Rng {
    pub fn next_u64(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    pub fn below(&mut self, n: usize) -> usize {
        (self.next_u64() % n as u64) as usize
    }
}

#[derive(Clone, Debug)]
pub struct ScaleFit {
    /// Speaker scale s (multiplicative; 1 = the norm speaker).
    pub s: f64,
    /// 95% percentile bootstrap interval over tokens (NaN when `n_boot` is 0).
    pub ci_lo: f64,
    pub ci_hi: f64,
    pub n_tokens: usize,
    pub n_values: usize,
}

/// `d[t]` holds the residuals log F - log mu of token t (all frames and formants; NaN = missing).
pub fn fit_scale(d: &[Vec<f64>], n_boot: usize, seed: u64) -> ScaleFit {
    let all: Vec<f64> = d.iter().flatten().cloned().collect();
    let s = huber(&all).exp();
    let (mut lo, mut hi) = (f64::NAN, f64::NAN);
    if n_boot > 0 && !d.is_empty() {
        let mut rng = Rng(seed);
        let mut vals = Vec::with_capacity(n_boot);
        let mut buf = Vec::with_capacity(all.len());
        for _ in 0..n_boot {
            buf.clear();
            for _ in 0..d.len() {
                buf.extend_from_slice(&d[rng.below(d.len())]);
            }
            let h = huber(&buf);
            if h.is_finite() {
                vals.push(h.exp());
            }
        }
        lo = percentile(&mut vals, 2.5);
        hi = percentile(&mut vals, 97.5);
    }
    ScaleFit {
        s,
        ci_lo: lo,
        ci_hi: hi,
        n_tokens: d.len(),
        n_values: all.iter().filter(|v| v.is_finite()).count(),
    }
}
