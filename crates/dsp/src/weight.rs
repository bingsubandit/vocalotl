//! Voice weight measures per vowel token: H1*-H2*, H2*-H4* (Iseli-Alwan corrected), H1*-A3*, and the
//! token-level Hillenbrand CPPS.
//!
//! Harmonics: [`crate::harmonics`] at the formant-tracker frames (25 ms analysis frames every 10 ms over the middle 70%
//! of the token, `formants::frame_times`), at multiples of the tracked F0; each is corrected for F1 to F3 of the same
//! frame (frequencies and bandwidths of the formant tracker at the ceiling the scale estimator chose).
//!
//! `cpps_db` here is the short-token Hillenbrand-style CPPS (40 ms frames, 0.5 ms quefrency smoothing, straight-line
//! trend from 1 ms to 20 ms, averaged over the token's voiced frames). It is NOT Praat's CPPS (that needs 100 ms
//! windows and 20 ms time averaging, longer than most vowels): the Praat-compatible value is [`crate::cpps`].

use crate::f0::{F0Track, F0_MAX, F0_MIN};
use crate::fft::Fft;
use crate::formants::{frame_times, FormantTrack};
use crate::harmonics::{HarmonicAnalyzer, Model};
use crate::lpc::hanning;
use crate::scale::median;

const FRAME: f64 = 0.040;
const HOP: f64 = 0.010;

/// One analysis frame of a token (all dB; `*` = corrected for F1..F3, NaN when the frame had no formants).
#[derive(Clone, Copy, Debug)]
pub struct FrameWeight {
    /// Frame centre, seconds from the token start.
    pub t: f64,
    /// F0 used (Hz), refined from the H1 and H2 peaks.
    pub f0: f64,
    pub h1: f64,
    pub h2: f64,
    pub h4: f64,
    pub a3: f64,
    pub h1_star: f64,
    pub h2_star: f64,
    pub h4_star: f64,
    pub a3_star: f64,
}

impl FrameWeight {
    pub fn h1h2(&self) -> f64 {
        self.h1 - self.h2
    }
    pub fn h2h4(&self) -> f64 {
        self.h2 - self.h4
    }
    pub fn h1h2_star(&self) -> f64 {
        self.h1_star - self.h2_star
    }
    pub fn h2h4_star(&self) -> f64 {
        self.h2_star - self.h4_star
    }
    pub fn h1a3_star(&self) -> f64 {
        self.h1_star - self.a3_star
    }
}

#[derive(Clone, Debug)]
pub struct WeightFit {
    /// Median over frames of H1 - H2 (dB), uncorrected.
    pub h1h2_db: f64,
    /// Median over frames of H2 - H4 (dB), uncorrected.
    pub h2h4_db: f64,
    /// Medians over the frames with formants of the corrected measures (NaN if none).
    pub h1h2_star_db: f64,
    pub h2h4_star_db: f64,
    pub h1a3_star_db: f64,
    /// Token-level Hillenbrand CPPS (see the module doc: not Praat's).
    pub cpps_db: f64,
    /// Voiced frames with harmonics measured.
    pub n_frames: usize,
    pub frames: Vec<FrameWeight>,
}

fn med(v: impl Iterator<Item = f64>) -> f64 {
    let mut x: Vec<f64> = v.filter(|a| a.is_finite()).collect();
    median(&mut x)
}

/// Median over frames (any tokens) of one measure, NaN-safe.
pub fn median_of(frames: &[FrameWeight], f: impl Fn(&FrameWeight) -> f64) -> f64 {
    med(frames.iter().map(f))
}

/// `x` is the token audio at `fs`; `t0` the token start time in the recording (for the F0 lookup). `formants` are the
/// tracks of this token at formant ceiling `ceiling` (Hz); without them only the uncorrected values are filled in.
pub fn token_weight(
    x: &[f64],
    fs: u32,
    t0: f64,
    f0: &F0Track,
    formants: Option<(&FormantTrack, f64)>,
) -> Option<WeightFit> {
    let fl = (FRAME * fs as f64) as usize;
    let hop = ((HOP * fs as f64) as usize).max(1);
    // middle 70% of the token
    let a = (0.15 * x.len() as f64) as usize;
    let b = x.len() - a;
    if b < a + fl {
        return None;
    }
    // harmonic amplitudes at the formant-tracker frames
    let dur = x.len() as f64 / fs as f64;
    let mut ha = HarmonicAnalyzer::default();
    let mut frames: Vec<FrameWeight> = Vec::new();
    for (i, &t) in frame_times(dur).iter().enumerate() {
        let f = f0.f0_at(t0 + t);
        if !(f.is_finite() && (F0_MIN..=F0_MAX).contains(&f)) {
            continue;
        }
        let fm = formants.and_then(|(tr, _)| {
            let (ff, bb) = (tr.f.get(i)?, tr.bw.get(i)?);
            ff.iter().chain(bb.iter()).all(|v| v.is_finite()).then_some((*ff, *bb))
        });
        let centre = (t * fs as f64) as usize;
        let Some(h) = ha.measure(x, fs, centre, f, fm.map(|(ff, _)| ff[2])) else {
            continue;
        };
        let (hc, a3c) = match (fm, formants) {
            (Some((ff, bb)), Some((_, ceil))) => {
                let fb = [(ff[0], bb[0]), (ff[1], bb[1]), (ff[2], bb[2])];
                h.corrected(&fb, Model::Sampled(2.0 * ceil))
            }
            _ => ([f64::NAN; 4], f64::NAN),
        };
        frames.push(FrameWeight {
            t,
            f0: h.f0,
            h1: h.h[0],
            h2: h.h[1],
            h4: h.h[3],
            a3: h.a3,
            h1_star: hc[0],
            h2_star: hc[1],
            h4_star: hc[3],
            a3_star: a3c,
        });
    }
    if frames.is_empty() {
        return None;
    }
    // token-level CPPS (Hillenbrand style)
    let n = (2 * fl).next_power_of_two();
    let fft = Fft::new(n);
    let win = hanning(fl);
    let mut cep_acc = vec![0.0; n];
    let mut ncep = 0usize;
    let mut power = Vec::new();
    let mut start = a;
    while start + fl <= b {
        let seg: Vec<f64> = x[start..start + fl].iter().zip(&win).map(|(v, w)| v * w).collect();
        fft.power(&seg, &mut power);
        let tc = t0 + (start + fl / 2) as f64 / fs as f64;
        let f = f0.f0_at(tc);
        if f.is_finite() && (F0_MIN..=F0_MAX).contains(&f) {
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
    let best = if ncep == 0 { f64::NAN } else { hillenbrand_cpps(&cep_acc, ncep, n, fs)? };
    Some(WeightFit {
        h1h2_db: median_of(&frames, FrameWeight::h1h2),
        h2h4_db: median_of(&frames, FrameWeight::h2h4),
        h1h2_star_db: median_of(&frames, FrameWeight::h1h2_star),
        h2h4_star_db: median_of(&frames, FrameWeight::h2h4_star),
        h1a3_star_db: median_of(&frames, FrameWeight::h1a3_star),
        cpps_db: best,
        n_frames: frames.len(),
        frames,
    })
}

/// Smoothed, trend-subtracted peak of the frame-averaged cepstrum (see the module doc).
fn hillenbrand_cpps(cep_acc: &[f64], ncep: usize, n: usize, fs: u32) -> Option<f64> {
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
    Some(best)
}
