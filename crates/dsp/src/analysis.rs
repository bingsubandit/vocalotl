//! End-to-end analysis: PCM + vowel intervals + vowel norms -> F0 summary, speaker scale, weight measures.

use crate::ceiling::{AveragedFitCriterion, CeilingCandidate, CeilingCriterion, TokenFit};
use crate::cpps::{cpps, Cpps, CppsSettings, TrendFit};
use crate::estimate::{bootstrap_draws, scale_with_ci, Residuals, ScaleResult};
use crate::f0::{track_f0, F0Track};
use crate::formants::{frame_times, Method, Tracker, CEILINGS};
use crate::json::{self, num, string, Value};
use crate::scale::median;
use crate::weight::{median_of, token_weight, FrameWeight};

#[derive(Clone, Debug)]
pub struct Interval {
    pub label: String,
    pub start: f64,
    pub end: f64,
}

#[derive(Clone, Debug)]
pub struct Request {
    pub intervals: Vec<Interval>,
    /// Vowel norms mu: label -> (F1, F2, F3) in Hz of the reference speaker (s = 1).
    pub norms: Vec<(String, [f64; 3])>,
    pub method: Method,
    pub order: usize,
    pub ceilings: Vec<f64>,
    pub n_boot: usize,
    pub seed: u64,
    pub min_dur: f64,
    /// The norms are the shipped ARPA norms (the request had none).
    pub default_norms: bool,
    /// Praat-compatible CPPS of the recording (`"cpps": false` skips it).
    pub cpps: bool,
    /// Trend fit of the CPPS: Praat's "Robust" (fast), "Robust slow" (its default) or "Least squares".
    pub cpps_fit: TrendFit,
    /// Put every frame's harmonic measures in the result (`"weight_frames": true`).
    pub weight_frames: bool,
    /// F0 statistics only over the frames in speech (`"gate_f0"`, default true); false gives the first version's all-frame statistics.
    pub gate_f0: bool,
    /// Speech intervals (s), for example the aligner's. Absent: the level rule of `checks::level_segments`.
    pub speech: Option<Vec<(f64, f64)>>,
    /// Pause intervals (s) the hum detector may use, for example the aligner's silence. Absent: the complement of the speech intervals
    /// (level rule when the speech is absent too).
    pub pauses: Option<Vec<(f64, f64)>>,
    /// The aligner's /s/ intervals (s), for the /s/ cues of `Analysis::model_cues`. Absent: those cues are NaN.
    pub s_intervals: Option<Vec<(f64, f64)>>,
    /// Audio the F0 tracker uses instead of the recording after hum removal, when the caller already removed the lines (the pipeline,
    /// per utterance, before the utterances are pooled). Same length as the recording.
    pub f0_pcm: Option<Vec<f32>>,
    /// The hum report of the caller that removed the lines itself (with `f0_pcm`), only reported back in the result.
    pub hum: Option<crate::hum::HumReport>,
    /// Put the per-frame gated F0 (Hz, 0 = not voiced, censored or outside speech) in the result (`"f0_track": true`).
    pub f0_track: bool,
    /// Resonance scale method (JSON key `scale_method`; the key `method` is the formant tracker): 1 = m0avg (default, the
    /// first-version output, unchanged); 2 = fuse, the BLUE blend of m0avg and HSTW (`docs/method-v2.md`), with m0avg falling back
    /// when fuse cannot be computed.
    pub scale_method: u32,
}

impl Default for Request {
    fn default() -> Self {
        Request {
            intervals: vec![],
            norms: vec![],
            method: Method::Dap,
            order: 10,
            ceilings: CEILINGS.to_vec(),
            n_boot: 100, // as in the benchmark that calibrated the 1.95 inflation (bench/m1v2.py)
            seed: 1,
            min_dur: 0.08,
            default_norms: false,
            cpps: true,
            cpps_fit: TrendFit::Robust,
            weight_frames: false,
            gate_f0: true,
            speech: None,
            pauses: None,
            s_intervals: None,
            f0_pcm: None,
            hum: None,
            f0_track: false,
            scale_method: 1,
        }
    }
}

impl Request {
    pub fn from_json(s: &str) -> Result<Request, String> {
        let v = json::parse(s)?;
        let mut r = Request::default();
        for iv in v.get("intervals").and_then(Value::as_arr).unwrap_or(&[]) {
            r.intervals.push(Interval {
                label: iv
                    .get("label")
                    .and_then(Value::as_str)
                    .ok_or("interval needs label")?
                    .to_string(),
                start: iv.get("start").and_then(Value::as_f64).ok_or("interval needs start")?,
                end: iv.get("end").and_then(Value::as_f64).ok_or("interval needs end")?,
            });
        }
        if let Some(Value::Obj(o)) = v.get("norms") {
            for (k, val) in o {
                let a = val.as_arr().ok_or("norm must be [F1,F2,F3]")?;
                if a.len() < 3 {
                    return Err("norm must be [F1,F2,F3]".into());
                }
                let f = |i: usize| a[i].as_f64().ok_or("norm values must be numbers");
                r.norms.push((k.clone(), [f(0)?, f(1)?, f(2)?]));
            }
        }
        if r.norms.is_empty() {
            r.norms = crate::norms::arpa_norms();
            r.default_norms = true;
        }
        if let Some(m) = v.get("method").and_then(Value::as_str) {
            r.method = Method::parse(m).ok_or("unknown method (lp, burg, dap)")?;
        }
        if let Some(x) = v.get("order").and_then(Value::as_f64) {
            r.order = x as usize;
        }
        if let Some(a) = v.get("ceilings").and_then(Value::as_arr) {
            r.ceilings = a.iter().filter_map(Value::as_f64).collect();
        }
        if let Some(x) = v.get("bootstrap").and_then(Value::as_f64) {
            r.n_boot = x as usize;
        }
        if let Some(x) = v.get("seed").and_then(Value::as_f64) {
            r.seed = x as u64;
        }
        if let Some(x) = v.get("min_dur").and_then(Value::as_f64) {
            r.min_dur = x;
        }
        if let Some(Value::Bool(b)) = v.get("cpps") {
            r.cpps = *b;
        }
        if let Some(Value::Bool(b)) = v.get("weight_frames") {
            r.weight_frames = *b;
        }
        if let Some(Value::Bool(b)) = v.get("gate_f0") {
            r.gate_f0 = *b;
        }
        if let Some(Value::Bool(b)) = v.get("f0_track") {
            r.f0_track = *b;
        }
        if let Some(x) = v.get("scale_method").and_then(Value::as_f64) {
            r.scale_method = match x as u32 {
                m @ (1 | 2) => m,
                _ => return Err("unknown scale_method (1 = m0avg, 2 = fuse)".into()),
            };
        }
        let pairs = |k: &str| -> Option<Vec<(f64, f64)>> {
            Some(
                v.get(k)?
                    .as_arr()?
                    .iter()
                    .filter_map(|p| {
                        let p = p.as_arr()?;
                        Some((p.first()?.as_f64()?, p.get(1)?.as_f64()?))
                    })
                    .collect(),
            )
        };
        r.speech = pairs("speech");
        r.pauses = pairs("pauses");
        r.s_intervals = pairs("s_intervals");
        if let Some(m) = v.get("cpps_fit").and_then(Value::as_str) {
            r.cpps_fit = match m {
                "robust" => TrendFit::Robust,
                "slow" | "robust_slow" => TrendFit::RobustSlow,
                "ls" | "least_squares" => TrendFit::LeastSquares,
                _ => return Err("unknown cpps_fit (robust, slow, ls)".into()),
            };
        }
        Ok(r)
    }
}

/// The parts of `[0, dur]` not covered by the (sorted, disjoint) intervals.
pub fn complement(iv: &[(f64, f64)], dur: f64) -> Vec<(f64, f64)> {
    let mut v = iv.to_vec();
    v.sort_by(|a, b| a.0.partial_cmp(&b.0).unwrap());
    let mut out = vec![];
    let mut t = 0.0;
    for (a, b) in v {
        if a > t {
            out.push((t, a));
        }
        t = t.max(b);
    }
    if dur > t {
        out.push((t, dur));
    }
    out
}

/// Per-frame F0 (Hz) at the frame centres of a token starting at `t0` in the recording.
pub fn token_f0(f0: &F0Track, t0: f64, dur: f64) -> Vec<f64> {
    let times = frame_times(dur);
    let v: Vec<f64> = times.iter().map(|t| f0.f0_at(t0 + t)).collect();
    let mut fin: Vec<f64> = v.iter().cloned().filter(|x| x.is_finite()).collect();
    let fallback = median(&mut fin);
    v.into_iter()
        .map(|x| if x.is_finite() { x } else { fallback })
        .collect()
}

/// One vowel token as measured at the chosen ceiling (the one with the largest weight in the scale estimate).
#[derive(Clone, Debug)]
pub struct TokenMeasure {
    /// Index into `Request::norms`.
    pub norm_index: usize,
    /// Start time of the token in the recording (s).
    pub start: f64,
    /// Median over the token's frames of F1, F2, F3 (Hz).
    pub f: [f64; 3],
    /// Median over the token's frames of log F_i minus log of the vowel norm mu_i(v), i = 1..3.
    pub d: [f64; 3],
}

pub struct Analysis {
    /// The m0avg scale (diagnostic) when `scale` holds the fuse reading (`scale_method` 2 and fuse computable); else None.
    pub scale_m0avg: Option<f64>,
    pub tokens: Vec<TokenMeasure>,
    /// The F0 statistics of the request: gated to speech over the hum-free audio (`gate_f0`), or over all frames.
    pub f0: crate::f0::F0Summary,
    /// The three variants of the dev evidence: all frames of the recording (first version), speech frames of the recording,
    /// speech frames after hum removal (equal to the second when no hum was found).
    pub f0_all: crate::f0::F0Summary,
    pub f0_gated_raw: crate::f0::F0Summary,
    pub f0_gated_clean: crate::f0::F0Summary,
    pub hum: crate::hum::HumReport,
    pub f0_track_hz: Option<Vec<f64>>,
    pub method: Method,
    pub criterion: &'static str,
    pub ceilings: Vec<f64>,
    pub scores: Vec<f64>,
    pub chosen_ceiling: f64,
    pub scale: ScaleResult,
    /// True when the request had no norms and the shipped ARPA norms were used.
    pub default_norms: bool,
    pub tokens_used: usize,
    pub tokens_skipped: usize,
    /// Formant frames solved (tokens x frames x ceilings).
    pub frames_tracked: usize,
    /// Median over all voiced vowel frames of H1 - H2, uncorrected (kept for compatibility).
    pub h1h2_db: f64,
    /// Median over tokens of the token-level Hillenbrand CPPS (not Praat's; see `weight.rs`).
    pub cpps_db: f64,
    pub weight_tokens: usize,
    /// Medians over voiced vowel frames (with formants) of H1*-H2*, H2*-H4*, H1*-A3* (Iseli-Alwan corrected).
    pub h1h2_star_db: f64,
    pub h2h4_star_db: f64,
    pub h1a3_star_db: f64,
    pub h2h4_db: f64,
    pub weight_frames_total: usize,
    pub weight_frames_corrected: usize,
    /// Frames with a finite H2*-H4* and with a finite H1*-A3* (A3 needs a peak near F3).
    pub weight_frames_h2h4_star: usize,
    pub weight_frames_h1a3_star: usize,
    /// Finite CPPS frames (2 ms step): inside the vowel intervals, and in the whole recording.
    pub cpps_frames_vowels: usize,
    pub cpps_frames_all: usize,
    /// Per-frame measures with the token's index and the frame time in the recording (only if requested).
    pub frames: Option<Vec<(usize, f64, FrameWeight)>>,
    /// Praat-compatible CPPS: mean over all frames of the recording, and over the frames inside the vowel intervals.
    pub cpps_all_db: f64,
    pub cpps_vowels_db: f64,
    pub cpps_fit: Option<TrendFit>,
    pub n_samples: usize,
    pub sample_rate: u32,
    /// Normalised F2, vowel dispersion and /s/ cues (`cues::model_cues`), computed here so the app and the pipeline share the code.
    pub model_cues: crate::cues::ModelCues,
}

const FUSE_MODELS: &str = include_str!("../../../data/m3b/models_real_dev.json");
/// Minimum token duration of the frozen fuse models (s).
const FUSE_MIN_DUR: f64 = 0.04;
/// Bootstrap draws of the fuse reading.
const FUSE_BOOT: usize = 100;

/// fuse (unweighted BLUE blend of m0avg and HSTW) of the recording: (log-scale reading, scale, 95% interval of the scale).
/// None when there are too few usable tokens, no HSTW fit or no finite bootstrap spread.
pub fn fuse_reading(pcm: &[f32], fs: u32, req: &Request) -> Option<(crate::m3b::Reading, f64, (f64, f64))> {
    fuse_reading_with(pcm, fs, req, None, &[])
}

/// [`fuse_reading`] with the F0 track of `pcm` and the formants of intervals that `analyze` already has (see `tokens::extract_tokens_with`).
fn fuse_reading_with(
    pcm: &[f32],
    fs: u32,
    req: &Request,
    f0: Option<&F0Track>,
    known: &[Option<crate::tokens::KnownFormants>],
) -> Option<(crate::m3b::Reading, f64, (f64, f64))> {
    let models = crate::m3b::Models::from_json(FUSE_MODELS).ok()?;
    // Unweighted fuse uses only label, start and end; the covariates (stress, aligner confidence, neighbour classes, utterance,
    // session, half) feed the weighted variant (fusew) only and stay at their unknown defaults.
    let ivs: Vec<crate::tokens::TokenIn> = req
        .intervals
        .iter()
        .map(|iv| crate::tokens::TokenIn {
            label: iv.label.clone(),
            start: iv.start,
            end: iv.end,
            stress: -1,
            conf: f64::NAN,
            prev: 0,
            next: 0,
            utt: 0,
            sess: 0,
            half: 0,
        })
        .collect();
    let toks = crate::tokens::extract_tokens_with(pcm, fs, &ivs, FUSE_MIN_DUR, f0, known);
    if toks.is_empty() {
        return None;
    }
    let refs: Vec<&crate::tokens::Token> = toks.iter().collect();
    let r = models.full_fuse(&refs, FUSE_BOOT, req.seed);
    let (l, a, b) = (r.lam, r.sd_m0, r.sd_hs);
    let var = l * l * a * a + (1.0 - l) * (1.0 - l) * b * b + 2.0 * l * (1.0 - l) * r.corr * a * b;
    if !(r.fuse.is_finite() && var.is_finite() && var >= 0.0) {
        return None;
    }
    let sd = var.sqrt();
    Some((r, r.fuse.exp(), ((r.fuse - 1.96 * sd).exp(), (r.fuse + 1.96 * sd).exp())))
}

pub fn analyze(pcm: &[f32], fs: u32, req: &Request, crit: &dyn CeilingCriterion) -> Analysis {
    let x: Vec<f64> = pcm.iter().map(|&v| v as f64).collect();
    let f0 = track_f0(&x, fs);
    let dur = pcm.len() as f64 / fs as f64;
    let (speech_iv, pause_iv): (Vec<(f64, f64)>, Vec<(f64, f64)>) = match (&req.speech, &req.pauses) {
        (Some(s), Some(p)) => (s.clone(), p.clone()),
        (Some(s), None) => (s.clone(), complement(s, dur)),
        (None, p) => {
            let (s, q) = crate::checks::level_segments(pcm, fs);
            (s, p.clone().unwrap_or(q))
        }
    };
    let mask = crate::f0::speech_mask(f0.f0.len(), f0.hop, &speech_iv);
    let hum = if req.f0_pcm.is_some() {
        req.hum.clone().unwrap_or_else(crate::hum::HumReport::none)
    } else {
        crate::hum::detect(pcm, fs, &pause_iv)
    };
    let clean_own: Option<Vec<f32>> = if req.f0_pcm.is_none() && hum.found() {
        Some(crate::hum::remove(pcm, fs, &hum))
    } else {
        None
    };
    let clean_pcm: Option<&[f32]> = req.f0_pcm.as_deref().or(clean_own.as_deref());
    // The hum-free audio is very often the recording itself (no hum found): the same samples give the same track, so track once.
    let clean_is_raw = clean_pcm.map_or(false, |c| {
        c.len() == pcm.len() && c.iter().zip(pcm).all(|(a, b)| a.to_bits() == b.to_bits())
    });
    let f0_clean_own: Option<F0Track> = match clean_pcm {
        Some(c) if !clean_is_raw => Some(track_f0(&c.iter().map(|&v| v as f64).collect::<Vec<_>>(), fs)),
        _ => None,
    };
    let f0_clean: Option<&F0Track> = match clean_pcm {
        Some(_) if clean_is_raw => Some(&f0),
        _ => f0_clean_own.as_ref(),
    };
    let f0_all = f0.summary();
    let f0_gated_raw = f0.summary_gated(&mask);
    let f0_gated_clean = f0_clean.map_or_else(|| f0_gated_raw.clone(), |t| t.summary_gated(&mask));
    let f0_track_hz = if req.f0_track {
        let t = f0_clean.unwrap_or(&f0);
        Some(
            t.f0.iter()
                .enumerate()
                .map(|(i, &v)| if mask.get(i).copied().unwrap_or(false) { v } else { 0.0 })
                .collect(),
        )
    } else {
        None
    };
    let mut segs: Vec<(usize, f64, &[f64])> = Vec::new(); // (norm index, start time, samples)
    let mut skipped = 0;
    for iv in &req.intervals {
        let ni = crate::norms::find(&req.norms, &iv.label);
        let (a, b) = (
            (iv.start * fs as f64) as usize,
            ((iv.end * fs as f64) as usize).min(x.len()),
        );
        match ni {
            Some(ni) if iv.end - iv.start >= req.min_dur && b > a => segs.push((ni, iv.start, &x[a..b])),
            _ => skipped += 1,
        }
    }
    let lmu: Vec<[f64; 3]> = req
        .norms
        .iter()
        .map(|(_, m)| [m[0].ln(), m[1].ln(), m[2].ln()])
        .collect();
    let mut tracker = Tracker::default();
    let f0s: Vec<Vec<f64>> = segs
        .iter()
        .map(|(_, t0, s)| token_f0(&f0, *t0, s.len() as f64 / fs as f64))
        .collect();
    let cands: Vec<CeilingCandidate> = req
        .ceilings
        .iter()
        .map(|&c| CeilingCandidate {
            ceiling: c,
            tokens: segs
                .iter()
                .zip(&f0s)
                .map(|((ni, _, s), f0f)| {
                    let track = tracker.track(s, fs, c, req.method, req.order, f0f);
                    let m = lmu[*ni];
                    let d = track
                        .f
                        .iter()
                        .flat_map(|f| (0..3).map(move |k| f[k].ln() - m[k]))
                        .collect();
                    TokenFit { vowel: *ni, track, d }
                })
                .collect(),
        })
        .collect();
    let resid: Residuals = cands
        .iter()
        .map(|c| c.tokens.iter().map(|t| t.d.as_slice()).collect())
        .collect();
    let draws = bootstrap_draws(segs.len(), req.n_boot, req.seed);
    let scale = scale_with_ci(crit, &resid, &draws);
    let best = scale.estimate.best;
    let mut scale = scale;
    let mut criterion = crit.name();
    let mut scale_m0avg = None;
    if req.scale_method == 2 {
        // Intervals this analysis tracked at the same five ceilings with the same method and order: the fuse reading needs the same
        // formants of the same segments (same F0 frames), so it takes them from here instead of tracking again.
        let known: Vec<Option<crate::tokens::KnownFormants>> =
            if req.method == Method::Dap && req.order == 10 && req.ceilings.as_slice() == CEILINGS.as_slice() {
                let mut seg_of: Vec<Option<usize>> = vec![None; req.intervals.len()];
                let mut j = 0;
                for (k, iv) in req.intervals.iter().enumerate() {
                    let (a, b) = ((iv.start * fs as f64) as usize, ((iv.end * fs as f64) as usize).min(x.len()));
                    if crate::norms::find(&req.norms, &iv.label).is_some() && iv.end - iv.start >= req.min_dur && b > a {
                        seg_of[k] = Some(j);
                        j += 1;
                    }
                }
                seg_of
                    .iter()
                    .map(|sj| {
                        sj.map(|j| {
                            cands
                                .iter()
                                .map(|c| {
                                    c.tokens[j].track.f.iter().map(|f| [f[0] as f32, f[1] as f32, f[2] as f32]).collect()
                                })
                                .collect()
                        })
                    })
                    .collect()
            } else {
                vec![]
            };
        if let Some((_, s, ci)) = fuse_reading_with(pcm, fs, req, Some(&f0), &known) {
            scale_m0avg = Some(scale.s);
            // The fuse interval comes straight from the bootstrap, with no m0avg inflation (inflation 1, raw = reported).
            scale.s = s;
            scale.ci = ci;
            scale.ci_raw = ci;
            scale.inflation = 1.0;
            criterion = "fuse";
        }
    }
    let mut c = Vec::new();
    let mut all_frames: Vec<FrameWeight> = Vec::new();
    let mut listed: Vec<(usize, f64, FrameWeight)> = Vec::new();
    let mut nw = 0;
    for (i, (_, t0, s)) in segs.iter().enumerate() {
        let tr = cands.get(best).map(|cd| (&cd.tokens[i].track, cd.ceiling));
        if let Some(w) = token_weight(s, fs, *t0, &f0, tr) {
            nw += 1;
            if w.cpps_db.is_finite() {
                c.push(w.cpps_db);
            }
            for fw in &w.frames {
                all_frames.push(*fw);
                if req.weight_frames {
                    listed.push((i, *t0 + fw.t, *fw));
                }
            }
        }
    }
    let tokens: Vec<TokenMeasure> = cands
        .get(best)
        .map(|c| {
            c.tokens
                .iter()
                .zip(&segs)
                .filter(|(t, _)| !t.track.f.is_empty())
                .map(|(t, (ni, t0, _))| {
                    let col = |k: usize| -> f64 {
                        median(
                            &mut t
                                .track
                                .f
                                .iter()
                                .map(|f| f[k])
                                .filter(|v| v.is_finite())
                                .collect::<Vec<_>>(),
                        )
                    };
                    let dcol = |k: usize| -> f64 {
                        median(
                            &mut t
                                .d
                                .iter()
                                .skip(k)
                                .step_by(3)
                                .cloned()
                                .filter(|v| v.is_finite())
                                .collect::<Vec<_>>(),
                        )
                    };
                    TokenMeasure {
                        norm_index: *ni,
                        start: *t0,
                        f: [col(0), col(1), col(2)],
                        d: [dcol(0), dcol(1), dcol(2)],
                    }
                })
                .collect()
        })
        .unwrap_or_default();
    let ivs: Vec<(f64, f64)> = segs
        .iter()
        .map(|(_, t0, s)| (*t0, *t0 + s.len() as f64 / fs as f64))
        .collect();
    let pr: Option<Cpps> = if req.cpps {
        let st = CppsSettings {
            fit: req.cpps_fit,
            ..CppsSettings::default()
        };
        cpps(&x, fs, &st)
    } else {
        None
    };
    let tokens_for_cues = tokens.clone();
    Analysis {
        scale_m0avg,
        tokens,
        f0: if req.gate_f0 { f0_gated_clean.clone() } else { f0_all.clone() },
        f0_all,
        f0_gated_raw,
        f0_gated_clean,
        hum,
        f0_track_hz,
        method: req.method,
        criterion,
        ceilings: req.ceilings.clone(),
        scores: scale.estimate.scores.clone(),
        chosen_ceiling: req.ceilings.get(best).copied().unwrap_or(f64::NAN),
        scale,
        default_norms: req.default_norms,
        tokens_used: segs.len(),
        tokens_skipped: skipped,
        frames_tracked: cands
            .iter()
            .map(|c| c.tokens.iter().map(|t| t.track.f.len()).sum::<usize>())
            .sum(),
        h1h2_db: median_of(&all_frames, FrameWeight::h1h2),
        cpps_db: median(&mut c),
        weight_tokens: nw,
        h1h2_star_db: median_of(&all_frames, FrameWeight::h1h2_star),
        h2h4_star_db: median_of(&all_frames, FrameWeight::h2h4_star),
        h1a3_star_db: median_of(&all_frames, FrameWeight::h1a3_star),
        h2h4_db: median_of(&all_frames, FrameWeight::h2h4),
        weight_frames_total: all_frames.len(),
        weight_frames_corrected: all_frames
            .iter()
            .filter(|f| f.h1_star.is_finite() && f.h2_star.is_finite())
            .count(),
        weight_frames_h2h4_star: all_frames.iter().filter(|f| f.h2h4_star().is_finite()).count(),
        weight_frames_h1a3_star: all_frames.iter().filter(|f| f.h1a3_star().is_finite()).count(),
        cpps_frames_vowels: pr.as_ref().map_or(0, |p| p.count_within(&ivs)),
        cpps_frames_all: pr.as_ref().map_or(0, |p| p.cpp_db.iter().filter(|c| c.is_finite()).count()),
        frames: if req.weight_frames { Some(listed) } else { None },
        cpps_all_db: pr.as_ref().map_or(f64::NAN, |p| p.cpps_db),
        cpps_vowels_db: pr.as_ref().map_or(f64::NAN, |p| p.mean_within(&ivs)),
        cpps_fit: pr.as_ref().map(|_| req.cpps_fit),
        n_samples: pcm.len(),
        sample_rate: fs,
        model_cues: crate::cues::model_cues(&tokens_for_cues, &req.norms, pcm, fs, req.s_intervals.as_deref().unwrap_or(&[])),
    }
}

/// One F0 summary as a JSON object (`track`: the per-frame F0 in Hz, 1 decimal, when requested).
pub fn f0_json(f: &crate::f0::F0Summary, track: Option<&[f64]>) -> String {
    format!(
        "{{\"median_hz\":{},\"median_st_re100\":{},\"p90_st_re100\":{},\"sd_st\":{},\"voiced_frac\":{},\"n_voiced\":{},\"n_uncensored\":{},\"creak_frac\":{},\"hum_frac\":{}{}}}",
        num(f.median_hz),
        num(f.median_st),
        num(f.p90_st),
        num(f.sd_st),
        num(f.voiced_frac),
        f.n_voiced,
        f.n_uncensored,
        num(f.creak_frac),
        num(f.hum_frac),
        match track {
            None => String::new(),
            Some(t) => format!(
                ",\"track\":[{}]",
                t.iter().map(|v| format!("{v:.1}")).collect::<Vec<_>>().join(",")
            ),
        }
    )
}

impl Analysis {
    /// The result JSON: the analysis (`to_json_base`) plus the model cues of `cues::model_cues` under `cues`.
    pub fn to_json(&self) -> String {
        let mut s = self.to_json_base();
        let c = &self.model_cues;
        s.pop();
        s.push_str(&format!(
            ",\"cues\":{{\"f2_norm_median\":{},\"vowel_dispersion\":{},\"vowel_hull_area\":{},\"vowel_n_categories\":{},\"s_peak_hz_median\":{},\"s_cog_hz_median\":{},\"s_n_tokens\":{},\"s_peak_edge_frac\":{}}}}}",
            num(c.f2_norm_median),
            num(c.vowel_dispersion),
            num(c.vowel_hull_area),
            c.vowel_n_categories,
            num(c.s_peak_hz_median),
            num(c.s_cog_hz_median),
            c.s_n_tokens,
            num(c.s_peak_edge_frac)
        ));
        s
    }

    fn to_json_base(&self) -> String {
        let f = &self.f0;
        format!(
            concat!(
                "{{\"duration_s\":{},\"sample_rate\":{},",
                "\"f0\":{},\"f0_variants\":{{\"all_raw\":{},\"gated_raw\":{},\"gated_clean\":{}}},\"hum\":{},",
                "\"formants\":{{\"method\":{},\"criterion\":{},\"ceilings\":[{}],\"scores\":[{}],\"ceiling\":{},",
                "\"scale\":{},{}\"scale_ci95\":[{},{}],\"scale_ci95_raw\":[{},{}],\"ci_inflation\":{},\"ceiling_weights\":[{}],\"n_eff_ceilings\":{},\"norms\":{},\"tokens_used\":{},\"tokens_skipped\":{},\"frames_tracked\":{},\"n_values\":{}}},",
                "\"weight\":{{\"h1h2_db_uncorrected\":{},\"cpps_db\":{},\"n_tokens\":{},",
                "\"h1h2_star_db\":{},\"h2h4_star_db\":{},\"h1a3_star_db\":{},\"h2h4_db_uncorrected\":{},",
                "\"n_frames\":{},\"n_frames_corrected\":{},\"formant_ceiling_hz\":{},\"correction\":{},",
                "\"n_frames_h2h4_star\":{},\"n_frames_h1a3_star\":{},",
                "\"cpps_praat_vowels_db\":{},\"cpps_praat_all_db\":{},\"cpps_praat_vowels_frames\":{},\"cpps_praat_all_frames\":{},\"cpps_praat_fit\":{}{}}}}}"
            ),
            num(self.n_samples as f64 / self.sample_rate as f64),
            self.sample_rate,
            f0_json(f, self.f0_track_hz.as_deref()),
            f0_json(&self.f0_all, None),
            f0_json(&self.f0_gated_raw, None),
            f0_json(&self.f0_gated_clean, None),
            self.hum.to_json(),
            string(self.method.name()),
            string(self.criterion),
            self.ceilings.iter().map(|v| num(*v)).collect::<Vec<_>>().join(","),
            self.scores.iter().map(|v| num(*v)).collect::<Vec<_>>().join(","),
            num(self.chosen_ceiling),
            num(self.scale.s),
            match self.scale_m0avg {
                Some(v) => format!("\"scale_m0avg\":{},", num(v)),
                None => String::new(),
            },
            num(self.scale.ci.0),
            num(self.scale.ci.1),
            num(self.scale.ci_raw.0),
            num(self.scale.ci_raw.1),
            num(self.scale.inflation),
            self.scale
                .estimate
                .weights
                .iter()
                .map(|v| num(*v))
                .collect::<Vec<_>>()
                .join(","),
            num(self.scale.estimate.n_eff),
            string(if self.default_norms {
                crate::norms::PROVENANCE
            } else {
                "request"
            }),
            self.tokens_used,
            self.tokens_skipped,
            self.frames_tracked,
            self.scale.n_values,
            num(self.h1h2_db),
            num(self.cpps_db),
            self.weight_tokens,
            num(self.h1h2_star_db),
            num(self.h2h4_star_db),
            num(self.h1a3_star_db),
            num(self.h2h4_db),
            self.weight_frames_total,
            self.weight_frames_corrected,
            num(self.chosen_ceiling),
            string("iseli-alwan-2007-z"),
            self.weight_frames_h2h4_star,
            self.weight_frames_h1a3_star,
            num(self.cpps_vowels_db),
            num(self.cpps_all_db),
            self.cpps_frames_vowels,
            self.cpps_frames_all,
            match self.cpps_fit {
                Some(TrendFit::Robust) => string("robust"),
                Some(TrendFit::RobustSlow) => string("robust_slow"),
                Some(TrendFit::LeastSquares) => string("least_squares"),
                None => "null".to_string(),
            },
            match &self.frames {
                None => String::new(),
                Some(fr) => format!(
                    ",\"frames\":[{}]",
                    fr.iter()
                        .map(|(i, t, f)| format!(
                            "{{\"token\":{},\"t\":{},\"f0\":{},\"h1h2\":{},\"h2h4\":{},\"h1h2_star\":{},\"h2h4_star\":{},\"h1a3_star\":{}}}",
                            i,
                            num(*t),
                            num(f.f0),
                            num(f.h1h2()),
                            num(f.h2h4()),
                            num(f.h1h2_star()),
                            num(f.h2h4_star()),
                            num(f.h1a3_star())
                        ))
                        .collect::<Vec<_>>()
                        .join(",")
                ),
            },
        )
    }
}

/// JSON in, JSON out, default criterion (`m0avg`). Errors come back as `{"error": "..."}`.
pub fn analyze_json(pcm: &[f32], fs: u32, request: &str) -> String {
    match Request::from_json(request) {
        Ok(r) => analyze(pcm, fs, &r, &AveragedFitCriterion).to_json(),
        Err(e) => format!("{{\"error\":{}}}", string(&e)),
    }
}
