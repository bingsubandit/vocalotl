//! Smoothed cepstral peak prominence (CPPS) with the algorithm and default settings of Praat's
//! `PowerCepstrogram: Get CPPS...` (Praat 6.4, documented in its manual; Hillenbrand et al. 1994 for the idea,
//! Hillenbrand and Houde 1996 for the smoothing). Written from the documented algorithm, not copied.
//!
//! Per frame (window 2 x 3 / pitch floor = 100 ms Gaussian, step 2 ms, on the signal resampled to 2 x 5000 Hz and
//! pre-emphasised from 50 Hz): power cepstrum of the log power spectrum (squared). Then, as Praat does by default:
//! 1. subtract each frame's trend (a line in dB against ln quefrency, "exponential decay", fitted over 1 ms to 50 ms)
//!    and clip at 0 dB;
//! 2. smooth the (power-domain) cepstrogram: moving average over 20 ms in time, then 0.5 ms in quefrency, with Praat's
//!    interpolated-mean weights;
//! 3. in each smoothed frame fit the trend again, take the highest peak in dB between 1/330 and 1/60 s
//!    (parabolic interpolation) and subtract the trend at that quefrency: the frame's CPP;
//! 4. CPPS is the mean of the frame CPPs.
//!
//! Frames are streamed (a ring of 8 trend-subtracted frames), so memory does not grow with the recording.

use crate::fft::Fft;
use crate::resample::resample_to;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum TrendFit {
    /// Praat "Least squares".
    LeastSquares,
    /// Praat "Robust": Theil's incomplete method (n/2 slopes). Fast.
    Robust,
    /// Praat "Robust slow" (its default): Theil's median of all n(n-1)/2 slopes.
    RobustSlow,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum TrendType {
    /// y = a q + b
    Straight,
    /// y = a ln q + b (Praat default)
    ExponentialDecay,
}

/// Praat's `To PowerCepstrogram` and `Get CPPS` arguments. `Default` is the documented defaults.
#[derive(Clone, Copy, Debug)]
pub struct CppsSettings {
    pub pitch_floor: f64,
    pub time_step: f64,
    pub max_frequency: f64,
    pub pre_emphasis_from: f64,
    pub subtract_trend_before_smoothing: bool,
    pub time_averaging: f64,
    pub quefrency_averaging: f64,
    pub peak_pitch_lo: f64,
    pub peak_pitch_hi: f64,
    pub trend_q_lo: f64,
    pub trend_q_hi: f64,
    pub trend_type: TrendType,
    pub fit: TrendFit,
}

impl Default for CppsSettings {
    fn default() -> Self {
        CppsSettings {
            pitch_floor: 60.0,
            time_step: 0.002,
            max_frequency: 5000.0,
            pre_emphasis_from: 50.0,
            subtract_trend_before_smoothing: true,
            time_averaging: 0.02,
            quefrency_averaging: 0.0005,
            peak_pitch_lo: 60.0,
            peak_pitch_hi: 330.0,
            trend_q_lo: 0.001,
            trend_q_hi: 0.05,
            trend_type: TrendType::ExponentialDecay,
            fit: TrendFit::RobustSlow,
        }
    }
}

#[derive(Clone, Debug)]
pub struct Cpps {
    /// Mean of the frame CPPs (dB).
    pub cpps_db: f64,
    /// Frame centres (s) and frame CPPs (dB).
    pub t: Vec<f64>,
    pub cpp_db: Vec<f64>,
}

impl Cpps {
    /// Number of finite frame CPPs whose centre lies in one of the intervals `[a, b)`.
    pub fn count_within(&self, intervals: &[(f64, f64)]) -> usize {
        self.t
            .iter()
            .zip(&self.cpp_db)
            .filter(|(t, c)| c.is_finite() && intervals.iter().any(|&(a, b)| **t >= a && **t < b))
            .count()
    }

    /// Mean CPP over the frames whose centre lies in one of the intervals `[a, b)` (NaN if none).
    pub fn mean_within(&self, intervals: &[(f64, f64)]) -> f64 {
        let (mut s, mut n) = (0.0, 0usize);
        for (t, c) in self.t.iter().zip(&self.cpp_db) {
            if c.is_finite() && intervals.iter().any(|&(a, b)| *t >= a && *t < b) {
                s += c;
                n += 1;
            }
        }
        if n == 0 {
            f64::NAN
        } else {
            s / n as f64
        }
    }
}

fn db(v: f64) -> f64 {
    (v + 1e-30).ln() * (10.0 / std::f64::consts::LN_10)
}

fn median_in_place(v: &mut [f64]) -> f64 {
    let n = v.len();
    let cmp = |a: &f64, b: &f64| a.partial_cmp(b).unwrap();
    let (_, hi, _) = v.select_nth_unstable_by(n / 2, cmp);
    let hi = *hi;
    if n % 2 == 1 {
        hi
    } else {
        let lo = v[..n / 2].iter().cloned().fold(f64::NEG_INFINITY, f64::max);
        0.5 * (lo + hi)
    }
}

/// Line y = m x + b through the points, by the chosen method.
fn fit_line(x: &[f64], y: &[f64], fit: TrendFit, scratch: &mut Vec<f64>) -> (f64, f64) {
    let n = x.len();
    match fit {
        TrendFit::LeastSquares => {
            let nf = n as f64;
            let (sx, sy) = (x.iter().sum::<f64>(), y.iter().sum::<f64>());
            let (mx, my) = (sx / nf, sy / nf);
            let (mut sxx, mut sxy) = (0.0, 0.0);
            for i in 0..n {
                sxx += (x[i] - mx) * (x[i] - mx);
                sxy += (x[i] - mx) * (y[i] - my);
            }
            let m = sxy / sxx;
            (m, my - m * mx)
        }
        TrendFit::Robust | TrendFit::RobustSlow => {
            scratch.clear();
            if fit == TrendFit::Robust {
                let h = n / 2;
                let n2 = h + n % 2;
                for i in 0..h {
                    scratch.push((y[n2 + i] - y[i]) / (x[n2 + i] - x[i]));
                }
            } else {
                for i in 0..n {
                    for j in i + 1..n {
                        scratch.push((y[j] - y[i]) / (x[j] - x[i]));
                    }
                }
            }
            let m = median_in_place(scratch);
            scratch.clear();
            scratch.extend((0..n).map(|i| y[i] - m * x[i]));
            (m, median_in_place(scratch))
        }
    }
}

/// Weights of Praat's interpolated moving average (`Sampled_getMean` over `[k-h, k+h]`, `h` in samples, with the
/// linearly interpolated curve and constant extension by half a sample at the ends) for sample `k` of `n`.
fn mean_weights(k: usize, n: usize, h: f64) -> Vec<(usize, f64)> {
    let lo = (k as f64 - h).max(-0.5);
    let hi = (k as f64 + h).min(n as f64 - 0.5);
    let imin = ((lo - 1e-12).ceil().max(0.0)) as usize;
    let imax = ((hi + 1e-12).floor().min(n as f64 - 1.0)) as usize;
    if imin > imax {
        return vec![(k, 1.0)];
    }
    let mut w = vec![0.0; imax - imin + 3];
    // w[j] belongs to sample imin - 1 + j
    let idx = |i: usize| i + 1 - imin;
    let mut r = (imax - imin + 1) as f64;
    for i in imin..=imax {
        w[idx(i)] += 1.0;
    }
    if lo > -0.5 {
        let mut ph = imin as f64 - lo;
        r -= 0.5;
        w[idx(imin)] -= 0.5;
        if imin >= 1 {
            r += ph;
            w[idx(imin)] += ph * (1.0 - 0.5 * ph);
            w[idx(imin) - 1] += 0.5 * ph * ph;
        } else {
            ph = ph.min(0.5);
            r += ph;
            w[idx(imin)] += ph;
        }
    }
    if hi < n as f64 - 0.5 {
        let mut ph = hi - imax as f64;
        r -= 0.5;
        w[idx(imax)] -= 0.5;
        if imax + 1 < n {
            r += ph;
            w[idx(imax)] += ph * (1.0 - 0.5 * ph);
            w[idx(imax) + 1] += 0.5 * ph * ph;
        } else {
            ph = ph.min(0.5);
            r += ph;
            w[idx(imax)] += ph;
        }
    }
    (0..w.len())
        .filter(|&j| w[j] != 0.0)
        .map(|j| (imin + j - 1, w[j] / r))
        .collect()
}

/// The quefrency smoothing `out[q] = sum over (j, w) of qw[q] of w * col[j]` (in list order, as `Iterator::sum` does), with the bins whose
/// weight list is the middle bin's list shifted (all but a few at the ends) done tap by tap over the whole run of bins, which vectorises.
/// Each output is still the same sequence of multiplications and additions.
struct QuefrencySmoother {
    /// The run of bins `a..b` that share the weights `taps` (offset from the bin, weight).
    run: (usize, usize),
    taps: Vec<(isize, f64)>,
}

impl QuefrencySmoother {
    fn new(qw: &[Vec<(usize, f64)>]) -> QuefrencySmoother {
        let nq = qw.len();
        let mid = nq / 2;
        let taps: Vec<(isize, f64)> = qw[mid].iter().map(|&(j, w)| (j as isize - mid as isize, w)).collect();
        let same = |q: usize| {
            qw[q].len() == taps.len()
                && qw[q].iter().zip(&taps).all(|(&(j, w), &(o, tw))| j as isize - q as isize == o && w.to_bits() == tw.to_bits())
        };
        let (mut a, mut b) = (mid, mid + 1);
        while a > 0 && same(a - 1) {
            a -= 1;
        }
        while b < nq && same(b) {
            b += 1;
        }
        let ok = same(mid) && !taps.is_empty();
        QuefrencySmoother { run: if ok { (a, b) } else { (0, 0) }, taps }
    }

    fn apply(&self, qw: &[Vec<(usize, f64)>], col: &[f64], out: &mut [f64]) {
        let (a, b) = self.run;
        for q in (0..a).chain(b..out.len()) {
            out[q] = qw[q].iter().map(|&(j, w)| w * col[j]).sum();
        }
        if a < b {
            let o = &mut out[a..b];
            let (o0, w0) = self.taps[0];
            let first = &col[(a as isize + o0) as usize..][..b - a];
            // the sum starts from -0.0 (`Iterator::sum`), which the first product replaces exactly
            for (v, &c) in o.iter_mut().zip(first) {
                *v = -0.0 + w0 * c;
            }
            for &(off, w) in &self.taps[1..] {
                let src = &col[(a as isize + off) as usize..][..b - a];
                for (v, &c) in o.iter_mut().zip(src) {
                    *v += w * c;
                }
            }
        }
    }
}

struct Trend<'a> {
    s: &'a CppsSettings,
    /// x coordinate of each quefrency bin for the trend (q or ln q; bin 0 uses half a bin, as Praat does)
    xq: Vec<f64>,
    i0: usize,
    i1: usize,
    xs: Vec<f64>,
    ys: Vec<f64>,
    scratch: Vec<f64>,
}

impl<'a> Trend<'a> {
    fn new(s: &'a CppsSettings, nq: usize, dq: f64) -> Trend<'a> {
        let xq: Vec<f64> = (0..nq)
            .map(|i| {
                let qq = if i == 0 { 0.5 * dq } else { i as f64 * dq };
                if s.trend_type == TrendType::ExponentialDecay {
                    qq.ln()
                } else {
                    qq
                }
            })
            .collect();
        // fit range as Praat: samples with q in [lo, hi]; hi <= lo means the whole axis
        let (mut i0, i1) = if s.trend_q_hi <= s.trend_q_lo {
            (0, nq - 1)
        } else {
            (
                (s.trend_q_lo / dq - 1e-6).ceil().max(0.0) as usize,
                ((s.trend_q_hi / dq + 1e-6).floor() as usize).min(nq - 1),
            )
        };
        if i0 == 0 && s.trend_type == TrendType::ExponentialDecay {
            i0 = 1;
        }
        Trend {
            s,
            xq,
            i0,
            i1,
            xs: Vec::new(),
            ys: Vec::new(),
            scratch: Vec::new(),
        }
    }

    /// Line (m, b) fitted to the dB values over the fit range.
    fn fit(&mut self, d: &[f64]) -> (f64, f64) {
        self.xs.clear();
        self.ys.clear();
        for i in self.i0..=self.i1 {
            self.xs.push(self.xq[i]);
            self.ys.push(d[i]);
        }
        fit_line(&self.xs, &self.ys, self.s.fit, &mut self.scratch)
    }
}

/// CPPS of `x` (any sample rate) with `s`. `None` when the signal is shorter than the analysis window.
pub fn cpps(x: &[f64], fs: u32, s: &CppsSettings) -> Option<Cpps> {
    cpps_within(x, fs, s, None)
}

/// As [`cpps`], but with `keep` only the frames whose centre lies in one of the intervals `[a, b)` (s) are computed and returned
/// (`cpps_db` is their mean). Every returned frame is bit-identical to the one `cpps` gives: the frames of the time smoothing
/// around it are computed too, the frames far from every interval are not (this is what makes it cheaper).
pub fn cpps_within(x: &[f64], fs: u32, s: &CppsSettings, keep: Option<&[(f64, f64)]>) -> Option<Cpps> {
    let f = 2.0 * s.max_frequency;
    let fr = f as u32;
    let mut y = if fs == fr { x.to_vec() } else { resample_to(x, fs, fr) };
    let a = (-2.0 * std::f64::consts::PI * s.pre_emphasis_from / f).exp();
    for i in (1..y.len()).rev() {
        y[i] -= a * y[i - 1];
    }
    let dur = x.len() as f64 / fs as f64;
    let wdur = 2.0 * 3.0 / s.pitch_floor;
    if wdur > dur {
        return None;
    }
    let dt = s.time_step;
    let nfr = ((dur - wdur) / dt).floor() as usize + 1;
    let t1 = 0.5 * dur - 0.5 * nfr as f64 * dt + 0.5 * dt;
    let n = (wdur * f).round() as usize;
    let nfft = n.next_power_of_two().max(2);
    let nq = nfft / 2 + 1;
    let dq = 1.0 / f;
    let fft = Fft::new(nfft);
    let nf = n as f64;
    let edge = (-12.0f64).exp();
    let win: Vec<f64> = (1..=n)
        .map(|i| {
            let d = i as f64 - 0.5 * (nf + 1.0);
            ((-48.0 * d * d / ((nf + 1.0) * (nf + 1.0))).exp() - edge) / (1.0 - edge)
        })
        .collect();

    let mut trend = Trend::new(s, nq, dq);
    let hq = s.quefrency_averaging / dq / 2.0;
    let ht = s.time_averaging / dt / 2.0;
    let smooth_q = s.quefrency_averaging / dq > 1.0;
    let smooth_t = (s.time_averaging / dt).floor() > 1.0;
    let qw: Vec<Vec<(usize, f64)>> = (0..nq).map(|i| mean_weights(i, nq, hq)).collect();
    let (ilo, ihi) = (
        ((1.0 / s.peak_pitch_hi) / dq - 1e-9).ceil().max(1.0) as usize,
        (((1.0 / s.peak_pitch_lo) / dq + 1e-9).floor() as usize).min(nq - 2),
    );

    let mut re = vec![0.0; nfft];
    let mut im = vec![0.0; nfft];
    let mut d = vec![0.0; nq];
    // ring of the stage-1 (trend-subtracted) frames, by frame index modulo its length
    let ring_len = (2.0 * ht).ceil() as usize + 6;
    let mut ring: Vec<Vec<f64>> = vec![vec![0.0; nq]; ring_len];
    let mut col = vec![0.0; nq];
    let mut col2 = vec![0.0; nq];
    let mut seg = vec![0.0; n];
    let mut lg = vec![0.0; nfft];
    let qsm = QuefrencySmoother::new(&qw);
    let mut out_t = Vec::with_capacity(nfr);
    let mut out_c = Vec::with_capacity(nfr);
    let ln10_10 = std::f64::consts::LN_10 / 10.0;
    // which frame each ring slot holds (usize::MAX: none)
    let mut held = vec![usize::MAX; ring_len];
    for k in 0..nfr {
        if let Some(iv) = keep {
            let t = t1 + k as f64 * dt;
            if !iv.iter().any(|&(a, b)| t >= a && t < b) {
                continue;
            }
        }
        // frames needed for output k: those in its time-weight support
        let tw = if smooth_t { mean_weights(k, nfr, ht) } else { vec![(k, 1.0)] };
        for &(next, _) in &tw {
            if held[next % ring_len] == next {
                continue;
            }
            held[next % ring_len] = next;
            // stage 1 for frame `next`
            let t = t1 + next as f64 * dt;
            let i0 = ((t - 0.5 * wdur) * f - 0.5).round() as isize;
            if i0 >= 0 && (i0 as usize) + n <= y.len() {
                seg.copy_from_slice(&y[i0 as usize..i0 as usize + n]);
            } else {
                for (j, v) in seg.iter_mut().enumerate() {
                    let p = i0 + j as isize;
                    *v = if p >= 0 && (p as usize) < y.len() { y[p as usize] } else { 0.0 };
                }
            }
            let mean = seg.iter().sum::<f64>() / nf;
            for ((r, &sv), &wv) in re.iter_mut().zip(&seg).zip(&win) {
                *r = (sv - mean) * wv;
            }
            re[n..].fill(0.0);
            im.fill(0.0);
            fft.forward(&mut re, &mut im);
            // log power spectrum, even extension -> cepstrum by a second (real, symmetric) transform
            for kk in 0..=nfft / 2 {
                let v = (re[kk] * re[kk] + im[kk] * im[kk] + 1e-300).ln();
                lg[kk] = v;
                if kk > 0 && kk < nfft / 2 {
                    lg[nfft - kk] = v;
                }
            }
            re.copy_from_slice(&lg);
            im.fill(0.0);
            fft.forward(&mut re, &mut im);
            // c[q] = re[q] / nfft; Praat's cepstrum is f x c with the DC term shifted by 2 ln(1/f) (spectrum scaled by dt)
            let slot = &mut ring[next % ring_len];
            for q in 0..nq {
                let mut c = re[q] / nfft as f64;
                if q == 0 {
                    c += 2.0 * dq.ln();
                }
                slot[q] = (c * f) * (c * f);
            }
            if s.subtract_trend_before_smoothing {
                for q in 0..nq {
                    d[q] = db(slot[q]);
                }
                let (m, b) = trend.fit(&d);
                // exp(0) = 1 exactly: bins on or under the trend (about half of them) skip the call
                let at_trend = 1.0f64 - 1e-30;
                for q in 0..nq {
                    let diff = (d[q] - (m * trend.xq[q] + b)).max(0.0);
                    slot[q] = if diff == 0.0 { at_trend } else { (diff * ln10_10).exp() - 1e-30 };
                }
            }
        }
        // time smoothing
        col.fill(0.0);
        for &(j, w) in &tw {
            let src = &ring[j % ring_len];
            for (c, &sv) in col.iter_mut().zip(src) {
                *c += w * sv;
            }
        }
        // quefrency smoothing
        if smooth_q {
            qsm.apply(&qw, &col, &mut col2);
        } else {
            col2.copy_from_slice(&col);
        }
        for q in 0..nq {
            d[q] = db(col2[q]);
        }
        let (m, b) = trend.fit(&d);
        let mut best = ilo;
        for i in ilo..=ihi {
            if d[i] > d[best] {
                best = i;
            }
        }
        let (a1, b1, c1) = (d[best - 1], d[best], d[best + 1]);
        let den = a1 - 2.0 * b1 + c1;
        let (pk, qp) = if den < 0.0 {
            let off = (0.5 * (a1 - c1) / den).clamp(-1.0, 1.0);
            (b1 - 0.25 * (a1 - c1) * off, (best as f64 + off) * dq)
        } else {
            (b1, best as f64 * dq)
        };
        let xp = if s.trend_type == TrendType::ExponentialDecay {
            qp.ln()
        } else {
            qp
        };
        out_t.push(t1 + k as f64 * dt);
        out_c.push(pk - (m * xp + b));
    }
    let mean = if out_c.is_empty() { f64::NAN } else { out_c.iter().sum::<f64>() / out_c.len() as f64 };
    Some(Cpps {
        cpps_db: mean,
        t: out_t,
        cpp_db: out_c,
    })
}
