//! pYIN-style F0 tracker (de Cheveigne and Kawahara 2002; Mauch and Dixon 2014): YIN difference function with
//! cumulative mean normalisation, a distribution over threshold-dependent trough candidates, and a Viterbi
//! search over pitch bins plus an unvoiced state. Reports a voicing probability per frame.
//!
//! Output F0 is in Hz; summary statistics are in semitones re 100 Hz (`12 log2(f / 100)`).

use crate::resample::resample_to;
use crate::scale::{median, percentile};

pub const F0_MIN: f64 = 60.0;
pub const F0_MAX: f64 = 500.0;
/// Frames at or below this F0 are left-censored (creak or tracker lock at the floor): the tracker cannot report below `F0_MIN`, so a value within
/// one semitone of it is an observation of "at or below the floor", not a measurement (the usual treatment of readings at an instrument limit).
/// `F0_MIN * 2^(1/12)` = 63.57 Hz. Derivation and the dev-set check: data/validation/README.md, "Item 8".
pub const F0_CENSOR_HZ: f64 = F0_MIN * 1.059_463_094_359_295_3;
/// Least uncensored voiced time (s) for an F0 cue: the same minimum as the recording check `checks::MIN_VOICE_S`, so one rule for users and corpora.
pub const MIN_F0_VOICED_S: f64 = crate::checks::MIN_VOICE_S;
const FS_TRACK: u32 = 8000;
const BIN_ST: f64 = 0.2; // pitch-bin width (semitones); the output F0 is the exact candidate frequency inside the bin
const MAX_RATE_OCT_S: f64 = 35.92; // librosa's default maximum pitch transition rate
const SWITCH_PROB: f64 = 0.01;
const N_THRESH: usize = 100;
const BOLTZMANN: f64 = 2.0;
const NO_TROUGH_PROB: f64 = 0.01;

#[derive(Clone, Debug, Default)]
pub struct F0Track {
    /// Hop between frames (s); frame i is centred at i * hop.
    pub hop: f64,
    /// F0 in Hz per frame (0 = unvoiced).
    pub f0: Vec<f64>,
    /// Probability that the frame is voiced (sum of candidate probabilities).
    pub voiced_prob: Vec<f64>,
}

#[derive(Clone, Debug)]
pub struct F0Summary {
    pub median_hz: f64,
    pub median_st: f64,
    /// 90th percentile of voiced F0, semitones re 100 Hz.
    pub p90_st: f64,
    /// Standard deviation of voiced F0 in semitones (variability).
    pub sd_st: f64,
    pub voiced_frac: f64,
    /// Voiced frames, censored ones included.
    pub n_voiced: usize,
    /// Voiced frames above `F0_CENSOR_HZ`: the frames the median, p90 and sd are computed from.
    pub n_uncensored: usize,
    /// Share of voiced frames at or below `F0_CENSOR_HZ` (creak or floor lock), left out of the F0 statistics. When the summary is gated
    /// to speech (`summary_gated`) this is the share among the voiced frames inside speech: creak.
    pub creak_frac: f64,
    /// Gated summaries only: share of the frames outside speech (pauses) that the tracker called voiced at or below `F0_CENSOR_HZ`.
    /// Mains hum in a pause is tracked as a steady voiced signal at the floor (50 and 60 Hz are below the tracker's floor, its
    /// sub-harmonic 60 Hz line sits at it), which is what this counts. 0 for ungated summaries.
    pub hum_frac: f64,
}

impl F0Summary {
    /// The F0 statistics become NaN when the uncensored voiced time (`n_uncensored` frames of `hop` s) is under `min_s`
    /// (`MIN_F0_VOICED_S`): too little steady voice for a cue. Counts and fractions are kept.
    pub fn blank_below(mut self, hop: f64, min_s: f64) -> F0Summary {
        if (self.n_uncensored as f64) * hop < min_s {
            self.median_hz = f64::NAN;
            self.median_st = f64::NAN;
            self.p90_st = f64::NAN;
            self.sd_st = f64::NAN;
        }
        self
    }
}

pub fn hz_to_st(f: f64) -> f64 {
    12.0 * (f / 100.0).log2()
}

fn beta_pdf_weights() -> Vec<f64> {
    // Beta(2, 18) pdf at the threshold grid, normalised to sum to 1 (a discrete prior over thresholds).
    let th: Vec<f64> = (1..=N_THRESH).map(|i| i as f64 / N_THRESH as f64).collect();
    let w: Vec<f64> = th.iter().map(|&t| t * (1.0 - t).powi(17)).collect();
    let s: f64 = w.iter().sum();
    w.iter().map(|v| v / s).collect()
}

/// Candidate (lag, cmnd height) troughs of one frame.
fn troughs(cmnd: &[f64], tau_min: usize) -> Vec<(f64, f64)> {
    let mut out = Vec::new();
    for t in tau_min.max(1)..cmnd.len() - 1 {
        if cmnd[t] < cmnd[t - 1] && cmnd[t] <= cmnd[t + 1] {
            let (a, b, c) = (cmnd[t - 1], cmnd[t], cmnd[t + 1]);
            let den = a - 2.0 * b + c;
            let off = if den.abs() > 1e-12 { 0.5 * (a - c) / den } else { 0.0 };
            out.push((t as f64 + off.clamp(-1.0, 1.0), b));
        }
    }
    out
}

/// `a . seg[t0 + i ..]` for four consecutive lags `t0 .. t0 + 4` at once: the same four-accumulator sums, in the same order, as
/// `lpc::dot(a, &seg[t0 + t ..])` for each lag `t` (`a.len()` a multiple of 4), but sixteen independent chains instead of four.
fn dot_4_lags(a: &[f64], seg: &[f64], t0: usize) -> [f64; 4] {
    let w = a.len();
    let bs = [&seg[t0..t0 + w], &seg[t0 + 1..t0 + 1 + w], &seg[t0 + 2..t0 + 2 + w], &seg[t0 + 3..t0 + 3 + w]];
    let mut acc = [[0.0f64; 4]; 4];
    for c in 0..w / 4 {
        for l in 0..4 {
            let av = a[c * 4 + l];
            for t in 0..4 {
                acc[t][l] += av * bs[t][c * 4 + l];
            }
        }
    }
    [0, 1, 2, 3].map(|t| acc[t][0] + acc[t][1] + acc[t][2] + acc[t][3])
}

/// (max, index of its first occurrence) of `v` (non-empty) by four independent running maxima, equal to the sequential scan with a
/// strict `>` update (the earliest index among equal maxima wins; NaN never wins).
fn first_argmax(v: &[f64]) -> (f64, usize) {
    let mut best = [f64::NEG_INFINITY; 4];
    let mut at = [usize::MAX; 4];
    for (i, &x) in v.iter().enumerate() {
        let l = i & 3;
        if x > best[l] {
            best[l] = x;
            at[l] = i;
        }
    }
    let (mut m, mut arg) = (f64::NEG_INFINITY, usize::MAX);
    for l in 0..4 {
        if at[l] != usize::MAX && (arg == usize::MAX || best[l] > m || (best[l] == m && at[l] < arg)) {
            m = best[l];
            arg = at[l];
        }
    }
    (m, arg)
}

pub fn track_f0(pcm: &[f64], fs: u32) -> F0Track {
    let x = if fs == FS_TRACK {
        pcm.to_vec()
    } else {
        resample_to(pcm, fs, FS_TRACK)
    };
    let sr = FS_TRACK as f64;
    let hop = 80usize; // 10 ms
    let tau_max = (sr / F0_MIN).ceil() as usize + 1;
    let tau_min = (sr / F0_MAX).floor() as usize;
    let w = 400usize; // integration window (50 ms)
    let nfr = x.len() / hop + 1;
    let n_bins = ((12.0 * (F0_MAX / F0_MIN).log2()) / BIN_ST).ceil() as usize + 1;
    let beta = beta_pdf_weights();
    let thresholds: Vec<f64> = (1..=N_THRESH).map(|i| i as f64 / N_THRESH as f64).collect();
    // beta[ti] * (1 - e^-B), the Boltzmann rank weights e^(-B rank) and the normalisers 1 - e^(-B n): functions of the threshold index, the
    // rank and the count only, so computed once (the same expressions as in the frame loop they replace)
    let bc1: Vec<f64> = beta.iter().map(|b| b * (1.0 - (-BOLTZMANN).exp())).collect();
    const MAX_TROUGHS: usize = 128;
    let e_rank: Vec<f64> = (0..MAX_TROUGHS).map(|r| (-BOLTZMANN * r as f64).exp()).collect();
    let norm_n: Vec<f64> = (0..MAX_TROUGHS).map(|n| (1.0 - (-BOLTZMANN * n as f64).exp()).max(1e-300)).collect();
    // observation: candidate probability per bin, per frame (sparse)
    let mut cand: Vec<Vec<(usize, f64, f64)>> = Vec::with_capacity(nfr);
    let mut vprob = Vec::with_capacity(nfr);
    let mut d = vec![0.0; tau_max + 1];
    let mut e_lag = vec![0.0; tau_max + 1];
    let mut cmnd = vec![1.0; tau_max + 1];
    let mut seg = vec![0.0; w + tau_max];
    for fi in 0..nfr {
        let start = (fi * hop) as isize - (w / 2) as isize;
        let seg_len = w + tau_max;
        if start >= 0 && (start as usize) + seg_len <= x.len() {
            seg.copy_from_slice(&x[start as usize..start as usize + seg_len]);
        } else {
            for (j, v) in seg.iter_mut().enumerate() {
                let i = start + j as isize;
                *v = if i >= 0 && (i as usize) < x.len() { x[i as usize] } else { 0.0 };
            }
        }
        let energy: f64 = seg[..w].iter().map(|v| v * v).sum();
        let mut probs: Vec<(usize, f64, f64)> = Vec::new();
        if energy > 1e-10 * w as f64 {
            // d(tau) = E(0..w) + E(tau..tau+w) - 2 r(tau), energies by running sum, r by dot product
            let mut run_e: f64 = energy;
            let e0 = energy;
            for tau in 1..=tau_max {
                run_e += seg[w + tau - 1] * seg[w + tau - 1] - seg[tau - 1] * seg[tau - 1];
                e_lag[tau] = run_e;
            }
            let mut tau = 1;
            while tau + 3 <= tau_max {
                let r = dot_4_lags(&seg[..w], &seg, tau);
                for t in 0..4 {
                    d[tau + t] = (e0 + e_lag[tau + t] - 2.0 * r[t]).max(0.0);
                }
                tau += 4;
            }
            while tau <= tau_max {
                d[tau] = (e0 + e_lag[tau] - 2.0 * crate::lpc::dot(&seg[..w], &seg[tau..tau + w])).max(0.0);
                tau += 1;
            }
            cmnd[0] = 1.0;
            let mut run = 0.0;
            for tau in 1..=tau_max {
                run += d[tau];
                cmnd[tau] = if run > 0.0 { d[tau] * tau as f64 / run } else { 1.0 };
            }
            let tr = troughs(&cmnd[..tau_max + 1], tau_min);
            let tr: Vec<(f64, f64)> = tr
                .into_iter()
                .filter(|(lag, _)| sr / lag >= F0_MIN && sr / lag <= F0_MAX)
                .collect();
            if !tr.is_empty() {
                let mut p = vec![0.0; tr.len()];
                for (ti, &th) in thresholds.iter().enumerate() {
                    let n = tr.iter().filter(|t| t.1 < th).count();
                    if n == 0 {
                        continue;
                    }
                    let norm = if n < MAX_TROUGHS { norm_n[n] } else { (1.0 - (-BOLTZMANN * n as f64).exp()).max(1e-300) };
                    let mut rank = 0usize;
                    for (k, t) in tr.iter().enumerate() {
                        if t.1 < th {
                            let er = if rank < MAX_TROUGHS { e_rank[rank] } else { (-BOLTZMANN * rank as f64).exp() };
                            p[k] += bc1[ti] * er / norm;
                            rank += 1;
                        }
                    }
                }
                let gmin = (0..tr.len())
                    .min_by(|&a, &b| tr[a].1.partial_cmp(&tr[b].1).unwrap())
                    .unwrap();
                let below_min: f64 = thresholds
                    .iter()
                    .zip(&beta)
                    .filter(|(&th, _)| th <= tr[gmin].1)
                    .map(|(_, b)| *b)
                    .sum();
                p[gmin] += NO_TROUGH_PROB * below_min;
                for (k, &(lag, _)) in tr.iter().enumerate() {
                    let f = sr / lag;
                    let bin = (12.0 * (f / F0_MIN).log2() / BIN_ST)
                        .round()
                        .clamp(0.0, (n_bins - 1) as f64) as usize;
                    probs.push((bin, p[k], f));
                }
            }
        }
        let tot: f64 = probs.iter().map(|p| p.1).sum::<f64>().min(1.0);
        vprob.push(tot);
        cand.push(probs);
    }
    // Viterbi over n_bins voiced states plus ONE unvoiced state (the unvoiced pitch bin carries no information, so
    // librosa's per-bin unvoiced states are collapsed: every V<->U transition costs SWITCH and the unvoiced emission is (1-p)/n_bins, as in the per-bin chain).
    let maxd = ((MAX_RATE_OCT_S * 12.0 * (hop as f64 / sr)) / BIN_ST).round() as isize;
    let tri: Vec<f64> = (0..=maxd).map(|k| (maxd + 1 - k) as f64).collect();
    let trisum: f64 = tri[0] + 2.0 * tri[1..].iter().sum::<f64>();
    let ltri: Vec<f64> = tri.iter().map(|t| (t / trisum).ln()).collect();
    let (lstay, lswitch) = ((1.0 - SWITCH_PROB).ln(), SWITCH_PROB.ln());
    let lenter = lswitch + ltri[0];
    let u = n_bins; // index of the unvoiced state
    let ns = n_bins + 1;
    // ltri over the signed distance -maxd..=maxd
    let lt: Vec<f64> = (-maxd..=maxd).map(|k| ltri[k.unsigned_abs()]).collect();
    let mut delta = vec![f64::NEG_INFINITY; ns];
    let mut back: Vec<u16> = Vec::with_capacity(nfr * ns);
    let mut best_f: Vec<f64> = Vec::with_capacity(nfr * n_bins); // exact candidate frequency of the best candidate per bin
    let ln_empty = (0.0f64 + 1e-12).ln(); // a bin without candidates
    let obs = |fi: usize, out: &mut Vec<f64>, bf: &mut Vec<f64>, bp: &mut Vec<f64>| {
        out.clear();
        out.resize(ns, 0.0);
        bf.clear();
        bf.resize(n_bins, 0.0);
        bp.clear();
        bp.resize(n_bins, 0.0);
        for &(b, p, f) in &cand[fi] {
            out[b] += p;
            if p > bp[b] {
                bp[b] = p;
                bf[b] = f;
            }
        }
        out[u] = (1.0 - vprob[fi]).max(0.0) / n_bins as f64;
        for v in out.iter_mut() {
            *v = if *v == 0.0 { ln_empty } else { (*v + 1e-12).ln() };
        }
    };
    let mut o = Vec::new();
    let mut bf = Vec::new();
    let mut bp_scratch = Vec::new();
    obs(0, &mut o, &mut bf, &mut bp_scratch);
    for s in 0..ns {
        delta[s] = o[s] - (ns as f64).ln();
    }
    back.extend(std::iter::repeat(0u16).take(ns));
    best_f.extend_from_slice(&bf);
    let mut nd = vec![0.0; ns];
    let mut dl = vec![0.0; n_bins];
    let mut tmp = vec![0.0; n_bins.max(2 * maxd as usize + 1)];
    for fi in 1..nfr {
        obs(fi, &mut o, &mut bf, &mut bp_scratch);
        for pb in 0..n_bins {
            dl[pb] = delta[pb] + lstay;
        }
        let from_u = delta[u] + lenter;
        for b in 0..n_bins as isize {
            let lo = (b - maxd).max(0);
            let hi = (b + maxd).min(n_bins as isize - 1);
            // v(pb) = delta[pb] + lstay + ltri[|pb - b|], pb = lo..=hi, after the entry from the unvoiced state
            let len = (hi - lo + 1) as usize;
            let (dls, lts) = (&dl[lo as usize..=hi as usize], &lt[(lo - b + maxd) as usize..(hi - b + maxd + 1) as usize]);
            for ((t, &a), &c) in tmp[..len].iter_mut().zip(dls).zip(lts) {
                *t = a + c;
            }
            let (m, at) = first_argmax(&tmp[..len]);
            let (best, arg) = if m > from_u { (m, (lo as usize + at) as u16) } else { (from_u, u as u16) };
            nd[b as usize] = best + o[b as usize];
            back.push(arg);
        }
        let from_voiced = delta[u] + lstay + ltri[0];
        for pb in 0..n_bins {
            tmp[pb] = delta[pb] + lswitch + ltri[0];
        }
        let (m, at) = first_argmax(&tmp[..n_bins]);
        let (best, arg) = if m > from_voiced { (m, at as u16) } else { (from_voiced, u as u16) };
        nd[u] = best + o[u];
        back.push(arg);
        delta.copy_from_slice(&nd);
        best_f.extend_from_slice(&bf);
    }
    let mut s = (0..ns)
        .max_by(|&a, &b| delta[a].partial_cmp(&delta[b]).unwrap())
        .unwrap();
    let mut path = vec![0usize; nfr];
    for fi in (0..nfr).rev() {
        path[fi] = s;
        s = back[fi * ns + s] as usize;
    }
    let f0 = path
        .iter()
        .enumerate()
        .map(|(fi, &s)| {
            if s < n_bins {
                let f = best_f[fi * n_bins + s];
                if f > 0.0 {
                    f
                } else {
                    F0_MIN * 2f64.powf(s as f64 * BIN_ST / 12.0)
                }
            } else {
                0.0
            }
        })
        .collect();
    F0Track {
        hop: hop as f64 / sr,
        f0,
        voiced_prob: vprob,
    }
}

impl F0Track {
    /// F0 (Hz) at time t by linear interpolation between voiced frames (clamped at the ends, as `np.interp`);
    /// NaN if the track has no voiced frame in [t0, t1].
    pub fn f0_at(&self, t: f64) -> f64 {
        let pos = t / self.hop;
        let i = pos.floor() as isize;
        let get = |k: isize| -> Option<f64> {
            if k >= 0 && (k as usize) < self.f0.len() && self.f0[k as usize] > 0.0 {
                Some(self.f0[k as usize])
            } else {
                None
            }
        };
        match (get(i), get(i + 1)) {
            (Some(a), Some(b)) => a + (pos - i as f64) * (b - a),
            (Some(a), None) if pos - (i as f64) < 0.5 => a,
            (None, Some(b)) if (i as f64 + 1.0) - pos < 0.5 => b,
            _ => f64::NAN,
        }
    }

    /// Statistics over all frames (the first version of the pipeline tables): every voiced frame counts, in speech or in a pause.
    pub fn summary(&self) -> F0Summary {
        self.summary_of(&self.f0, 0.0)
    }

    /// Statistics over the frames inside speech only. `speech[i]` says whether frame `i` (centred at `i * hop`) is in speech; frames
    /// beyond the mask count as pauses. The share of voiced-at-the-floor frames among the frames outside speech is `hum_frac`.
    pub fn summary_gated(&self, speech: &[bool]) -> F0Summary {
        let inside = |i: usize| speech.get(i).copied().unwrap_or(false);
        let gated: Vec<f64> = self
            .f0
            .iter()
            .enumerate()
            .filter(|(i, _)| inside(*i))
            .map(|(_, f)| *f)
            .collect();
        let (mut n_pause, mut n_pause_floor) = (0usize, 0usize);
        for (i, f) in self.f0.iter().enumerate() {
            if !inside(i) {
                n_pause += 1;
                if *f > 0.0 && *f <= F0_CENSOR_HZ {
                    n_pause_floor += 1;
                }
            }
        }
        let hum = if n_pause > 0 { n_pause_floor as f64 / n_pause as f64 } else { 0.0 };
        self.summary_of(&gated, hum)
    }

    fn summary_of(&self, f0: &[f64], hum_frac: f64) -> F0Summary {
        let n_voiced = f0.iter().filter(|f| **f > 0.0).count();
        let mut v: Vec<f64> = f0.iter().cloned().filter(|f| *f > F0_CENSOR_HZ).collect();
        let n = v.len();
        let mut st: Vec<f64> = v.iter().map(|f| hz_to_st(*f)).collect();
        let mean = st.iter().sum::<f64>() / n.max(1) as f64;
        let sd = (st.iter().map(|s| (s - mean).powi(2)).sum::<f64>() / n.max(1) as f64).sqrt();
        F0Summary {
            median_hz: median(&mut v),
            median_st: median(&mut st.clone()),
            p90_st: percentile(&mut st, 90.0),
            sd_st: if n > 0 { sd } else { f64::NAN },
            voiced_frac: n_voiced as f64 / f0.len().max(1) as f64,
            n_voiced,
            n_uncensored: n,
            creak_frac: if n_voiced > 0 { (n_voiced - n) as f64 / n_voiced as f64 } else { 0.0 },
            hum_frac,
        }
    }
}

#[cfg(test)]
mod censor_tests {
    use super::*;

    fn track(f0: Vec<f64>) -> F0Track {
        let n = f0.len();
        F0Track { hop: 0.01, f0, voiced_prob: vec![1.0; n] }
    }

    #[test]
    fn frames_within_a_semitone_of_the_floor_are_censored() {
        let mut f = vec![0.0; 10];
        f.extend(vec![62.0; 20]); // floor lock
        f.extend(vec![63.5; 5]); // still within one semitone (63.57 Hz)
        f.extend(vec![200.0; 75]);
        let s = track(f).summary();
        assert_eq!(s.n_voiced, 100);
        assert_eq!(s.n_uncensored, 75);
        assert!((s.creak_frac - 0.25).abs() < 1e-12);
        assert!((s.median_hz - 200.0).abs() < 1e-9, "median {}", s.median_hz);
        assert!((s.voiced_frac - 100.0 / 110.0).abs() < 1e-12);
    }

    #[test]
    fn clean_tracks_are_unchanged() {
        let f: Vec<f64> = (0..300).map(|i| 100.0 + i as f64 % 40.0).collect();
        let s = track(f.clone()).summary();
        let mut v = f;
        assert_eq!(s.median_hz, median(&mut v));
        assert_eq!(s.creak_frac, 0.0);
        assert_eq!(s.n_uncensored, s.n_voiced);
    }

    #[test]
    fn too_little_steady_voice_gives_no_f0_cue() {
        let mut f = vec![62.0; 500];
        f.extend(vec![180.0; 150]); // 1.5 s uncensored
        let s = track(f).summary().blank_below(0.01, MIN_F0_VOICED_S);
        assert!(s.median_hz.is_nan() && s.p90_st.is_nan() && s.sd_st.is_nan());
        assert!(s.creak_frac > 0.7 && s.n_uncensored == 150);
        let mut g = vec![62.0; 500];
        g.extend(vec![180.0; 250]);
        assert!(track(g).summary().blank_below(0.01, MIN_F0_VOICED_S).median_hz > 100.0);
    }
}

/// Frame mask from time intervals (s): `mask[i]` is true when the frame centre `i * hop` lies in one of them.
pub fn speech_mask(n_frames: usize, hop: f64, intervals: &[(f64, f64)]) -> Vec<bool> {
    let mut m = vec![false; n_frames];
    for &(a, b) in intervals {
        let i0 = (a / hop).ceil().max(0.0) as usize;
        let i1 = ((b / hop).floor().max(-1.0) + 1.0) as usize;
        for i in i0..i1.min(n_frames) {
            m[i] = true;
        }
    }
    m
}

#[cfg(test)]
mod gate_tests {
    use super::*;

    fn track(f0: Vec<f64>) -> F0Track {
        let n = f0.len();
        F0Track { hop: 0.01, f0, voiced_prob: vec![1.0; n] }
    }

    #[test]
    fn hum_in_pauses_is_split_from_creak_in_speech() {
        // 100 frames of pause locked at 61 Hz (hum), 200 frames of speech: 20 creak at 62 Hz and 180 voiced at 150 Hz, 100 pause again
        let mut f = vec![61.0; 100];
        f.extend(vec![62.0; 20]);
        f.extend(vec![150.0; 180]);
        f.extend(vec![0.0; 50]);
        f.extend(vec![61.0; 50]);
        let t = track(f);
        let mask = speech_mask(t.f0.len(), t.hop, &[(1.0, 3.0 - 0.005)]);
        assert_eq!(mask.iter().filter(|m| **m).count(), 200);
        let g = t.summary_gated(&mask);
        assert_eq!(g.n_voiced, 200);
        assert_eq!(g.n_uncensored, 180);
        assert!((g.creak_frac - 0.1).abs() < 1e-12);
        assert!((g.hum_frac - 150.0 / 200.0).abs() < 1e-12, "{}", g.hum_frac);
        assert!((g.median_hz - 150.0).abs() < 1e-9);
        // the ungated summary sees 150 + 20 locked frames among 350 voiced... and is dragged
        let a = t.summary();
        assert_eq!(a.n_voiced, 350);
        assert!((a.creak_frac - 170.0 / 350.0).abs() < 1e-12);
        assert_eq!(a.hum_frac, 0.0);
    }

    #[test]
    fn mask_from_intervals_uses_frame_centres() {
        let m = speech_mask(10, 0.01, &[(0.025, 0.055)]);
        assert_eq!(m, vec![false, false, false, true, true, true, false, false, false, false]);
        assert!(speech_mask(5, 0.01, &[]).iter().all(|b| !b));
    }
}
