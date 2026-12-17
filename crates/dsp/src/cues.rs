//! Cue extractors for the gender model (docs/plan.md section 2) that are not F0 or the scale `s`:
//! normalised F2 per vowel, vowel-space spread, the /s/ spectral peak and input-quality measures.
//!
//! All functions are deterministic and take plain slices, so the browser and the batch pipeline compute the
//! same numbers. Definitions and sources are on each item.

use crate::analysis::TokenMeasure;
use crate::fft::Fft;
use crate::scale::median;

// ---------------------------------------------------------------------------------------------------------------
// Normalised F2 per vowel
// ---------------------------------------------------------------------------------------------------------------

/// Label normalised for grouping: upper case, stress digit removed (`ih1` -> `IH`).
pub fn canon(l: &str) -> String {
    l.trim_end_matches(|c: char| c.is_ascii_digit()).to_uppercase()
}

#[derive(Clone, Debug)]
pub struct VowelF2 {
    /// Canonical (norm) label, e.g. `IY`.
    pub label: String,
    pub n_tokens: usize,
    /// Median over the vowel's tokens of `log F2 - log mu_2(v)` (natural log; 0 = the reference speaker's F2).
    pub f2_norm: f64,
}

/// Normalised F2: for every vowel token, the median over its frames of `ln F2 - ln mu_2(v)`, where `mu_2(v)` is the
/// vowel's F2 norm and F2 is taken at the same ceiling and with the same tracker as the speaker scale (the ceiling
/// with the largest weight). The vowel identity is thereby removed, so the cue is comparable across the vowels of a
/// passage (Leung et al. 2021 and Kawitzky & McAllister 2020 single out F2; the plan reports it per vowel).
/// It is NOT divided by the scale `s`: the difference to `ln s` is the point of the cue. Returns the per-vowel
/// summaries (norm order) and the median over all tokens (`NAN` without tokens).
pub fn normalised_f2(tokens: &[TokenMeasure], norms: &[(String, [f64; 3])]) -> (Vec<VowelF2>, f64) {
    let mut per: Vec<Vec<f64>> = vec![vec![]; norms.len()];
    let mut all = vec![];
    for t in tokens {
        if t.d[1].is_finite() {
            per[t.norm_index].push(t.d[1]);
            all.push(t.d[1]);
        }
    }
    let v = per
        .into_iter()
        .enumerate()
        .filter(|(_, x)| !x.is_empty())
        .map(|(i, mut x)| VowelF2 {
            label: canon(&norms[i].0),
            n_tokens: x.len(),
            f2_norm: median(&mut x),
        })
        .collect();
    (v, median(&mut all))
}

// ---------------------------------------------------------------------------------------------------------------
// Vowel-space spread
// ---------------------------------------------------------------------------------------------------------------

/// Minimum tokens for a vowel category to enter the vowel space: the median of fewer than three values is just a
/// token (or the mean of two), not a robust category location.
pub const MIN_TOKENS_PER_CATEGORY: usize = 3;

#[derive(Clone, Debug)]
pub struct VowelSpace {
    /// Categories with at least `MIN_TOKENS_PER_CATEGORY` tokens.
    pub n_categories: usize,
    /// Vowel dispersion: root-mean-square distance of the category medians from their centroid in the
    /// (ln F1, ln F2) plane. `NAN` with fewer than 3 categories.
    pub dispersion: f64,
    /// Convex-hull area of the category medians in the (ln F1, ln F2) plane. `NAN` with fewer than 3 categories.
    pub hull_area: f64,
}

/// Vowel-space spread of one speaker (or one utterance): each vowel category is located by the median of its tokens'
/// (ln F1, ln F2), measured at the ceiling of the scale estimate. Primary measure is the dispersion of the category
/// medians about their centroid (Bradlow, Torretta & Pisoni 1996 used vowel-space dispersion for speech clarity;
/// Neel 2008 and Sandoval et al. 2013 compare dispersion with polygon area). The convex-hull area is reported as well
/// (the vowel-space area of the clinical and sociophonetic literature).
/// Both are computed on LOG formants, so a speaker's tract-size scale (a constant shift of ln F) cancels exactly
/// and the cue reflects articulation, not size. All categories with a norm are used, not only the corner vowels:
/// the close vowels IY, UW and UH are tracked poorly (crates/dsp/README.md, known limits), so a three-corner triangle
/// would hinge on the least reliable tokens, whereas the dispersion averages over all categories.
pub fn vowel_space(tokens: &[TokenMeasure], n_norms: usize) -> VowelSpace {
    let mut f1: Vec<Vec<f64>> = vec![vec![]; n_norms];
    let mut f2: Vec<Vec<f64>> = vec![vec![]; n_norms];
    for t in tokens {
        if t.f[0].is_finite() && t.f[1].is_finite() && t.f[0] > 0.0 && t.f[1] > 0.0 {
            f1[t.norm_index].push(t.f[0].ln());
            f2[t.norm_index].push(t.f[1].ln());
        }
    }
    let mut pts: Vec<[f64; 2]> = vec![];
    for i in 0..n_norms {
        if f1[i].len() >= MIN_TOKENS_PER_CATEGORY {
            pts.push([median(&mut f1[i]), median(&mut f2[i])]);
        }
    }
    let n = pts.len();
    if n < 3 {
        return VowelSpace {
            n_categories: n,
            dispersion: f64::NAN,
            hull_area: f64::NAN,
        };
    }
    let c = [
        pts.iter().map(|p| p[0]).sum::<f64>() / n as f64,
        pts.iter().map(|p| p[1]).sum::<f64>() / n as f64,
    ];
    let ms = pts
        .iter()
        .map(|p| (p[0] - c[0]).powi(2) + (p[1] - c[1]).powi(2))
        .sum::<f64>()
        / n as f64;
    VowelSpace {
        n_categories: n,
        dispersion: ms.sqrt(),
        hull_area: hull_area(&pts),
    }
}

/// Convex-hull area (Andrew's monotone chain + shoelace).
pub fn hull_area(pts: &[[f64; 2]]) -> f64 {
    let mut p = pts.to_vec();
    p.sort_by(|a, b| a.partial_cmp(b).unwrap());
    p.dedup();
    if p.len() < 3 {
        return 0.0;
    }
    let cross = |o: [f64; 2], a: [f64; 2], b: [f64; 2]| (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
    let mut h: Vec<[f64; 2]> = vec![];
    for pass in 0..2 {
        let start = h.len();
        let it: Box<dyn Iterator<Item = &[f64; 2]>> = if pass == 0 {
            Box::new(p.iter())
        } else {
            Box::new(p.iter().rev())
        };
        for &q in it {
            while h.len() >= start + 2 && cross(h[h.len() - 2], h[h.len() - 1], q) <= 0.0 {
                h.pop();
            }
            h.push(q);
        }
        h.pop();
    }
    let n = h.len();
    (0..n)
        .map(|i| h[i][0] * h[(i + 1) % n][1] - h[(i + 1) % n][0] * h[i][1])
        .sum::<f64>()
        .abs()
        / 2.0
}

// ---------------------------------------------------------------------------------------------------------------
// /s/ spectral peak
// ---------------------------------------------------------------------------------------------------------------

/// Analysis band of the /s/ spectrum (Hz). Lower edge: below about 3 kHz a fricative interval holds voicing, vowel
/// formant leakage and room noise, and /s/ energy of men starts at about 4 kHz. Upper edge: 7 kHz. The aligner and the
/// browser work at 16 kHz (Nyquist 8 kHz, anti-alias roll-off from about 7.5 kHz), and the wideband speech paths of phones
/// (AMR-WB, mSBC Bluetooth, many "voice" capture modes) stop at 7 to 7.5 kHz; narrowband telephony (4 kHz) is not
/// supported and is flagged by `S_BAND_MIN_FS`. With the band fixed at 3 to 7 kHz the cue means the same on LibriSpeech
/// (16 kHz), VCTK (48 kHz, resampled to 16 kHz first) and a browser recording. The price: the /s/ of many
/// women peaks above 7 kHz (Fuchs & Toda 2010 and Jongman et al. 2000 report 7 to 9 kHz), so for them the peak is
/// at the band edge. `SPeak::peak_at_edge` records that, and the centre of gravity (monotone in the true peak) is reported as well.
pub const S_BAND: (f64, f64) = (3000.0, 7000.0);
/// Lowest sampling rate at which the /s/ band is valid (Nyquist at least 7.5 kHz).
pub const S_BAND_MIN_FS: u32 = 15000;
/// Spectral window (s): 20 ms Hann, hop 10 ms (Welch average over the interval's middle part).
const S_WIN: f64 = 0.020;
const S_HOP: f64 = 0.010;
/// A peak within this many Hz of the upper band edge counts as "at the edge" (two FFT bins at 16 kHz / 512).
const EDGE_HZ: f64 = 62.5;

#[derive(Clone, Debug)]
pub struct SPeak {
    /// Frequency (Hz) of the maximum of the Welch-averaged power spectrum in `S_BAND`, parabolic interpolation.
    pub peak_hz: f64,
    /// Spectral centre of gravity (Hz) of the same spectrum in `S_BAND` (power-weighted mean frequency).
    pub cog_hz: f64,
    /// The peak lies within `EDGE_HZ` of a band edge (the true peak may be outside the band).
    pub peak_at_edge: bool,
}

/// Spectral peak of one /s/ interval `x` (samples at `fs`). Definition: the middle 50% of the interval (the
/// steady part, away from the vowel transitions; Jongman, Wayland & Wong 2000 measured fricatives at onset, middle
/// and offset and the middle is the stable one) is split into 20 ms Hann frames with 10 ms hop, the power spectra
/// are averaged (Welch), and the peak is the largest bin in `S_BAND`. Spectral peak location is the measure
/// recommended for /s/ by Jongman et al. (2000; peak location separates the sibilant place of articulation best) and
/// the sex and gender difference of /s/ is studied with peak and centre of gravity by Fuchs & Toda (2010). Sources
/// are cited from memory: the full texts were not available in this session and should be re-read (plan section 2 says the same).
/// Returns `None` when the middle part is shorter than one 20 ms window (interval shorter than 40 ms), when `fs`
/// is below `S_BAND_MIN_FS`, or when the band is silent.
pub fn s_peak(x: &[f64], fs: u32) -> Option<SPeak> {
    if fs < S_BAND_MIN_FS {
        return None;
    }
    let n = x.len();
    let (a, b) = (n / 4, n - n / 4);
    let w = (S_WIN * fs as f64).round() as usize;
    let hop = (S_HOP * fs as f64).round() as usize;
    if b < a + w {
        return None;
    }
    let nfft = w.next_power_of_two().max(512);
    let fft = Fft::new(nfft);
    let hann: Vec<f64> = (0..w)
        .map(|i| 0.5 - 0.5 * (2.0 * std::f64::consts::PI * i as f64 / w as f64).cos())
        .collect();
    let mut acc = vec![0.0; nfft / 2 + 1];
    let (mut nf, mut pw) = (0, vec![]);
    let mut pos = a;
    while pos + w <= b {
        let seg = &x[pos..pos + w];
        let mean = seg.iter().sum::<f64>() / w as f64;
        let fr: Vec<f64> = seg.iter().zip(&hann).map(|(v, h)| (v - mean) * h).collect();
        fft.power(&fr, &mut pw);
        for (s, p) in acc.iter_mut().zip(&pw) {
            *s += p;
        }
        nf += 1;
        pos += hop;
    }
    let df = fs as f64 / nfft as f64;
    let (lo, hi) = ((S_BAND.0 / df).ceil() as usize, (S_BAND.1 / df).floor() as usize);
    let mut k = lo;
    for i in lo..=hi {
        if acc[i] > acc[k] {
            k = i;
        }
    }
    if acc[k] <= 0.0 || nf == 0 {
        return None;
    }
    // parabolic interpolation on log power
    let mut f = k as f64 * df;
    if k > lo && k < hi && acc[k - 1] > 0.0 && acc[k + 1] > 0.0 {
        let (l, c, r) = (acc[k - 1].ln(), acc[k].ln(), acc[k + 1].ln());
        let den = l - 2.0 * c + r;
        if den < 0.0 {
            f += 0.5 * (l - r) / den * df;
        }
    }
    let (sw, sf) = (lo..=hi).fold((0.0, 0.0), |(sw, sf), i| (sw + acc[i], sf + acc[i] * i as f64 * df));
    Some(SPeak {
        peak_hz: f,
        cog_hz: sf / sw,
        peak_at_edge: f - S_BAND.0 < EDGE_HZ || S_BAND.1 - f < EDGE_HZ,
    })
}

// ---------------------------------------------------------------------------------------------------------------
// Input quality
// ---------------------------------------------------------------------------------------------------------------

/// Fraction of samples at full scale (|x| >= 0.999 for samples normalised to +-1). A hard-clipped recording piles up
/// samples at the rail, so any value above a few 1e-4 means audible clipping; 16-bit full scale is 32767/32768 = 0.99997.
pub fn clip_fraction(x: &[f32]) -> f64 {
    if x.is_empty() {
        return 0.0;
    }
    x.iter().filter(|v| v.abs() >= 0.999).count() as f64 / x.len() as f64
}

/// Minimum silence for a noise-floor estimate (s): at 16 kHz, 0.1 s is 1600 samples, so the RMS of white noise has a
/// relative standard error of 1/sqrt(2 N) = 1.8% (0.15 dB).
pub const MIN_SILENCE_S: f64 = 0.1;

/// Signal-to-noise ratio in dB from the forced alignment: the noise power is the mean power of the samples the
/// aligner marked as silence (`noise`: sample ranges), the signal power the mean power of the phone segments
/// minus the noise power. This is the "known pauses" estimate of the plan (section 1, input quality); a blind
/// estimator such as WADA-SNR (Kim & Stern 2008) is the alternative where there is no alignment. `None` if the
/// silence is shorter than `MIN_SILENCE_S` or the speech is not above the noise.
pub fn snr_db(x: &[f32], fs: u32, speech: &[(usize, usize)], noise: &[(usize, usize)]) -> Option<f64> {
    let power = |r: &[(usize, usize)]| -> (f64, usize) {
        r.iter().fold((0.0, 0), |(s, n), &(a, b)| {
            let b = b.min(x.len());
            if a >= b {
                (s, n)
            } else {
                (s + x[a..b].iter().map(|v| (*v as f64).powi(2)).sum::<f64>(), n + b - a)
            }
        })
    };
    let (ps, ns) = power(speech);
    let (pn, nn) = power(noise);
    if (nn as f64) < MIN_SILENCE_S * fs as f64 || ns == 0 || pn <= 0.0 {
        return None;
    }
    let (ps, pn) = (ps / ns as f64, pn / nn as f64);
    if ps <= pn {
        return None;
    }
    Some(10.0 * ((ps - pn) / pn).log10())
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Lcg(u64);
    impl Lcg {
        fn gauss(&mut self) -> f64 {
            let mut s = 0.0;
            for _ in 0..12 {
                self.0 = self
                    .0
                    .wrapping_mul(6364136223846793005)
                    .wrapping_add(1442695040888963407);
                s += (self.0 >> 11) as f64 / (1u64 << 53) as f64;
            }
            s - 6.0
        }
    }

    fn tone_noise(f: f64, fs: u32, secs: f64) -> Vec<f64> {
        // narrow resonance: sum of sinusoids around f with random phases, deterministic
        let mut r = Lcg(7);
        let n = (secs * fs as f64) as usize;
        let ph: Vec<f64> = (0..9).map(|_| r.gauss()).collect();
        (0..n)
            .map(|i| {
                (0..9)
                    .map(|j| {
                        (2.0 * std::f64::consts::PI * (f + (j as f64 - 4.0) * 40.0) * i as f64 / fs as f64 + ph[j])
                            .sin()
                    })
                    .sum::<f64>()
                    + 0.05 * r.gauss()
            })
            .collect()
    }

    #[test]
    fn s_peak_finds_resonance() {
        let p = s_peak(&tone_noise(5200.0, 16000, 0.15), 16000).unwrap();
        assert!((p.peak_hz - 5200.0).abs() < 120.0, "{}", p.peak_hz);
        assert!((p.cog_hz - 5200.0).abs() < 300.0, "{}", p.cog_hz);
        assert!(!p.peak_at_edge);
        // same result for the same input
        assert_eq!(
            p.peak_hz,
            s_peak(&tone_noise(5200.0, 16000, 0.15), 16000).unwrap().peak_hz
        );
    }

    #[test]
    fn s_peak_edge_and_limits() {
        // fourth-difference noise: power rises towards Nyquist, so the in-band maximum is at the upper edge
        let mut r = Lcg(11);
        let mut d: Vec<f64> = (0..48000).map(|_| r.gauss()).collect();
        for _ in 0..4 {
            d = d.windows(2).map(|w| w[1] - w[0]).collect();
        }
        let p = s_peak(&d, 16000).unwrap();
        assert!(p.peak_at_edge && p.peak_hz > 6900.0, "{:?}", p);
        assert!(s_peak(&tone_noise(5000.0, 16000, 0.15), 8000).is_none()); // narrowband
        assert!(s_peak(&tone_noise(5000.0, 16000, 0.03), 16000).is_none()); // shorter than 40 ms
    }

    #[test]
    fn hull_of_square_with_interior_point() {
        let a = hull_area(&[[0.0, 0.0], [2.0, 0.0], [2.0, 2.0], [0.0, 2.0], [1.0, 1.0]]);
        assert!((a - 4.0).abs() < 1e-12);
    }

    fn tok(i: usize, f1: f64, f2: f64, d2: f64) -> TokenMeasure {
        TokenMeasure {
            norm_index: i,
            start: 0.0,
            f: [f1, f2, 2500.0],
            d: [0.0, d2, 0.0],
        }
    }

    #[test]
    fn vowel_space_is_scale_invariant_and_needs_tokens() {
        let base = [
            (0, 300.0, 2300.0),
            (1, 750.0, 1200.0),
            (2, 320.0, 900.0),
            (3, 550.0, 1600.0),
        ];
        let mk = |k: f64| -> Vec<TokenMeasure> {
            base.iter()
                .flat_map(|&(i, a, b)| (0..3).map(move |_| tok(i, a * k, b * k, 0.0)))
                .collect()
        };
        let (v1, v2) = (vowel_space(&mk(1.0), 4), vowel_space(&mk(1.2), 4));
        assert_eq!(v1.n_categories, 4);
        assert!((v1.dispersion - v2.dispersion).abs() < 1e-12 && (v1.hull_area - v2.hull_area).abs() < 1e-12);
        assert!(v1.dispersion > 0.2);
        // a category with two tokens does not count
        let mut t = mk(1.0);
        t.truncate(11);
        assert_eq!(vowel_space(&t, 4).n_categories, 3);
        assert!(vowel_space(&t[..6], 4).dispersion.is_nan());
    }

    #[test]
    fn normalised_f2_per_vowel() {
        let norms = vec![
            ("IY".to_string(), [300.0, 2300.0, 3000.0]),
            ("AA".to_string(), [750.0, 1200.0, 2500.0]),
        ];
        let toks = vec![
            tok(0, 300.0, 2300.0, 0.1),
            tok(0, 300.0, 2300.0, 0.3),
            tok(1, 750.0, 1200.0, -0.2),
        ];
        let (v, all) = normalised_f2(&toks, &norms);
        assert_eq!(v.len(), 2);
        assert!((v[0].f2_norm - 0.2).abs() < 1e-12 && v[0].n_tokens == 2 && v[0].label == "IY");
        assert!((all - 0.1).abs() < 1e-12);
    }

    #[test]
    fn quality_measures() {
        let mut r = Lcg(3);
        let x: Vec<f32> = (0..32000)
            .map(|i| {
                if i < 8000 {
                    0.01 * r.gauss() as f32
                } else {
                    0.3 * r.gauss() as f32 + 0.01 * r.gauss() as f32
                }
            })
            .collect();
        let snr = snr_db(&x, 16000, &[(8000, 32000)], &[(0, 8000)]).unwrap();
        assert!((snr - 29.5).abs() < 1.0, "{}", snr); // 20 log10(0.3 / 0.01) = 29.5
        assert!(snr_db(&x, 16000, &[(8000, 32000)], &[(0, 800)]).is_none());
        assert_eq!(clip_fraction(&[1.0, -1.0, 0.5, 0.2]), 0.5);
    }
}

// ---------------------------------------------------------------------------------------------------------------
// The model cues that need the aligned tokens, in one place for the app and the batch pipeline
// ---------------------------------------------------------------------------------------------------------------

/// Normalised F2, vowel-space spread and /s/ cues of one recording: what `vl_analyze` returns under `cues`, and what the batch pipeline
/// writes as `f2_norm_median`, `vowel_dispersion`, `vowel_hull_area`, `s_peak_hz_median`, `s_cog_hz_median`, `s_n_tokens`, `s_peak_edge_frac`.
#[derive(Clone, Debug)]
pub struct ModelCues {
    pub f2_norm_median: f64,
    pub vowel_dispersion: f64,
    pub vowel_hull_area: f64,
    pub vowel_n_categories: usize,
    pub s_peak_hz_median: f64,
    pub s_cog_hz_median: f64,
    pub s_n_tokens: usize,
    pub s_peak_edge_frac: f64,
}

/// `s_ivs`: the aligner's /s/ intervals in seconds (empty: the /s/ cues are NaN). Same slicing as the pipeline's `s_tokens`.
pub fn model_cues(tokens: &[TokenMeasure], norms: &[(String, [f64; 3])], pcm: &[f32], fs: u32, s_ivs: &[(f64, f64)]) -> ModelCues {
    let f2 = normalised_f2(tokens, norms);
    let space = vowel_space(tokens, norms.len());
    let x: Vec<f64> = if s_ivs.is_empty() { vec![] } else { pcm.iter().map(|&v| v as f64).collect() };
    let toks: Vec<SPeak> = s_ivs
        .iter()
        .filter_map(|&(a, b)| {
            let (a, b) = ((a * fs as f64) as usize, ((b * fs as f64) as usize).min(x.len()));
            if b > a {
                s_peak(&x[a..b], fs)
            } else {
                None
            }
        })
        .collect();
    let med = |f: fn(&SPeak) -> f64| median(&mut toks.iter().map(f).collect::<Vec<_>>());
    ModelCues {
        f2_norm_median: f2.1,
        vowel_dispersion: space.dispersion,
        vowel_hull_area: space.hull_area,
        vowel_n_categories: space.n_categories,
        s_peak_hz_median: med(|t| t.peak_hz),
        s_cog_hz_median: med(|t| t.cog_hz),
        s_n_tokens: toks.len(),
        s_peak_edge_frac: if toks.is_empty() { f64::NAN } else { toks.iter().filter(|t| t.peak_at_edge).count() as f64 / toks.len() as f64 },
    }
}
