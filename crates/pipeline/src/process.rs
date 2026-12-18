//! One utterance: wav + transcript -> alignment -> intervals -> measurement; one speaker: pooled over utterances.

use crate::text::{build_graph, Dict, CLASSES, CLASS_S};
use crate::wav;
use std::panic::{catch_unwind, AssertUnwindSafe};
use vocalotl_align::{cnn::Model, decode};
use vocalotl_dsp::analysis::{analyze, Analysis, Interval, Request};
use vocalotl_dsp::ceiling::AveragedFitCriterion;
use vocalotl_dsp::cues::{self, SPeak};
use vocalotl_dsp::json::{num, string};
use vocalotl_dsp::resample::resample_to;
use vocalotl_dsp::scale::{median, percentile};

pub const FS: u32 = 16000;
/// Frame t of the aligner starts at T0 + HOP t (crates/align/train/common.py).
const T0: f64 = 0.0075;
const HOP: f64 = 0.010;
/// Seconds of silence put between utterances when a speaker's utterances are pooled.
const GAP_S: f64 = 0.5;
/// Hop of the F0 track (crates/dsp/src/f0.rs: 80 samples at 8 kHz).
const F0_HOP_S: f64 = 0.01;
const MIN_DUR_FRAMES: usize = 4; // aligner d (decode::Params::strict(0.5, 4)), states per phone
const VOWELS: [&str; 10] = ["aa", "ae", "ah", "ao", "eh", "er", "ih", "iy", "uh", "uw"];

pub struct Config {
    pub n_boot: usize,
    pub seed: u64,
    /// Synthetic recording conditions for the hum-injection experiment (`--synth-*`): never set for corpus extraction.
    pub synth: Option<Synth>,
    /// Resonance scale method passed to `analyze` (`--scale-method`): 1 = m0avg (default), 2 = fuse. Utterance and speaker lines both use it;
    /// the speaker line runs `analyze` once on the concatenated audio and intervals of all its utterances, so method 2 fuses on all the
    /// speaker's tokens (it is not an average of utterance fuses).
    pub scale_method: u32,
}

/// A recording made from a trimmed corpus utterance for the F0-gating experiment (docs/research/f0-gating-hum.md): `pad_s` of room
/// tone (white noise at `noise_db` dBFS rms) before and after the utterance, so that the pauses the hum detector needs exist, and,
/// when `mains` is set, a hum of that fundamental added after the alignment (the aligner sees the clean padded audio, so the intervals
/// are the same in every condition). The hum has four harmonics with the relative `shape` (amplitude of harmonic 1 = 1), total level
/// `level_db` dBFS rms, random phases (fixed by the utterance name), and a frequency wandering by +-`WANDER_HZ` at 0.1 Hz.
#[derive(Clone, Debug)]
pub struct Synth {
    pub pad_s: f64,
    pub noise_db: f64,
    pub mains: Option<f64>,
    pub level_db: f64,
    pub shape: [f64; 4],
}

const WANDER_HZ: f64 = 0.05;

struct Lcg(u64);
impl Lcg {
    fn next_f64(&mut self) -> f64 {
        self.0 = self.0.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (self.0 >> 11) as f64 / (1u64 << 53) as f64
    }
    fn gauss(&mut self) -> f64 {
        (0..12).map(|_| self.next_f64()).sum::<f64>() - 6.0
    }
}

fn name_seed(s: &str) -> u64 {
    s.bytes().fold(1469598103934665603u64, |h, b| (h ^ b as u64).wrapping_mul(1099511628211))
}

fn pad_room_tone(pcm: &mut Vec<f32>, syn: &Synth, seed: u64) {
    let n = (syn.pad_s * FS as f64).round() as usize;
    let amp = 10f64.powf(syn.noise_db / 20.0);
    let mut g = Lcg(seed ^ 0x9e3779b97f4a7c15);
    let mut out: Vec<f32> = (0..n).map(|_| (amp * g.gauss()) as f32).collect();
    out.extend(pcm.iter());
    out.extend((0..n).map(|_| (amp * g.gauss()) as f32));
    *pcm = out;
}

fn add_hum(pcm: &mut [f32], syn: &Synth, mains: f64, seed: u64) {
    let mut g = Lcg(seed ^ 0x2545f4914f6cdd1d);
    let phases: Vec<f64> = (0..4).map(|_| 2.0 * std::f64::consts::PI * g.next_f64()).collect();
    let p2: f64 = syn.shape.iter().map(|a| a * a / 2.0).sum();
    let scale = 10f64.powf(syn.level_db / 20.0) / p2.sqrt(); // total rms = 10^(level/20)
    for (i, v) in pcm.iter_mut().enumerate() {
        let t = i as f64 / FS as f64;
        let ph = 2.0 * std::f64::consts::PI * mains * t
            + 2.0 * std::f64::consts::PI * WANDER_HZ * (1.0 - (2.0 * std::f64::consts::PI * 0.1 * t).cos())
                / (2.0 * std::f64::consts::PI * 0.1);
        let mut h = 0.0;
        for k in 0..4 {
            h += syn.shape[k] * ((k + 1) as f64 * ph + phases[k]).sin();
        }
        *v += (scale * h) as f32;
    }
}

pub struct UttIn {
    pub corpus: String,
    pub speaker: String,
    pub utt: String,
    pub wav: std::path::PathBuf,
    pub text: String,
    /// Pass-through labels from the manifest (for example sex); never used by the measurements.
    pub meta: Vec<(String, String)>,
}

#[derive(Default, Clone)]
struct AlignStats {
    mode: &'static str,
    n_words_text: usize,
    n_words_graph: usize,
    n_oov: usize,
    n_words_found: usize,
    phone_conf_mean: f64,
    vowel_conf_mean: f64,
    vowel_conf_p10: f64,
    word_conf_median: f64,
    garbage_frac: f64,
    n_vowel_intervals: usize,
}

/// A vowel interval with the covariates of the M3b token weights (stress comes from the dictionary later).
pub struct RawVowel {
    pub label: String,
    pub start: f64,
    pub end: f64,
    pub conf: f64,
    pub word: String,
    pub var: usize,
    pub phone: usize,
    pub prev: u8,
    pub next: u8,
}

struct Aligned {
    raw: Vec<RawVowel>,
    pcm: Vec<f32>,
    /// `pcm` with the mains lines removed (a copy when no hum was found): the audio the F0 tracker sees.
    pcm_f0: Vec<f32>,
    hum: vocalotl_dsp::hum::HumReport,
    native_rate: u32,
    clip_frac: f64,
    peak: f64,
    vowels: Vec<Interval>,
    s_ivs: Vec<(f64, f64)>,
    speech: Vec<(usize, usize)>,
    noise: Vec<(usize, usize)>,
    stats: AlignStats,
}

fn t_of(frame: u32) -> f64 {
    T0 + HOP * frame as f64
}

fn align_one(model: &Model, dict: &Dict, u: &UttIn, synth: Option<&Synth>) -> Result<Aligned, String> {
    let bytes = std::fs::read(&u.wav).map_err(|e| format!("cannot read audio: {e}"))?;
    let w = wav::parse(&bytes).map_err(|e| format!("audio: {e}"))?;
    let mut pcm: Vec<f32> = if w.rate == FS {
        w.samples.clone()
    } else {
        let x: Vec<f64> = w.samples.iter().map(|&v| v as f64).collect();
        resample_to(&x, w.rate, FS).into_iter().map(|v| v as f32).collect()
    };
    let seed = name_seed(&format!("{}/{}", u.speaker, u.utt));
    if let Some(syn) = synth {
        pad_room_tone(&mut pcm, syn, seed);
    }
    let g = build_graph(&u.text, dict);
    if g.n_words_text == 0 {
        return Err("empty transcript".into());
    }
    if g.words.is_empty() {
        return Err("no transcript word in the dictionary".into());
    }
    let (t, lp) = model.posteriors(&pcm);
    let min_frames: usize = g
        .graph
        .iter()
        .map(|v| v.iter().map(|p| p.len()).min().unwrap_or(0))
        .sum::<usize>()
        * MIN_DUR_FRAMES;
    if t < min_frames {
        return Err(format!(
            "audio too short for the transcript ({t} frames, at least {min_frames} needed)"
        ));
    }
    // Strict forced alignment (the benchmarked mode) when every word is known; with unknown words left out of
    // the graph the robust graph is used, so that the audio of an unknown word is garbage rather than being squeezed
    // into its neighbours.
    let (params, mode) = if g.oov.is_empty() {
        (decode::Params::strict(0.5, 4), "strict")
    } else {
        (decode::Params::robust(0.5, 4), "robust")
    };
    let comp = decode::compile(&g.graph, params.d);
    let al = decode::align(&comp, &params, &lp, t, model.ncls, &model.log_prior);
    if al.visits.is_empty() {
        return Err("no alignment (no word found)".into());
    }
    let (mut vowels, mut s_ivs, mut speech, mut noise) = (vec![], vec![], vec![], vec![]);
    let (mut conf_all, mut conf_v, mut garb) = (vec![], vec![], 0u32);
    let to_s = |f: u32| (t_of(f) * FS as f64).round().max(0.0) as usize;
    for s in &al.segs {
        let n = (s.end - s.start) as u32;
        match s.kind {
            0 => noise.push((to_s(s.start), to_s(s.end))),
            1 => garb += n,
            _ => {
                speech.push((to_s(s.start), to_s(s.end)));
                conf_all.push(s.conf_post as f64);
                let cls = g.graph[s.word as usize][s.var as usize][s.phone as usize];
                let name = CLASSES[cls as usize];
                let (a, b) = (t_of(s.start), t_of(s.end));
                if cls == CLASS_S {
                    s_ivs.push((a, b));
                } else if VOWELS.contains(&name) {
                    conf_v.push(s.conf_post as f64);
                    vowels.push(Interval {
                        label: name.to_uppercase(),
                        start: a,
                        end: b,
                    });
                }
            }
        }
    }
    let ctx_of = |k: usize| -> u8 {
        // 0 none (garbage), 1 vowel, 2 stop, 3 fricative, 4 nasal, 5 liquid, 6 glide, 7 pause (silence or the utterance edge)
        match al.segs.get(k) {
            None => 7,
            Some(s) if s.kind == 0 => 7,
            Some(s) if s.kind == 1 => 0,
            Some(s) => match CLASSES[g.graph[s.word as usize][s.var as usize][s.phone as usize] as usize] {
                "aa" | "ae" | "ah" | "ao" | "aw" | "ay" | "eh" | "er" | "ey" | "ih" | "iy" | "ow" | "oy" | "uh"
                | "uw" => 1,
                "b" | "d" | "g" | "k" | "p" | "t" => 2,
                "f" | "v" | "th" | "dh" | "s" | "z" | "sh" | "zh" | "hh" | "ch" | "jh" => 3,
                "m" | "n" | "ng" => 4,
                "l" | "r" => 5,
                _ => 6,
            },
        }
    };
    let mut raw = vec![];
    for (k, s) in al.segs.iter().enumerate() {
        if s.kind == 2 {
            let cls = g.graph[s.word as usize][s.var as usize][s.phone as usize];
            if VOWELS.contains(&CLASSES[cls as usize]) {
                raw.push(RawVowel {
                    label: CLASSES[cls as usize].to_uppercase(),
                    start: t_of(s.start),
                    end: t_of(s.end),
                    conf: s.conf_post as f64,
                    word: g.words[s.word as usize].clone(),
                    var: s.var as usize,
                    phone: s.phone as usize,
                    prev: if k == 0 { 7 } else { ctx_of(k - 1) },
                    next: ctx_of(k + 1),
                });
            }
        }
    }
    let mut wc: Vec<f64> = al.visits.iter().map(|v| v.conf_mean as f64).collect();
    let mean = |v: &[f64]| {
        if v.is_empty() {
            f64::NAN
        } else {
            v.iter().sum::<f64>() / v.len() as f64
        }
    };
    let stats = AlignStats {
        mode,
        n_words_text: g.n_words_text,
        n_words_graph: g.words.len(),
        n_oov: g.oov.len(),
        n_words_found: al.visits.len(),
        phone_conf_mean: mean(&conf_all),
        vowel_conf_mean: mean(&conf_v),
        vowel_conf_p10: percentile(&mut conf_v.clone(), 10.0),
        word_conf_median: median(&mut wc),
        garbage_frac: garb as f64 / t as f64,
        n_vowel_intervals: vowels.len(),
    };
    if let Some(syn) = synth {
        if let Some(m) = syn.mains {
            add_hum(&mut pcm, syn, m, seed);
        }
    }
    // Mains hum in this utterance's pauses (the aligner's silence), removed once here for the F0 tracker (and the speaker pool).
    let pauses: Vec<(f64, f64)> = noise
        .iter()
        .map(|&(a, b)| (a as f64 / FS as f64, b as f64 / FS as f64))
        .collect();
    let hum = vocalotl_dsp::hum::detect(&pcm, FS, &pauses);
    let pcm_f0 = vocalotl_dsp::hum::remove(&pcm, FS, &hum);
    Ok(Aligned {
        raw,
        pcm,
        pcm_f0,
        hum,
        native_rate: w.rate,
        clip_frac: w.clip_frac,
        peak: w.peak,
        vowels,
        s_ivs,
        speech,
        noise,
        stats,
    })
}

struct Measured {
    a: Analysis,
    f2: (Vec<cues::VowelF2>, f64),
    space: cues::VowelSpace,
    snr: Option<f64>,
}

#[derive(Clone)]
struct STok {
    peak: SPeak,
}

fn s_tokens(pcm: &[f32], ivs: &[(f64, f64)]) -> Vec<STok> {
    let x: Vec<f64> = pcm.iter().map(|&v| v as f64).collect();
    ivs.iter()
        .filter_map(|&(a, b)| {
            let (a, b) = ((a * FS as f64) as usize, ((b * FS as f64) as usize).min(x.len()));
            if b > a {
                cues::s_peak(&x[a..b], FS).map(|peak| STok { peak })
            } else {
                None
            }
        })
        .collect()
}

fn measure(
    pcm: &[f32],
    pcm_f0: &[f32],
    hum: &vocalotl_dsp::hum::HumReport,
    vowels: &[Interval],
    speech: &[(usize, usize)],
    noise: &[(usize, usize)],
    cfg: &Config,
) -> Result<Measured, String> {
    let secs = |v: &[(usize, usize)]| -> Vec<(f64, f64)> {
        v.iter().map(|&(a, b)| (a as f64 / FS as f64, b as f64 / FS as f64)).collect()
    };
    let mut req = Request {
        intervals: vowels.to_vec(),
        n_boot: cfg.n_boot,
        seed: cfg.seed,
        // the F0 statistics are gated to the aligner's speech (not its silence or garbage) over the hum-free audio
        speech: Some(secs(speech)),
        pauses: Some(secs(noise)),
        f0_pcm: Some(pcm_f0.to_vec()),
        hum: Some(hum.clone()),
        scale_method: cfg.scale_method,
        ..Request::default()
    };
    req.norms = vocalotl_dsp::norms::arpa_norms();
    req.default_norms = true;
    let a = catch_unwind(AssertUnwindSafe(|| analyze(pcm, FS, &req, &AveragedFitCriterion)))
        .map_err(|e| format!("analysis panicked: {}", panic_msg(&e)))?;
    if a.tokens_used == 0 {
        return Err("no vowel token long enough for the formant tracker".into());
    }
    let f2 = cues::normalised_f2(&a.tokens, &req.norms);
    let space = cues::vowel_space(&a.tokens, req.norms.len());
    let snr = cues::snr_db(pcm, FS, speech, noise);
    Ok(Measured { a, f2, space, snr })
}

fn panic_msg(e: &Box<dyn std::any::Any + Send>) -> String {
    e.downcast_ref::<&str>()
        .map(|s| s.to_string())
        .or_else(|| e.downcast_ref::<String>().cloned())
        .unwrap_or_else(|| "unknown".into())
}

fn med(v: impl Iterator<Item = f64>) -> f64 {
    median(&mut v.collect::<Vec<_>>())
}

fn obj(fields: Vec<(&str, String)>) -> String {
    format!(
        "{{{}}}",
        fields
            .iter()
            .map(|(k, v)| format!("{}:{}", string(k), v))
            .collect::<Vec<_>>()
            .join(",")
    )
}

fn versions(scale_method: u32) -> String {
    obj(vec![
        ("schema", string(crate::SCHEMA)),
        ("pipeline", string(crate::VERSION)),
        ("align", string(vocalotl_align::VERSION)),
        ("dsp", string(vocalotl_dsp::VERSION)),
        ("git", string(crate::GIT_SHA)),
        ("scale_method", scale_method.to_string()),
    ])
}

fn head(kind: &str, u: &UttIn, with_utt: bool, scale_method: u32) -> Vec<(&'static str, String)> {
    let mut h = vec![
        ("kind", string(kind)),
        ("corpus", string(&u.corpus)),
        ("speaker", string(&u.speaker)),
    ];
    if with_utt {
        h.push(("utt", string(&u.utt)));
    }
    h.push((
        "meta",
        obj(u.meta.iter().map(|(k, v)| (k.as_str(), string(v))).collect()),
    ));
    h.push(("version", versions(scale_method)));
    h
}

fn failed(kind: &str, u: &UttIn, with_utt: bool, reason: &str, scale_method: u32) -> String {
    let mut h = head(kind, u, with_utt, scale_method);
    h.push(("status", string("failed")));
    h.push(("reason", string(reason)));
    obj(h)
}

/// Hum columns of a line: the share of the recordings in which hum was found (0 or 1 for an utterance; NaN when no pause held a
/// whole analysis block), the mains frequency and the level of the lines (dBFS) among those.
struct HumCols {
    found_frac: f64,
    mains_hz: f64,
    level_db: f64,
}

fn hum_cols(r: &vocalotl_dsp::hum::HumReport) -> HumCols {
    HumCols {
        found_frac: if r.n_blocks == 0 { f64::NAN } else if r.found() { 1.0 } else { 0.0 },
        mains_hz: r.mains_hz.unwrap_or(f64::NAN),
        level_db: r.level_db,
    }
}

/// `f0` fills the first-version `f0_*` columns (all frames, censored at the floor); `g` the gated and hum-free `f0g_*` columns
/// (v2.1: F0 over the frames inside the aligner's speech, after hum removal; `f0g_creak_frac` = creak in speech, `f0g_hum_frac` =
/// share of pause frames tracked as voiced at the floor in the raw audio) and `h` the `hum_*` columns.
fn cues_json(
    m: &Measured,
    st: &[STok],
    f0: &vocalotl_dsp::f0::F0Summary,
    g: &vocalotl_dsp::f0::F0Summary,
    h: &HumCols,
    scale_method: u32,
) -> String {
    let sc = &m.a.scale;
    let by_vowel = format!(
        "{{{}}}",
        m.f2.0
            .iter()
            .map(|v| format!(
                "{}:{{\"n\":{},\"median\":{}}}",
                string(&v.label),
                v.n_tokens,
                num(v.f2_norm)
            ))
            .collect::<Vec<_>>()
            .join(",")
    );
    let edge = if st.is_empty() {
        f64::NAN
    } else {
        st.iter().filter(|t| t.peak.peak_at_edge).count() as f64 / st.len() as f64
    };
    let mut fields = vec![
        ("f0_median_hz", num(f0.median_hz)),
        ("f0_median_st_re100", num(f0.median_st)),
        ("f0_p90_st_re100", num(f0.p90_st)),
        ("f0_sd_st", num(f0.sd_st)),
        ("f0_voiced_frac", num(f0.voiced_frac)),
        ("f0_creak_frac", num(f0.creak_frac)),
        ("f0_uncensored_frames", f0.n_uncensored.to_string()),
        ("f0g_median_hz", num(g.median_hz)),
        ("f0g_median_st_re100", num(g.median_st)),
        ("f0g_p90_st_re100", num(g.p90_st)),
        ("f0g_sd_st", num(g.sd_st)),
        ("f0g_voiced_frac", num(g.voiced_frac)),
        ("f0g_creak_frac", num(g.creak_frac)),
        // creak in speech of the raw audio is measured on the clean track; the hum share is the raw track's (what the hum did)
        ("f0g_hum_frac", num(m.a.f0_gated_raw.hum_frac)),
        ("f0g_uncensored_frames", g.n_uncensored.to_string()),
        ("hum_found_frac", num(h.found_frac)),
        ("hum_mains_hz", num(h.mains_hz)),
        ("hum_level_db", num(h.level_db)),
        ("scale", num(sc.s)),
        ("scale_ci95", format!("[{},{}]", num(sc.ci.0), num(sc.ci.1))),
        ("scale_ceiling_hz", num(m.a.chosen_ceiling)),
        ("f2_norm_median", num(m.f2.1)),
        ("f2_norm_by_vowel", by_vowel),
        ("s_peak_hz_median", num(med(st.iter().map(|t| t.peak.peak_hz)))),
        ("s_cog_hz_median", num(med(st.iter().map(|t| t.peak.cog_hz)))),
        ("s_n_tokens", st.len().to_string()),
        ("s_peak_edge_frac", num(edge)),
        ("vowel_dispersion", num(m.space.dispersion)),
        ("vowel_hull_area", num(m.space.hull_area)),
        ("vowel_n_categories", m.space.n_categories.to_string()),
    ];
    // scale method 2 only: which criterion the scale comes from (fuse, or m0avg when fuse could not be computed) and the m0avg value
    if scale_method != 1 {
        let at = fields.iter().position(|(k, _)| *k == "scale_ci95").unwrap() + 1;
        let mut extra = vec![("criterion", string(m.a.criterion))];
        if let Some(v) = m.a.scale_m0avg {
            extra.push(("scale_m0avg", num(v)));
        }
        fields.splice(at..at, extra);
    }
    obj(fields)
}

fn quality_json(
    m: &Measured,
    s: &AlignStats,
    dur: f64,
    speech_s: f64,
    clip: f64,
    peak: f64,
    rate: u32,
    n_s_int: usize,
) -> String {
    obj(vec![
        ("duration_s", num(dur)),
        ("speech_s", num(speech_s)),
        ("native_rate", rate.to_string()),
        ("n_vowel_tokens", m.a.tokens_used.to_string()),
        ("n_vowel_intervals", s.n_vowel_intervals.to_string()),
        ("n_s_intervals", n_s_int.to_string()),
        ("n_words_text", s.n_words_text.to_string()),
        ("n_words_graph", s.n_words_graph.to_string()),
        ("n_words_found", s.n_words_found.to_string()),
        ("n_oov", s.n_oov.to_string()),
        ("align_mode", string(s.mode)),
        ("phone_conf_mean", num(s.phone_conf_mean)),
        ("vowel_conf_mean", num(s.vowel_conf_mean)),
        ("vowel_conf_p10", num(s.vowel_conf_p10)),
        ("word_conf_median", num(s.word_conf_median)),
        ("garbage_frac", num(s.garbage_frac)),
        ("snr_db", m.snr.map_or("null".into(), num)),
        ("clip_frac", num(clip)),
        ("peak_abs", num(peak)),
    ])
}

/// Result of one utterance: the JSON line and, when it succeeded, the aligned data kept for the speaker pool.
pub struct UttOut {
    pub line: String,
    aligned: Option<Aligned>,
}

impl UttOut {
    /// Whether the utterance was aligned and measured ("usable": it enters the speaker or session pool).
    pub fn ok(&self) -> bool {
        self.aligned.is_some()
    }
    /// Sampling rate of the file before the resampling to 16 kHz.
    pub fn native_rate(&self) -> Option<u32> {
        self.aligned.as_ref().map(|a| a.native_rate)
    }
    /// The 16 kHz audio and the aligned vowel intervals (label, start s, end s) of a usable utterance (research binaries only).
    pub fn audio_and_vowels(&self) -> Option<(&[f32], Vec<(String, f64, f64)>)> {
        self.aligned
            .as_ref()
            .map(|a| (a.pcm.as_slice(), a.vowels.iter().map(|v| (v.label.clone(), v.start, v.end)).collect()))
    }
}

pub fn process_utt(model: &Model, dict: &Dict, u: &UttIn, cfg: &Config) -> UttOut {
    let r = catch_unwind(AssertUnwindSafe(|| -> Result<(String, Aligned), String> {
        let al = align_one(model, dict, u, cfg.synth.as_ref())?;
        let m = measure(&al.pcm, &al.pcm_f0, &al.hum, &al.vowels, &al.speech, &al.noise, cfg)?;
        let st = s_tokens(&al.pcm, &al.s_ivs);
        let dur = al.pcm.len() as f64 / FS as f64;
        let speech_s = al.speech.iter().map(|(a, b)| b.saturating_sub(*a)).sum::<usize>() as f64 / FS as f64;
        let mut h = head("utterance", u, true, cfg.scale_method);
        h.push(("status", string("ok")));
        h.push((
            "cues",
            cues_json(&m, &st, &m.a.f0_all, &m.a.f0_gated_clean, &hum_cols(&al.hum), cfg.scale_method),
        ));
        h.push((
            "quality",
            quality_json(
                &m,
                &al.stats,
                dur,
                speech_s,
                al.clip_frac,
                al.peak,
                al.native_rate,
                al.s_ivs.len(),
            ),
        ));
        h.push(("dsp", m.a.to_json()));
        Ok((obj(h), al))
    }));
    match r {
        Ok(Ok((line, al))) => UttOut {
            line,
            aligned: Some(al),
        },
        Ok(Err(e)) => UttOut {
            line: failed("utterance", u, true, &e, cfg.scale_method),
            aligned: None,
        },
        Err(p) => UttOut {
            line: failed("utterance", u, true, &format!("panic: {}", panic_msg(&p)), cfg.scale_method),
            aligned: None,
        },
    }
}

/// Speaker record pooled over the successfully aligned utterances (their audio is concatenated with a short gap, so
/// the F0 tracker, the ceiling choice, the scale and the bootstrap see all of the speaker's tokens at once).
pub fn process_speaker(first: &UttIn, outs: &[UttOut], cfg: &Config) -> String {
    process_pool("speaker", first, outs, cfg, vec![])
}

/// One session of a speaker (`--sessions`): the pooled record of the session's first `n_target` usable clips, nothing per clip. `outs` are the
/// processed utterances in clip order (the caller stops after `n_target` usable ones); `n_table` = clips of the session in the Common Voice
/// tables, `index` = the session's index in clip-number order. Same pooling, F0 gate, 2 s rule and scale as the speaker line, plus the
/// session keys: `session`, `n_clips` (usable clips pooled), `n_clips_table`, `n_clips_fetched`, `n_failed`, `complete` (n_clips = n_target),
/// `native_rate_min/max` (Hz, before resampling), and `voiced_s` (uncensored gated F0 seconds, the quantity of the app's 2 s rule).
pub fn process_session(first: &UttIn, outs: &[UttOut], index: u32, n_table: Option<u32>, n_target: usize, cfg: &Config) -> String {
    let n_ok = outs.iter().filter(|o| o.ok()).count();
    let rates: Vec<u32> = outs.iter().filter_map(|o| o.native_rate()).collect();
    let extra = vec![
        ("session", index.to_string()),
        ("n_clips", n_ok.to_string()),
        ("n_clips_table", n_table.map_or("null".into(), |n| n.to_string())),
        ("n_clips_fetched", outs.len().to_string()),
        ("n_failed", (outs.len() - n_ok).to_string()),
        ("complete", (n_ok >= n_target).to_string()),
        ("native_rate_min", rates.iter().min().map_or("null".into(), |r| r.to_string())),
        ("native_rate_max", rates.iter().max().map_or("null".into(), |r| r.to_string())),
    ];
    process_pool("session", first, outs, cfg, extra)
}

/// Pools the usable utterances of `outs` into one record of the given `kind`; `extra` fields follow `n_utterances_ok` (or `reason`).
fn process_pool(kind: &'static str, first: &UttIn, outs: &[UttOut], cfg: &Config, extra: Vec<(&'static str, String)>) -> String {
    let ok: Vec<&Aligned> = outs.iter().filter_map(|o| o.aligned.as_ref()).collect();
    let n_total = outs.len();
    if ok.is_empty() {
        let mut h = head(kind, first, false, cfg.scale_method);
        h.push(("status", string("failed")));
        h.push(("reason", string(&format!("no utterance could be processed (0 of {n_total})"))));
        h.extend(extra);
        return obj(h);
    }
    let r = catch_unwind(AssertUnwindSafe(|| -> Result<String, String> {
        let gap = (GAP_S * FS as f64) as usize;
        let (mut pcm, mut pcm_f0, mut vowels, mut s_toks) = (Vec::<f32>::new(), Vec::<f32>::new(), vec![], vec![]);
        let (mut speech, mut noise) = (vec![], vec![]);
        let mut agg = AlignStats {
            mode: "mixed",
            ..Default::default()
        };
        let (mut clip_n, mut native_rate, mut peak) = (0.0, 0u32, 0f64);
        let (mut pc, mut vc, mut vcs, mut wcs, mut garb_w) = (0.0, 0.0, vec![], vec![], 0.0);
        let mut modes = std::collections::BTreeSet::new();
        for a in &ok {
            let off = pcm.len();
            let offs = off as f64 / FS as f64;
            vowels.extend(a.vowels.iter().map(|v| Interval {
                label: v.label.clone(),
                start: v.start + offs,
                end: v.end + offs,
            }));
            speech.extend(a.speech.iter().map(|&(x, y)| (x + off, y + off)));
            noise.extend(a.noise.iter().map(|&(x, y)| (x + off, y + off)));
            s_toks.extend(s_tokens(&a.pcm, &a.s_ivs));
            pcm.extend(&a.pcm);
            pcm.extend(std::iter::repeat(0f32).take(gap));
            pcm_f0.extend(&a.pcm_f0);
            pcm_f0.extend(std::iter::repeat(0f32).take(gap));
            clip_n += a.clip_frac * a.pcm.len() as f64;
            native_rate = native_rate.max(a.native_rate);
            peak = peak.max(a.peak);
            let s = &a.stats;
            agg.n_words_text += s.n_words_text;
            agg.n_words_graph += s.n_words_graph;
            agg.n_words_found += s.n_words_found;
            agg.n_oov += s.n_oov;
            agg.n_vowel_intervals += s.n_vowel_intervals;
            let w = a.pcm.len() as f64;
            pc += s.phone_conf_mean * w;
            vc += s.vowel_conf_mean * w;
            garb_w += s.garbage_frac * w;
            vcs.push(s.vowel_conf_p10);
            wcs.push(s.word_conf_median);
            modes.insert(s.mode);
        }
        let n_samp: f64 = ok.iter().map(|a| a.pcm.len() as f64).sum();
        agg.phone_conf_mean = pc / n_samp;
        agg.vowel_conf_mean = vc / n_samp;
        agg.garbage_frac = garb_w / n_samp;
        agg.vowel_conf_p10 = median(&mut vcs);
        agg.word_conf_median = median(&mut wcs);
        agg.mode = if modes.len() == 1 {
            modes.iter().next().unwrap()
        } else {
            "mixed"
        };
        let reports: Vec<vocalotl_dsp::hum::HumReport> = ok.iter().map(|a| a.hum.clone()).collect();
        let hum = vocalotl_dsp::hum::pool(&reports);
        let m = measure(&pcm, &pcm_f0, &hum, &vowels, &speech, &noise, cfg)?;
        let checked: Vec<&vocalotl_dsp::hum::HumReport> = reports.iter().filter(|r| r.n_blocks > 0).collect();
        let pooled_hum = HumCols {
            found_frac: if checked.is_empty() {
                f64::NAN
            } else {
                checked.iter().filter(|r| r.found()).count() as f64 / checked.len() as f64
            },
            mains_hz: hum.mains_hz.unwrap_or(f64::NAN),
            level_db: hum.level_db,
        };
        let dur = n_samp / FS as f64;
        let speech_s = speech.iter().map(|(a, b)| b.saturating_sub(*a)).sum::<usize>() as f64 / FS as f64;
        let mut h = head(kind, first, false, cfg.scale_method);
        h.push(("status", string("ok")));
        h.push(("n_utterances", n_total.to_string()));
        h.push(("n_utterances_ok", ok.len().to_string()));
        h.extend(extra.iter().map(|(k, v)| (*k, v.clone())));
        if kind == "session" {
            h.push(("voiced_s", num(m.a.f0_gated_clean.n_uncensored as f64 * F0_HOP_S)));
        }
        h.push((
            "cues",
            cues_json(
                &m,
                &s_toks,
                &m.a.f0_all.clone().blank_below(F0_HOP_S, vocalotl_dsp::f0::MIN_F0_VOICED_S),
                &m.a.f0_gated_clean.clone().blank_below(F0_HOP_S, vocalotl_dsp::f0::MIN_F0_VOICED_S),
                &pooled_hum,
                cfg.scale_method,
            ),
        ));
        h.push((
            "quality",
            quality_json(
                &m,
                &agg,
                dur,
                speech_s,
                clip_n / n_samp,
                peak,
                native_rate,
                s_toks.len(),
            ),
        ));
        h.push(("dsp", m.a.to_json()));
        Ok(obj(h))
    }));
    match r {
        Ok(Ok(l)) => l,
        Ok(Err(e)) => failed_with(kind, first, &e, cfg.scale_method, extra),
        Err(p) => failed_with(kind, first, &format!("panic: {}", panic_msg(&p)), cfg.scale_method, extra),
    }
}

fn failed_with(kind: &str, u: &UttIn, reason: &str, scale_method: u32, extra: Vec<(&'static str, String)>) -> String {
    let mut h = head(kind, u, false, scale_method);
    h.push(("status", string("failed")));
    h.push(("reason", string(reason)));
    h.extend(extra);
    obj(h)
}

/// Validation dump (data/validation, M2 data validation): per-token alignment and formants of one utterance, with the F0 frames of the
/// same tracker the cues use. Reuses the production alignment and measurement unchanged; it only prints what they computed.
/// JSON: `vowels` = every aligned vowel interval [label, start s, end s]; `tokens` = the tokens the formant tracker kept
/// [label, start s, F1, F2, F3 (Hz at the chosen ceiling), d1, d2, d3 (ln F - ln norm)]; `f0` = Hz per frame (0 = unvoiced) with hop `f0_hop`.
pub fn dump_utt(model: &Model, dict: &Dict, u: &UttIn, cfg: &Config) -> String {
    let r = catch_unwind(AssertUnwindSafe(|| -> Result<String, String> {
        let al = align_one(model, dict, u, cfg.synth.as_ref())?;
        let m = measure(&al.pcm, &al.pcm_f0, &al.hum, &al.vowels, &al.speech, &al.noise, cfg)?;
        let norms = vocalotl_dsp::norms::arpa_norms();
        let x: Vec<f64> = al.pcm.iter().map(|&v| v as f64).collect();
        let f0 = vocalotl_dsp::f0::track_f0(&x, FS);
        let vow = al
            .vowels
            .iter()
            .map(|v| format!("[{},{},{}]", string(&v.label), num(v.start), num(v.end)))
            .collect::<Vec<_>>()
            .join(",");
        let tok =
            m.a.tokens
                .iter()
                .map(|t| {
                    format!(
                        "[{},{},{},{},{},{},{},{}]",
                        string(&norms[t.norm_index].0.to_uppercase()),
                        num(t.start),
                        num(t.f[0]),
                        num(t.f[1]),
                        num(t.f[2]),
                        num(t.d[0]),
                        num(t.d[1]),
                        num(t.d[2])
                    )
                })
                .collect::<Vec<_>>()
                .join(",");
        let f0s = f0.f0.iter().map(|v| format!("{:.1}", v)).collect::<Vec<_>>().join(",");
        // pause (non-speech) intervals of the alignment in seconds: the hum flags (data/validation/scripts/hum.py) read only these and the audio
        let pauses = al
            .noise
            .iter()
            .map(|&(a, b)| format!("[{},{}]", num(a as f64 / FS as f64), num(b as f64 / FS as f64)))
            .collect::<Vec<_>>()
            .join(",");
        Ok(obj(vec![
            ("kind", string("dump")),
            ("speaker", string(&u.speaker)),
            ("utt", string(&u.utt)),
            ("status", string("ok")),
            ("align_mode", string(al.stats.mode)),
            ("scale", num(m.a.scale.s)),
            ("ceiling", num(m.a.chosen_ceiling)),
            ("duration_s", num(al.pcm.len() as f64 / FS as f64)),
            ("vowels", format!("[{vow}]")),
            ("tokens", format!("[{tok}]")),
            ("f0_hop", num(f0.hop)),
            ("f0", format!("[{f0s}]")),
            ("pauses", format!("[{pauses}]")),
        ]))
    }));
    match r {
        Ok(Ok(l)) => l,
        Ok(Err(e)) => failed("dump", u, true, &e, cfg.scale_method),
        Err(p) => failed("dump", u, true, &format!("panic: {}", panic_msg(&p)), cfg.scale_method),
    }
}

/// CMUdict with stress, keyed like `text::Dict` (same variant order after the same duplicate removal): word -> variants -> stress per phone.
pub type StressDict = std::collections::HashMap<String, Vec<Vec<i8>>>;

pub fn load_stress(bytes: &[u8]) -> StressDict {
    let text = String::from_utf8_lossy(bytes);
    let mut d: StressDict = std::collections::HashMap::new();
    let mut seen: std::collections::HashMap<String, Vec<Vec<String>>> = std::collections::HashMap::new();
    for line in text.lines() {
        let line = line.split('#').next().unwrap_or("").trim();
        let mut it = line.split_whitespace();
        let Some(w) = it.next() else { continue };
        let w = match w.find('(') {
            Some(i) => &w[..i],
            None => w,
        }
        .to_lowercase();
        let ph: Vec<String> = it.map(|p| p.to_lowercase()).collect();
        if ph
            .iter()
            .any(|p| !CLASSES.contains(&p.trim_end_matches(|c: char| c.is_ascii_digit())))
            || ph.is_empty()
        {
            continue;
        }
        let bare: Vec<String> = ph
            .iter()
            .map(|p| p.trim_end_matches(|c: char| c.is_ascii_digit()).to_string())
            .collect();
        let sv = seen.entry(w.clone()).or_default();
        if !sv.contains(&bare) {
            sv.push(bare);
            d.entry(w).or_default().push(
                ph.iter()
                    .map(|p| p.chars().last().and_then(|c| c.to_digit(10)).map_or(-1, |v| v as i8))
                    .collect(),
            );
        }
    }
    d
}

/// Aligned vowel tokens of one utterance with their covariates, extracted for the M3b estimators (`vocalotl_dsp::tokens`).
pub fn token_utt(
    model: &Model,
    dict: &Dict,
    stress: &StressDict,
    u: &UttIn,
    utt_idx: u32,
    sess: u32,
) -> Result<Vec<vocalotl_dsp::tokens::Token>, String> {
    let al = catch_unwind(AssertUnwindSafe(|| align_one(model, dict, u, None)))
        .map_err(|e| format!("panic {}", panic_msg(&e)))??;
    let ivs: Vec<vocalotl_dsp::tokens::TokenIn> = al
        .raw
        .iter()
        .map(|r| {
            // stress of the vowel: the dictionary's digit of the same phone position (phones of a variant in order, vowels only)
            let st = stress
                .get(&r.word)
                .and_then(|v| v.get(r.var))
                .and_then(|v| v.get(r.phone))
                .copied()
                .unwrap_or(-1);
            vocalotl_dsp::tokens::TokenIn {
                label: r.label.clone(),
                start: r.start,
                end: r.end,
                stress: st,
                conf: r.conf,
                prev: r.prev,
                next: r.next,
                utt: utt_idx,
                sess,
                half: 0,
            }
        })
        .collect();
    catch_unwind(AssertUnwindSafe(|| {
        vocalotl_dsp::tokens::extract_tokens(&al.pcm, FS, &ivs, 0.04)
    }))
    .map_err(|e| format!("panic {}", panic_msg(&e)))
}
