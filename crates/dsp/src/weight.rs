//! Voice weight measures: H1-H2 and CPPS, per vowel token.
//!
//! TODO(H1*-H2*): the values are UNCORRECTED (raw spectral peak amplitudes). Add the formant-bandwidth correction
//! of Iseli and Alwan (2004; Iseli, Shue and Alwan 2007) once formants and bandwidths are available per frame.
//!
//! CPPS here follows Hillenbrand and Houde (1996) with Praat-like smoothing (time: average over the token's
//! frames; quefrency: 0.5 ms moving average), trend line fitted by least squares between 1 ms and 1/50 s.
//! It is NOT yet checked against Praat's `Get CPPS`; treat absolute values as approximate (TODO).

use crate::f0::{F0Track, F0_MAX, F0_MIN};
use crate::fft::Fft;
use crate::lpc::hanning;
use crate::scale::median;

const FRAME: f64 = 0.040;
const HOP: f64 = 0.010;

#[derive(Clone, Debug)]
pub struct WeightFit {
    /// Median over frames of H1 - H2 (dB), uncorrected.
    pub h1h2_db: f64,
    pub cpps_db: f64,
    pub n_frames: usize,
}

fn peak_db(power: &[f64], df: f64, lo: f64, hi: f64) -> f64 {
    let a = (lo / df).floor().max(0.0) as usize;
    let b = ((hi / df).ceil() as usize).min(power.len() - 1);
    let m = power[a..=b].iter().cloned().fold(0.0, f64::max);
    10.0 * (m + 1e-20).log10()
}

/// `x` is the token audio at `fs`; `t0` the token start time in the recording (for the F0 lookup).
pub fn token_weight(x: &[f64], fs: u32, t0: f64, f0: &F0Track) -> Option<WeightFit> {
    let fl = (FRAME * fs as f64) as usize;
    let hop = ((HOP * fs as f64) as usize).max(1);
    let dur = x.len() as f64 / fs as f64;
    // middle 70% of the token
    let a = (0.15 * x.len() as f64) as usize;
    let b = x.len() - a;
    if b < a + fl {
        return None;
    }
    let n = (2 * fl).next_power_of_two();
    let fft = Fft::new(n);
    let win = hanning(fl);
    let df = fs as f64 / n as f64;
    let mut h = Vec::new();
    let mut cep_acc = vec![0.0; n];
    let mut ncep = 0usize;
    let mut power = Vec::new();
    let _ = dur;
    let mut start = a;
    while start + fl <= b {
        let seg: Vec<f64> = x[start..start + fl].iter().zip(&win).map(|(v, w)| v * w).collect();
        fft.power(&seg, &mut power);
        let tc = t0 + (start + fl / 2) as f64 / fs as f64;
        let f = f0.f0_at(tc);
        if f.is_finite() && (F0_MIN..=F0_MAX).contains(&f) {
            let h1 = peak_db(&power, df, 0.9 * f, 1.1 * f);
            let h2 = peak_db(&power, df, 1.9 * f, 2.1 * f);
            h.push(h1 - h2);
            // cepstrum of the dB spectrum (even extension), power accumulated over frames
            let mut re = vec![0.0; n];
            let mut im = vec![0.0; n];
            for k in 0..=n / 2 {
                let v = 10.0 * (power[k] + 1e-20).log10();
                re[k] = v;
                if k > 0 && k < n / 2 {
                    re[n - k] = v;
                }
            }
            fft.forward(&mut re, &mut im);
            for q in 0..n {
                cep_acc[q] += (re[q] * re[q] + im[q] * im[q]) / (n as f64 * n as f64);
            }
            ncep += 1;
        }
        start += hop;
    }
    if h.is_empty() {
        return None;
    }
    let nf = h.len();
    let h1h2 = median(&mut h);
    // quefrency axis (s) = q / fs; smoothing over 0.5 ms
    let cep_db: Vec<f64> = cep_acc[..n / 2]
        .iter()
        .map(|v| 10.0 * (v / ncep as f64 + 1e-30).log10())
        .collect();
    let sm = ((0.0005 * fs as f64) as usize).max(1);
    let smoothed: Vec<f64> = (0..cep_db.len())
        .map(|i| {
            let lo = i.saturating_sub(sm / 2);
            let hi = (i + sm / 2 + 1).min(cep_db.len());
            cep_db[lo..hi].iter().sum::<f64>() / (hi - lo) as f64
        })
        .collect();
    let q = |i: usize| i as f64 / fs as f64;
    let (qa, qb) = (1.0 / F0_MAX.min(330.0), 1.0 / F0_MIN);
    let fit_lo = 0.001;
    let fit_hi = 1.0 / 50.0;
    let idx: Vec<usize> = (0..smoothed.len())
        .filter(|&i| q(i) >= fit_lo && q(i) <= fit_hi)
        .collect();
    if idx.len() < 3 {
        return None;
    }
    let (mut sx, mut sy, mut sxx, mut sxy) = (0.0, 0.0, 0.0, 0.0);
    for &i in &idx {
        let (x, y) = (q(i), smoothed[i]);
        sx += x;
        sy += y;
        sxx += x * x;
        sxy += x * y;
    }
    let m = idx.len() as f64;
    let slope = (m * sxy - sx * sy) / (m * sxx - sx * sx);
    let icpt = (sy - slope * sx) / m;
    let mut best = f64::NEG_INFINITY;
    for i in 0..smoothed.len() {
        if q(i) >= qa && q(i) <= qb {
            best = best.max(smoothed[i] - (icpt + slope * q(i)));
        }
    }
    Some(WeightFit {
        h1h2_db: h1h2,
        cpps_db: best,
        n_frames: nf,
    })
}
