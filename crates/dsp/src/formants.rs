//! Formant tracking of one vowel token at one ceiling (ported from `spikes/formants/estimators.py`).

use crate::fft::Fft;
use crate::lpc::{lp_autocorr, lp_burg, lp_dap, poles_to_formants, praat_gaussian, DapScratch};
use crate::resample::resample_to;

pub const HOP: f64 = 0.010;
pub const WIN: f64 = 0.025;
/// The spike's ceiling grid (Hz).
pub const CEILINGS: [f64; 5] = [4500.0, 5000.0, 5500.0, 6000.0, 6500.0];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Method {
    /// Autocorrelation LP (Hann window).
    Autocorr,
    /// Burg, Praat conventions (Gaussian window of 2 x 25 ms).
    Burg,
    /// Discrete all-pole model (needs F0 per frame).
    Dap,
}

impl Method {
    pub fn parse(s: &str) -> Option<Method> {
        match s {
            "lp" | "autocorr" => Some(Method::Autocorr),
            "burg" => Some(Method::Burg),
            "dap" => Some(Method::Dap),
            _ => None,
        }
    }
    pub fn name(self) -> &'static str {
        match self {
            Method::Autocorr => "lp",
            Method::Burg => "burg",
            Method::Dap => "dap",
        }
    }
}

/// F1..F3 per frame (NaN when fewer than three poles were found) and mean relative bandwidth.
#[derive(Clone, Debug, Default)]
pub struct FormantTrack {
    pub f: Vec<[f64; 3]>,
    /// Bandwidths (Hz) of F1..F3 from the pole radii (NaN with `f`).
    pub bw: Vec<[f64; 3]>,
    pub bwrel: Vec<f64>,
}

/// Frame centres (s, relative to token start): middle 70% of the token, 25 ms window, 10 ms hop.
pub fn frame_times(dur: f64) -> Vec<f64> {
    let n = ((dur * 0.7 - WIN) / HOP).trunc().max(1.0) as usize;
    let t0 = dur * 0.15 + WIN / 2.0;
    (0..n).map(|i| t0 + HOP * i as f64).collect()
}

pub struct Tracker {
    fft: Fft,
    dap: DapScratch,
}

impl Default for Tracker {
    fn default() -> Self {
        Tracker {
            fft: Fft::new(1024),
            dap: DapScratch::default(),
        }
    }
}

impl Tracker {
    /// `x` is the token segment at `fs` Hz, `f0` the F0 (Hz) per frame of `frame_times` (only DAP uses it).
    pub fn track(&mut self, x: &[f64], fs: u32, ceil: f64, method: Method, order: usize, f0: &[f64]) -> FormantTrack {
        let dur = x.len() as f64 / fs as f64;
        let times = frame_times(dur);
        let fs2 = (2.0 * ceil) as u32;
        let y = resample_to(x, fs, fs2);
        let fs2f = fs2 as f64;
        let al = (-2.0 * std::f64::consts::PI * 50.0 / fs2f).exp();
        let mut yp = Vec::with_capacity(y.len());
        if !y.is_empty() {
            yp.push(y[0]);
            for i in 1..y.len() {
                yp.push(y[i] - al * y[i - 1]);
            }
        }
        let nwin = (WIN * fs2f) as usize;
        let (gnw, gwin) = if method == Method::Burg {
            let n = (2.0 * WIN * fs2f).floor() as usize;
            let n = 2 * (n / 2 - 1);
            (n, praat_gaussian(n))
        } else {
            (0, Vec::new())
        };
        let mut tr = FormantTrack {
            f: Vec::with_capacity(times.len()),
            bw: Vec::with_capacity(times.len()),
            bwrel: Vec::with_capacity(times.len()),
        };
        for (i, &t) in times.iter().enumerate() {
            let c = (t * fs2f) as usize;
            let a = match method {
                Method::Burg => {
                    let start = c as isize - (gnw / 2) as isize;
                    let seg: Vec<f64> = (0..gnw)
                        .map(|j| {
                            let k = start + j as isize;
                            if k >= 0 && (k as usize) < yp.len() {
                                yp[k as usize] * gwin[j]
                            } else {
                                0.0
                            }
                        })
                        .collect();
                    lp_burg(&seg, order)
                }
                m => {
                    let i0 = c.saturating_sub(nwin / 2).min(yp.len());
                    let fr = &yp[i0..(i0 + nwin).min(yp.len())];
                    if m == Method::Autocorr {
                        lp_autocorr(fr, order)
                    } else {
                        lp_dap(
                            fr,
                            order,
                            f0.get(i).copied().unwrap_or(f64::NAN),
                            fs2f,
                            8,
                            &self.fft,
                            &mut self.dap,
                        )
                    }
                }
            };
            match a.and_then(|a| poles_to_formants(&a, fs2f, 3)) {
                Some((f, b)) => {
                    tr.f.push([f[0], f[1], f[2]]);
                    tr.bw.push([b[0], b[1], b[2]]);
                    tr.bwrel.push((b[0] / f[0] + b[1] / f[1] + b[2] / f[2]) / 3.0);
                }
                None => {
                    tr.f.push([f64::NAN; 3]);
                    tr.bw.push([f64::NAN; 3]);
                    tr.bwrel.push(f64::NAN);
                }
            }
        }
        tr
    }
}
