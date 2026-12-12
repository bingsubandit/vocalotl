//! Harmonic amplitudes (H1, H2, H4, A3) at multiples of the tracked F0 and the Iseli-Alwan formant correction.
//!
//! Measurement (as in the voice-quality literature, e.g. VoiceSauce): a Hann window of at least three pitch periods
//! (and at least 25 ms), a zero-padded spectrum (4x), and for harmonic k the highest spectral peak within
//! `k * F0 +- 0.1 * F0`, with parabolic interpolation of the dB spectrum for peak height and frequency. The tracked F0
//! (8 kHz pYIN, 0.2 semitone bins) is refined first from the H1 and H2 peaks (least squares of peak frequency on k),
//! so that H4 is centred. A3 is the highest peak within `F3 +- F0 / 2` (the harmonic nearest F3).
//!
//! Correction (Iseli and Alwan 2004; Iseli, Shue and Alwan 2007, JASA 121:2283): the gain that each of F1..F3
//! (frequency F, bandwidth B) adds at the harmonic frequency f, relative to its gain at 0 Hz, is subtracted
//! from the measured dB value. Two readings of the resonance exist and are both implemented: [`Model::Sampled`] is the
//! z-domain two-pole resonance at the formant sample rate (r = exp(-pi B / fs), theta = 2 pi F / fs; the form
//! VoiceSauce uses) and [`Model::Analog`] is the s-domain one (poles at -pi B +- j 2 pi F). They differ by up to about 0.3 dB for a
//! formant per harmonic at <= 1 kHz, F <= 3 kHz and an 11 kHz analysis rate (largest for F3 near the Nyquist
//! frequency; see the tests), and cancel almost entirely in H1*-H2* when F3 is the only difference.

use crate::fft::Fft;
use crate::lpc::hanning;

/// Which resonance model the correction uses.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Model {
    /// z-domain resonance at sampling rate `fs` (Hz) of the formant analysis.
    Sampled(f64),
    /// s-domain resonance.
    Analog,
}

/// Gain (dB) that one formant (F, B in Hz) adds at frequency `f`, relative to 0 Hz.
pub fn resonance_gain_db(f: f64, formant: f64, bw: f64, model: Model) -> f64 {
    match model {
        Model::Analog => {
            let b2 = (bw / 2.0).powi(2);
            let dc = formant * formant + b2;
            10.0 * (dc * dc / (((f - formant).powi(2) + b2) * ((f + formant).powi(2) + b2))).log10()
        }
        Model::Sampled(fs) => {
            let two_pi = 2.0 * std::f64::consts::PI;
            let r = (-std::f64::consts::PI * bw / fs).exp();
            let (th, w) = (two_pi * formant / fs, two_pi * f / fs);
            let c = |x: f64| 1.0 + r * r - 2.0 * r * x.cos();
            10.0 * (c(th).powi(2) / (c(th - w) * c(th + w))).log10()
        }
    }
}

/// Total gain (dB) of the formants `fb` = (F, B) pairs at `f`; pairs with a non-finite or non-positive value are skipped.
pub fn formant_gain_db(f: f64, fb: &[(f64, f64)], model: Model) -> f64 {
    fb.iter()
        .filter(|(a, b)| a.is_finite() && b.is_finite() && *a > 0.0 && *b > 0.0)
        .map(|&(a, b)| resonance_gain_db(f, a, b, model))
        .sum()
}

/// One frame's harmonic measurements (dB, uncorrected) and peak frequencies (Hz).
#[derive(Clone, Copy, Debug)]
pub struct Harmonics {
    /// F0 refined from the H1 and H2 peaks (the input F0 if either is missing).
    pub f0: f64,
    /// H1, H2, H3, H4 (dB re an arbitrary constant, the same for all).
    pub h: [f64; 4],
    pub hf: [f64; 4],
    /// Highest peak within F3 +- F0/2 and its frequency (NaN without F3).
    pub a3: f64,
    pub a3f: f64,
}

#[derive(Default)]
pub struct HarmonicAnalyzer {
    ffts: Vec<(usize, Fft)>,
    power: Vec<f64>,
}

/// Parabolic peak of the dB values around bin `i`: (height dB, frequency Hz).
fn parabola(db: &[f64], i: usize, df: f64) -> (f64, f64) {
    if i == 0 || i + 1 >= db.len() {
        return (db[i], i as f64 * df);
    }
    let (a, b, c) = (db[i - 1], db[i], db[i + 1]);
    let den = a - 2.0 * b + c;
    if den >= 0.0 {
        return (b, i as f64 * df);
    }
    let d = (0.5 * (a - c) / den).clamp(-0.5, 0.5);
    (b - 0.25 * (a - c) * d, (i as f64 + d) * df)
}

fn peak_in(db: &[f64], df: f64, lo: f64, hi: f64) -> Option<(f64, f64)> {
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
    Some(parabola(db, best, df))
}

impl HarmonicAnalyzer {
    fn fft(&mut self, n: usize) -> &Fft {
        if let Some(i) = self.ffts.iter().position(|(m, _)| *m == n) {
            return &self.ffts[i].1;
        }
        self.ffts.push((n, Fft::new(n)));
        &self.ffts.last().unwrap().1
    }

    /// Measure the frame centred on sample `centre` of `x`. `f0` is the tracked F0 (Hz), `f3` the third formant (Hz)
    /// if known. `None` when the signal is shorter than the window or no H1/H2 peak exists.
    pub fn measure(&mut self, x: &[f64], fs: u32, centre: usize, f0: f64, f3: Option<f64>) -> Option<Harmonics> {
        let fsf = fs as f64;
        if !(f0 > 0.0) {
            return None;
        }
        let len = ((0.025 * fsf) as usize).max((3.0 * fsf / f0).ceil() as usize);
        if len > x.len() {
            return None;
        }
        let start = centre.saturating_sub(len / 2).min(x.len() - len);
        let win = hanning(len);
        let seg: Vec<f64> = x[start..start + len].iter().zip(&win).map(|(v, w)| v * w).collect();
        let n = (4 * len).next_power_of_two();
        let df = fsf / n as f64;
        let mut power = std::mem::take(&mut self.power);
        self.fft(n).power(&seg, &mut power);
        let db: Vec<f64> = power.iter().map(|p| 10.0 * (p + 1e-20).log10()).collect();
        self.power = power;
        let band = 0.1 * f0;
        // refine F0 from H1 and H2
        let p1 = peak_in(&db, df, f0 - band, f0 + band);
        let p2 = peak_in(&db, df, 2.0 * f0 - band, 2.0 * f0 + band);
        let f0r = match (p1, p2) {
            (Some((_, a)), Some((_, b))) => {
                let f = (a + 2.0 * b) / 5.0;
                if (f / f0 - 1.0).abs() < 0.05 {
                    f
                } else {
                    f0
                }
            }
            _ => f0,
        };
        let mut h = [f64::NAN; 4];
        let mut hf = [f64::NAN; 4];
        for k in 0..4 {
            let c = (k + 1) as f64 * f0r;
            if c + band >= fsf / 2.0 {
                return None;
            }
            let (a, b) = peak_in(&db, df, c - band, c + band)?;
            h[k] = a;
            hf[k] = b;
        }
        let (a3, a3f) = match f3 {
            Some(f3) if f3.is_finite() && f3 - 0.5 * f0r > 0.0 && f3 + 0.5 * f0r < fsf / 2.0 => {
                peak_in(&db, df, f3 - 0.5 * f0r, f3 + 0.5 * f0r).unwrap_or((f64::NAN, f64::NAN))
            }
            _ => (f64::NAN, f64::NAN),
        };
        Some(Harmonics {
            f0: f0r,
            h,
            hf,
            a3,
            a3f,
        })
    }
}

impl Harmonics {
    /// Harmonic amplitudes corrected for the formants `fb` (F, B pairs): H1*, H2*, H3*, H4*, A3* (dB).
    pub fn corrected(&self, fb: &[(f64, f64)], model: Model) -> ([f64; 4], f64) {
        let mut hc = [0.0; 4];
        for k in 0..4 {
            hc[k] = self.h[k] - formant_gain_db(self.hf[k], fb, model);
        }
        (hc, self.a3 - formant_gain_db(self.a3f, fb, model))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn gain_is_zero_at_dc_and_peaks_at_the_formant() {
        for m in [Model::Analog, Model::Sampled(11000.0)] {
            assert!(resonance_gain_db(0.0, 500.0, 80.0, m).abs() < 1e-9);
            let at = resonance_gain_db(500.0, 500.0, 80.0, m);
            assert!(at > 15.0 && at < 25.0, "{m:?}: {at}");
            assert!(resonance_gain_db(300.0, 500.0, 80.0, m) < at);
        }
    }

    #[test]
    fn the_two_readings_agree_at_low_frequencies() {
        let mut worst: f64 = 0.0;
        for &(fm, bw) in &[(300.0, 60.0), (700.0, 90.0), (2200.0, 150.0), (3000.0, 250.0)] {
            for f in [100.0, 200.0, 300.0, 400.0, 600.0, 800.0, 1000.0] {
                let a = resonance_gain_db(f, fm, bw, Model::Analog);
                let s = resonance_gain_db(f, fm, bw, Model::Sampled(11000.0));
                worst = worst.max((a - s).abs());
            }
        }
        println!("worst analog-vs-sampled gap {worst:.3} dB");
        assert!(worst < 0.3, "worst {worst}");
    }
}
