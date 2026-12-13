//! Audio checks of a recording: level and clipping, noise floor and signal-to-noise ratio, gating, automatic gain
//! (floor pumping in pauses), band limits and the iOS Voice Isolation signature.
//!
//! Ported from the M0 mic-test page (`spikes/raw-audio/index.html`, the detectors between its `pure-analysis` markers
//! and `analyze`), now with tests, including on the stored real-device pause spectra
//! (`spikes/raw-audio/device-results/`). The checks run at the native sample rate of the capture (a band limit is
//! invisible after resampling to 16 kHz) and need a stretch of silence of at least `MIN_PAUSE_S` in the recording.
//!
//! PROVISIONAL THRESHOLDS. Every limit below is either a physical bound with a stated derivation (the digital-zero
//! clamp, the natural noise tilt, the anti-alias edge) or a spike-level hand choice marked `PROVISIONAL`. The plan
//! (section "M0 results", check every recording) wants the hand choices derived from how much each problem shifts the
//! resonance, pitch and weight measures in the benchmark; that is not done yet. `Thresholds::JSON` is put in every
//! report so the app can show that they are provisional.

use crate::fft::Fft;
use crate::json::{num, string};

/// Frame length of the level analysis (s).
pub const FRAME_S: f64 = 0.02;
/// Shortest silent stretch that counts as a pause (s). PROVISIONAL (spike).
pub const MIN_PAUSE_S: f64 = 0.6;
/// A pause is a frame below `p05 + PAUSE_FRACTION (p95 - p05)` (dB). PROVISIONAL (spike).
pub const PAUSE_FRACTION: f64 = 0.3;
/// Recording this quiet (95th percentile of the 20 ms RMS, dBFS) is too quiet. PROVISIONAL (spike).
pub const QUIET_DBFS: f64 = -60.0;
/// Share of samples at full scale above which clipping is reported. PROVISIONAL: `cues::clip_fraction` says a few
/// 1e-4 is audible clipping; 5e-4 is the middle of that range, not derived from the measures.
pub const CLIP_FRAC_LIMIT: f64 = 5e-4;
/// Signal-to-noise ratio (voice level minus pause floor, dB) under which the recording is called noisy. PROVISIONAL:
/// the aligner stays accurate down to 10 dB SNR (`crates/align/README.md`); the effect on formants is not measured.
pub const SNR_LIMIT_DB: f64 = 20.0;
/// Pause frames below this level (dBFS) are digital silence. PROVISIONAL (spike).
pub const DIGITAL_SILENCE_DB: f64 = -90.0;
/// More than this share of digital-silence pause frames means a gate. PROVISIONAL (spike).
pub const GATE_FRACTION: f64 = 0.5;
/// Floor rise (dB) during a pause after voice that is called gain recovery. PROVISIONAL (spike; the margin on the
/// synthetic AGC input was 3.8 dB).
pub const AGC_RISE_DB: f64 = 3.0;
/// Floor fall (dB) in a pause after voice that is called a gate closing (room reverb alone seldom exceeds it).
/// PROVISIONAL (spike).
pub const NR_FALL_DB: f64 = 12.0;
/// Pause length (s) needed for the floor trend. PROVISIONAL (spike).
pub const TREND_PAUSE_S: f64 = 1.2;
/// Less voice than this (s) and the gain checks cannot run. PROVISIONAL (spike).
pub const MIN_VOICE_S: f64 = 2.0;
/// Digital zero: db() clamps at -200 dB for exactly zero power; a band within 10 dB of the clamp is digital zero.
/// Real capture never gives it (converter noise fills every band); a real filter's stopband stays far above it
/// (Mac Chrome defaults bottom out at -139 dB).
pub const DB_CLAMP: f64 = -200.0;
pub const DIGITAL_ZERO_DB: f64 = DB_CLAMP + 10.0;

pub const THRESHOLDS_JSON: &str = concat!(
    "{\"provisional\":true,\"min_pause_s\":0.6,\"pause_fraction\":0.3,\"quiet_dbfs\":-60,\"clip_frac\":0.0005,",
    "\"snr_db\":20,\"digital_silence_db\":-90,\"gate_fraction\":0.5,\"agc_rise_db\":3,\"nr_fall_db\":12,",
    "\"trend_pause_s\":1.2,\"min_voice_s\":2,\"digital_zero_db\":-190}"
);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Status {
    Pass,
    Suspect,
    Inconclusive,
}

impl Status {
    pub fn name(self) -> &'static str {
        match self {
            Status::Pass => "pass",
            Status::Suspect => "suspect",
            Status::Inconclusive => "inconclusive",
        }
    }
}

#[derive(Clone, Debug)]
pub struct Finding {
    /// level, clipping, voice, pause, noise, gate, hum, agc-release, nr-hangover, bandlimit, voice-isolation.
    pub id: &'static str,
    pub status: Status,
    /// The measured number the verdict rests on (NaN if none).
    pub value: f64,
    /// Short technical description (the app writes the plain-language text).
    pub detail: String,
}

#[derive(Clone, Debug, Default)]
pub struct Report {
    pub sample_rate: u32,
    pub seconds: f64,
    /// 95th percentile of the 20 ms RMS (dBFS).
    pub peak_db: f64,
    pub peak_abs: f64,
    pub clip_frac: f64,
    pub voiced_seconds: f64,
    /// Median level of the pause frames (dBFS), if there is a pause.
    pub noise_floor_db: Option<f64>,
    /// Voice level (peak_db) minus the pause floor.
    pub snr_db: Option<f64>,
    pub digital_silence_frac: Option<f64>,
    pub pause_floor_change_db: Option<f64>,
    pub pause_runs: Vec<(f64, f64)>,
    /// Mean pause spectrum in 500 Hz bands (dB).
    pub band_db: Vec<f64>,
    pub findings: Vec<Finding>,
}

fn db(x: f64) -> f64 {
    10.0 * x.max(1e-20).log10()
}

fn pct(a: &[f64], p: f64) -> f64 {
    let mut s = a.to_vec();
    s.sort_by(|x, y| x.partial_cmp(y).unwrap());
    s[((p * s.len() as f64).floor() as usize).min(s.len() - 1)]
}

fn mean(a: &[f64]) -> f64 {
    a.iter().sum::<f64>() / a.len().max(1) as f64
}

/// Band-limit and Voice Isolation findings from a pause spectrum (dB, band i covers i*500..(i+1)*500 Hz).
///
/// - Normal anti-alias edge: a decimating converter keeps its passband to 5/12 of the sample rate (20 kHz at 48 kHz);
///   bands above it always fall, so only bands below it are judged.
/// - Natural tilt bound: the steepest ordinary noise colour is brown noise, 6 dB per octave, so across the judged range
///   (3 kHz up to the edge) a natural spectrum falls at most `6 log2(edge / 3000)` dB (16.4 dB at 48 kHz). A low-pass is
///   a fall deeper than that, held to the edge. Level is compared only with the bands just before the fall.
/// - Digital zero: see `DIGITAL_ZERO_DB`.
pub fn band_findings(bands: &[f64], sr: u32) -> Vec<Finding> {
    let nb = bands.len();
    let edge_hz = sr as f64 * 5.0 / 12.0;
    let e = nb.min((edge_hz / 500.0).floor() as usize);
    let t = 6.0 * (edge_hz / 3000.0).log2();
    let m = |a: usize, b: usize| bands[a..b].iter().sum::<f64>() / (b - a) as f64;
    let mut cut: Option<usize> = None;
    let mut drop_db = 0.0;
    let mut b = 6;
    while b + 3 <= e && cut.is_none() {
        let pre = m(b - 2, b);
        if (b + 1..e).all(|i| bands[i] <= pre - t) {
            cut = Some(b * 500);
            drop_db = pre - m(b + 1, e);
        }
        b += 1;
    }
    let dz = (0..e).find(|&i| bands[i] <= DIGITAL_ZERO_DB).map(|i| i * 500);
    if let Some(d) = dz {
        cut = Some(cut.map_or(d, |c| c.min(d)));
    }
    let mut out = vec![];
    if let Some(c) = cut {
        out.push(Finding {
            id: "bandlimit",
            status: Status::Suspect,
            value: c as f64,
            detail: match dz {
                Some(d) => format!("pause spectrum is digital zero from {d} Hz upward"),
                None => format!(
                    "pause noise falls {drop_db:.0} dB (natural tilt allows {t:.0} dB) from about {c} Hz upward and stays low to the anti-alias edge ({:.0} kHz)",
                    edge_hz / 1000.0
                ),
            },
        });
    } else if nb < 15 {
        out.push(Finding {
            id: "bandlimit",
            status: Status::Inconclusive,
            value: sr as f64 / 2.0,
            detail: format!(
                "sample rate {sr} Hz: nothing above {:.1} kHz can be seen",
                sr as f64 / 2000.0
            ),
        });
    } else {
        out.push(Finding {
            id: "bandlimit",
            status: Status::Pass,
            value: f64::NAN,
            detail: "no steep drop or digital zero below the anti-alias edge".into(),
        });
    }
    if let Some(d) = dz {
        out.push(Finding {
            id: "voice-isolation",
            status: Status::Suspect,
            value: d as f64,
            detail: format!("digital zero from {d} Hz upward (iOS Voice Isolation signature)"),
        });
    }
    out
}

/// Speech and pause intervals (s) of a recording by the level rule of `check_audio` (no aligner needed): a 20 ms frame is a pause
/// when its level is below `p05 + PAUSE_FRACTION (p95 - p05)` (dB), the two-level energy end-point rule of Rabiner and Sambur 1975,
/// "An algorithm for determining the endpoints of isolated utterances", Bell Syst. Tech. J. 54: threshold between the noise floor
/// and the speech level. Unlike the pause runs of the checks there is no minimum length, because the F0 gate wants every frame
/// classified. Returns `(speech, pauses)`, both as `(start, end)` in seconds, covering the recording.
pub fn level_segments(x: &[f32], sr: u32) -> (Vec<(f64, f64)>, Vec<(f64, f64)>) {
    let fl = ((FRAME_S * sr as f64).round() as usize).max(1);
    let nf = x.len() / fl;
    if nf < 10 {
        return (vec![(0.0, x.len() as f64 / sr as f64)], vec![]);
    }
    let rms: Vec<f64> = (0..nf)
        .map(|f| db(x[f * fl..(f + 1) * fl].iter().map(|v| (*v as f64).powi(2)).sum::<f64>() / fl as f64))
        .collect();
    let (p05, p95) = (pct(&rms, 0.05), pct(&rms, 0.95));
    let thr = p05 + PAUSE_FRACTION * (p95 - p05);
    let mut speech = vec![];
    let mut pauses = vec![];
    let mut start = 0;
    for f in 1..=nf {
        if f == nf || (rms[f] < thr) != (rms[start] < thr) {
            let seg = (start as f64 * FRAME_S, f as f64 * FRAME_S);
            if rms[start] < thr {
                pauses.push(seg);
            } else {
                speech.push(seg);
            }
            start = f;
        }
    }
    (speech, pauses)
}

/// Run every check on a mono recording (samples in +-1) at its native rate.
pub fn check_audio(x: &[f32], sr: u32) -> Report {
    let mut r = Report {
        sample_rate: sr,
        seconds: x.len() as f64 / sr as f64,
        ..Default::default()
    };
    let fl = ((FRAME_S * sr as f64).round() as usize).max(1);
    let nf = x.len() / fl;
    if nf < 10 {
        r.findings.push(Finding {
            id: "voice",
            status: Status::Inconclusive,
            value: r.seconds,
            detail: "recording too short to check".into(),
        });
        return r;
    }
    r.peak_abs = x.iter().fold(0.0_f64, |m, v| m.max(v.abs() as f64));
    r.clip_frac = crate::cues::clip_fraction(x);
    let rms: Vec<f64> = (0..nf)
        .map(|f| db(x[f * fl..(f + 1) * fl].iter().map(|v| (*v as f64).powi(2)).sum::<f64>() / fl as f64))
        .collect();
    let peak = pct(&rms, 0.95);
    r.peak_db = peak;
    fn add(f: &mut Vec<Finding>, id: &'static str, status: Status, value: f64, detail: String) {
        f.push(Finding {
            id,
            status,
            value,
            detail,
        })
    }
    add(
        &mut r.findings,
        "level",
        if peak < QUIET_DBFS {
            Status::Suspect
        } else {
            Status::Pass
        },
        peak,
        format!("loud frames at {peak:.0} dBFS (95th percentile of 20 ms RMS)"),
    );
    add(
        &mut r.findings,
        "clipping",
        if r.clip_frac > CLIP_FRAC_LIMIT {
            Status::Suspect
        } else {
            Status::Pass
        },
        r.clip_frac,
        format!("{:.4}% of samples at full scale", r.clip_frac * 100.0),
    );
    let p05 = pct(&rms, 0.05);
    let thr = p05 + PAUSE_FRACTION * (peak - p05);
    let is_pause: Vec<bool> = rms.iter().map(|v| *v < thr).collect();
    let min_run = (MIN_PAUSE_S / FRAME_S).round() as usize;
    let mut runs: Vec<(usize, usize)> = vec![];
    let mut st: Option<usize> = None;
    for f in 0..=nf {
        if f < nf && is_pause[f] {
            st.get_or_insert(f);
        } else if let Some(a) = st.take() {
            if f - a >= min_run {
                runs.push((a, f));
            }
        }
    }
    r.pause_runs = runs
        .iter()
        .map(|&(a, b)| (a as f64 * FRAME_S, b as f64 * FRAME_S))
        .collect();
    let voiced: Vec<f64> = rms.iter().cloned().filter(|v| *v > peak - 20.0).collect();
    r.voiced_seconds = voiced.len() as f64 * FRAME_S;
    if r.voiced_seconds < MIN_VOICE_S {
        add(
            &mut r.findings,
            "voice",
            Status::Inconclusive,
            r.voiced_seconds,
            format!(
                "{:.1} s of voice found; the gain checks are unreliable",
                r.voiced_seconds
            ),
        );
    }
    if runs.is_empty() {
        add(
            &mut r.findings,
            "pause",
            Status::Inconclusive,
            f64::NAN,
            "no silent stretch of 0.6 s or more; floor, gate and gain-recovery checks need a pause".into(),
        );
        return r;
    }
    let pf: Vec<f64> = runs.iter().flat_map(|&(a, b)| rms[a..b].iter().cloned()).collect();
    let floor = pct(&pf, 0.5);
    r.noise_floor_db = Some(floor);
    let snr = peak - floor;
    r.snr_db = Some(snr);
    add(
        &mut r.findings,
        "noise",
        if snr < SNR_LIMIT_DB {
            Status::Suspect
        } else {
            Status::Pass
        },
        snr,
        format!("voice {snr:.0} dB above the pause floor ({floor:.0} dBFS)"),
    );
    let zero_frac = pf.iter().filter(|v| **v < DIGITAL_SILENCE_DB).count() as f64 / pf.len() as f64;
    r.digital_silence_frac = Some(zero_frac);
    add(
        &mut r.findings,
        "gate",
        if zero_frac > GATE_FRACTION {
            Status::Suspect
        } else {
            Status::Pass
        },
        zero_frac,
        format!(
            "{:.0}% of pause frames below {DIGITAL_SILENCE_DB} dBFS",
            zero_frac * 100.0
        ),
    );
    // Mains hum in the pauses (Thomson harmonic F-test, `hum.rs`). No finding when no pause holds a whole analysis block.
    let hum = crate::hum::detect(x, sr, &r.pause_runs);
    if hum.n_blocks > 0 {
        let h = &hum;
        add(
            &mut r.findings,
            "hum",
            if h.found() { Status::Suspect } else { Status::Pass },
            h.mains_hz.unwrap_or(f64::NAN),
            if h.found() {
                format!(
                    "mains hum at {:.0} Hz and its harmonics in the pauses ({:.0} dBFS, p = {:.1e}, {} blocks)",
                    h.mains_hz.unwrap_or(0.0),
                    h.level_db,
                    h.p_value,
                    h.n_blocks
                )
            } else {
                format!("no 50 or 60 Hz line in the pauses (p = {:.2}, {} blocks)", h.p_value, h.n_blocks)
            },
        );
    }
    // Floor trend in pauses that follow voice.
    let mut slopes = vec![];
    for &(a, b) in &runs {
        if a > 0 && (b - a) as f64 * FRAME_S >= TREND_PAUSE_S && a + 15 <= b {
            let early = mean(&rms[a + 5..(a + 15).min(b)]);
            let late = mean(&rms[(a + 15).max(b.saturating_sub(25))..b]);
            slopes.push(late - early);
        }
    }
    if slopes.is_empty() {
        add(
            &mut r.findings,
            "agc-release",
            Status::Inconclusive,
            f64::NAN,
            "no pause of 1.2 s or more after voice; gain-recovery check skipped".into(),
        );
    } else {
        let sl = mean(&slopes);
        r.pause_floor_change_db = Some(sl);
        if sl > AGC_RISE_DB {
            add(
                &mut r.findings,
                "agc-release",
                Status::Suspect,
                sl,
                format!("floor rises {sl:.1} dB in the pause after voice"),
            );
        } else if sl < -NR_FALL_DB {
            add(
                &mut r.findings,
                "nr-hangover",
                Status::Suspect,
                sl,
                format!("floor falls {:.1} dB in the pause after voice", -sl),
            );
        } else {
            add(
                &mut r.findings,
                "agc-release",
                Status::Pass,
                sl,
                format!("floor changes {sl:.1} dB in the pause"),
            );
        }
    }
    // Band limits from the pause spectrum (2048-point Hann frames, up to 60 of them, 500 Hz bands).
    const N: usize = 2048;
    let nbands = (sr as usize / 2) / 500;
    let frames: Vec<usize> = runs.iter().flat_map(|&(a, b)| a..b).collect();
    let step = (frames.len() / 60).max(1);
    let fft = Fft::new(N);
    let win: Vec<f64> = (0..N)
        .map(|i| 0.5 - 0.5 * (2.0 * std::f64::consts::PI * i as f64 / N as f64).cos())
        .collect();
    let (mut power, mut cnt) = (vec![0.0; nbands], vec![0.0; nbands]);
    let mut nspec = 0;
    for k in (0..frames.len()).step_by(step) {
        let s0 = frames[k] * fl;
        if s0 + N > x.len() {
            continue;
        }
        let seg: Vec<f64> = (0..N).map(|i| x[s0 + i] as f64 * win[i]).collect();
        let mut p = vec![];
        fft.power(&seg, &mut p);
        nspec += 1;
        for k2 in 1..N / 2 {
            let b = (k2 as f64 * sr as f64 / N as f64 / 500.0).floor() as usize;
            if b < nbands {
                power[b] += p[k2];
                cnt[b] += 1.0;
            }
        }
    }
    r.band_db = power
        .iter()
        .zip(&cnt)
        .map(|(p, c)| db(p / f64::max(*c, 1.0)).max(DB_CLAMP))
        .collect();
    if zero_frac > GATE_FRACTION || nspec < 3 {
        add(
            &mut r.findings,
            "bandlimit",
            Status::Inconclusive,
            f64::NAN,
            "pause is digital silence or too short for its spectrum".into(),
        );
    } else {
        let f = band_findings(&r.band_db, sr);
        r.findings.extend(f);
    }
    r
}

impl Report {
    pub fn to_json(&self) -> String {
        let opt = |v: Option<f64>| v.map_or("null".to_string(), num);
        let findings: Vec<String> = self
            .findings
            .iter()
            .map(|f| {
                format!(
                    "{{\"id\":{},\"status\":{},\"value\":{},\"detail\":{}}}",
                    string(f.id),
                    string(f.status.name()),
                    num(f.value),
                    string(&f.detail)
                )
            })
            .collect();
        format!(
            concat!(
                "{{\"sample_rate\":{},\"seconds\":{},\"peak_db\":{},\"peak_abs\":{},\"clip_frac\":{},\"voiced_seconds\":{},",
                "\"noise_floor_db\":{},\"snr_db\":{},\"digital_silence_frac\":{},\"pause_floor_change_db\":{},",
                "\"pause_runs\":[{}],\"band_db\":[{}],\"findings\":[{}],\"thresholds\":{}}}"
            ),
            self.sample_rate,
            num(self.seconds),
            num(self.peak_db),
            num(self.peak_abs),
            num(self.clip_frac),
            num(self.voiced_seconds),
            opt(self.noise_floor_db),
            opt(self.snr_db),
            opt(self.digital_silence_frac),
            opt(self.pause_floor_change_db),
            self.pause_runs.iter().map(|(a, b)| format!("[{},{}]", num(*a), num(*b))).collect::<Vec<_>>().join(","),
            self.band_db.iter().map(|v| num(*v)).collect::<Vec<_>>().join(","),
            findings.join(","),
            THRESHOLDS_JSON
        )
    }
}

/// JSON entry point (`vl_check`): the report of `check_audio`.
pub fn check_json(x: &[f32], sr: u32) -> String {
    check_audio(x, sr).to_json()
}

/// Passage quality from the alignment (`vl_quality`): request `{"speech":[[a,b],..],"noise":[[a,b],..]}` in seconds.
/// Returns SNR from the aligner's silence (`cues::snr_db`), clipping and peak.
pub fn quality_json(x: &[f32], sr: u32, req: &str) -> String {
    let parse = |v: Option<&crate::json::Value>| -> Vec<(usize, usize)> {
        v.and_then(crate::json::Value::as_arr)
            .unwrap_or(&[])
            .iter()
            .filter_map(|p| {
                let p = p.as_arr()?;
                Some((
                    (p.first()?.as_f64()? * sr as f64) as usize,
                    (p.get(1)?.as_f64()? * sr as f64) as usize,
                ))
            })
            .collect()
    };
    let v = match crate::json::parse(req) {
        Ok(v) => v,
        Err(e) => return format!("{{\"error\":{}}}", string(&e)),
    };
    let (speech, noise) = (parse(v.get("speech")), parse(v.get("noise")));
    let snr = crate::cues::snr_db(x, sr, &speech, &noise);
    let peak = x.iter().fold(0.0_f64, |m, s| m.max(s.abs() as f64));
    format!(
        "{{\"snr_db\":{},\"clip_frac\":{},\"peak_abs\":{}}}",
        snr.map_or("null".to_string(), num),
        num(crate::cues::clip_fraction(x)),
        num(peak)
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::json::{parse, Value};

    struct Lcg(u64);
    impl Lcg {
        fn next(&mut self) -> f64 {
            self.0 = self
                .0
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            ((self.0 >> 11) as f64 / (1u64 << 53) as f64) * 2.0 - 1.0
        }
    }

    /// 2.5 s noise, 4 s 150 Hz harmonic vowel, 3 s noise (the session-check protocol), noise rms `nz`, voice rms about 0.1.
    fn session(sr: u32, nz: f64, post: impl Fn(&mut Vec<f32>)) -> Vec<f32> {
        let mut g = Lcg(7);
        let n = |s: f64| (s * sr as f64) as usize;
        let mut x = vec![];
        for _ in 0..n(2.5) {
            x.push((nz * 1.7 * g.next()) as f32); // uniform +-1 has rms 0.577
        }
        for i in 0..n(4.0) {
            let t = i as f64 / sr as f64;
            let v: f64 = (1..=12)
                .map(|k| (2.0 * std::f64::consts::PI * 150.0 * k as f64 * t).sin() / k as f64)
                .sum();
            x.push((0.1 * v + nz * 1.7 * g.next()) as f32);
        }
        for _ in 0..n(3.0) {
            x.push((nz * 1.7 * g.next()) as f32);
        }
        post(&mut x);
        x
    }

    fn status(r: &Report, id: &str) -> Option<Status> {
        r.findings.iter().find(|f| f.id == id).map(|f| f.status)
    }

    #[test]
    fn clean_take_passes_every_check() {
        let r = check_audio(&session(48000, 0.001, |_| {}), 48000);
        for id in ["level", "clipping", "noise", "gate", "agc-release", "bandlimit"] {
            assert_eq!(status(&r, id), Some(Status::Pass), "{id}: {:?}", r.findings);
        }
        assert!(status(&r, "voice-isolation").is_none());
        assert!(r.snr_db.unwrap() > 30.0, "{:?}", r.snr_db);
        assert!(r.pause_runs.len() == 2);
    }

    #[test]
    fn quiet_noisy_and_clipped_takes_are_flagged() {
        let quiet = check_audio(&session(48000, 1e-6, |x| x.iter_mut().for_each(|v| *v *= 0.002)), 48000);
        assert_eq!(status(&quiet, "level"), Some(Status::Suspect), "{:?}", quiet.findings);
        let noisy = check_audio(&session(48000, 0.03, |_| {}), 48000);
        assert_eq!(status(&noisy, "noise"), Some(Status::Suspect), "{:?}", noisy.snr_db);
        let clipped = check_audio(
            &session(48000, 0.001, |x| {
                x.iter_mut().for_each(|v| *v = (*v * 30.0).clamp(-1.0, 1.0))
            }),
            48000,
        );
        assert_eq!(
            status(&clipped, "clipping"),
            Some(Status::Suspect),
            "{}",
            clipped.clip_frac
        );
    }

    #[test]
    fn gate_is_flagged_when_pauses_are_digital_silence() {
        let gated = session(48000, 0.001, |x| {
            for v in x.iter_mut() {
                if v.abs() < 0.01 {
                    *v = 0.0;
                }
            }
        });
        let r = check_audio(&gated, 48000);
        assert_eq!(status(&r, "gate"), Some(Status::Suspect), "{:?}", r.findings);
        assert_eq!(status(&r, "bandlimit"), Some(Status::Inconclusive));
    }

    #[test]
    fn agc_recovery_is_flagged_when_the_floor_creeps_up_after_voice() {
        // Gain 0 dB at voice offset rising 4 dB/s over the 3 s pause after it: +4 dB in 1 s plus more.
        let x = session(48000, 0.001, |x| {
            let start = (6.5 * 48000.0) as usize;
            for (i, v) in x.iter_mut().enumerate().skip(start) {
                let t = (i - start) as f64 / 48000.0;
                *v *= 10f64.powf(0.2 * t) as f32 / 2.0; // 4 dB per second
            }
        });
        let r = check_audio(&x, 48000);
        assert_eq!(
            status(&r, "agc-release"),
            Some(Status::Suspect),
            "{:?} {:?}",
            r.pause_floor_change_db,
            r.findings
        );
    }

    #[test]
    fn closing_gate_is_flagged_as_floor_fall() {
        let x = session(48000, 0.01, |x| {
            let start = (6.5 * 48000.0) as usize;
            for (i, v) in x.iter_mut().enumerate().skip(start) {
                let t = (i - start) as f64 / 48000.0;
                *v *= 10f64.powf(-0.7 * t) as f32; // -14 dB per second
            }
        });
        let r = check_audio(&x, 48000);
        assert_eq!(status(&r, "nr-hangover"), Some(Status::Suspect), "{:?}", r.findings);
    }

    #[test]
    fn low_pass_is_a_band_limit() {
        // Brick-wall at 4 kHz on the pause noise: a long FIR (windowed sinc) over the whole take.
        let sr = 48000;
        let x = session(sr, 0.01, |x| {
            let taps = 255usize;
            let fc = 4000.0 / sr as f64;
            let h: Vec<f64> = (0..taps)
                .map(|i| {
                    let m = i as f64 - (taps - 1) as f64 / 2.0;
                    let s = if m == 0.0 {
                        2.0 * fc
                    } else {
                        (2.0 * std::f64::consts::PI * fc * m).sin() / (std::f64::consts::PI * m)
                    };
                    s * (0.42 - 0.5 * (2.0 * std::f64::consts::PI * i as f64 / (taps - 1) as f64).cos()
                        + 0.08 * (4.0 * std::f64::consts::PI * i as f64 / (taps - 1) as f64).cos())
                })
                .collect();
            let src = x.clone();
            for (i, v) in x.iter_mut().enumerate() {
                let mut acc = 0.0;
                for (k, hk) in h.iter().enumerate() {
                    if i >= k {
                        acc += hk * src[i - k] as f64;
                    }
                }
                *v = acc as f32;
            }
        });
        let r = check_audio(&x, sr);
        assert_eq!(status(&r, "bandlimit"), Some(Status::Suspect), "{:?}", r.findings);
    }

    #[test]
    fn too_short_or_without_pause_is_inconclusive() {
        let r = check_audio(&[0.0; 100], 16000);
        assert_eq!(status(&r, "voice"), Some(Status::Inconclusive));
        let hum: Vec<f32> = (0..16000 * 5).map(|i| (0.1 * (i as f64 * 0.05).sin()) as f32).collect();
        assert_eq!(status(&check_audio(&hum, 16000), "pause"), Some(Status::Inconclusive));
    }

    /// The stored pause spectra of the real devices (M0 device test, 2026-12-12) give the verdicts of the spike.
    #[test]
    fn real_device_pause_spectra_give_the_verdicts_of_the_spike() {
        let files: [(&str, &str, Status, bool); 6] = [
            (
                "mac-chrome158-raw",
                include_str!("../../../spikes/raw-audio/device-results/2026-12-12-mac-chrome158-raw.json"),
                Status::Pass,
                false,
            ),
            (
                "mac-chrome158-raw-voiceisolation",
                include_str!(
                    "../../../spikes/raw-audio/device-results/2026-12-12-mac-chrome158-raw-voiceisolation.json"
                ),
                Status::Pass,
                false,
            ),
            (
                "mac-safari26.6-raw",
                include_str!("../../../spikes/raw-audio/device-results/2026-12-12-mac-safari26.6-raw.json"),
                Status::Pass,
                false,
            ),
            (
                "mac-chrome158-defaults",
                include_str!("../../../spikes/raw-audio/device-results/2026-12-12-mac-chrome158-defaults.json"),
                Status::Suspect,
                false,
            ),
            (
                "iphone-voiceisolation",
                include_str!(
                    "../../../spikes/raw-audio/device-results/2026-12-12-iphone-ios18.7-safari-raw-voiceisolation.json"
                ),
                Status::Suspect,
                true,
            ),
            (
                "iphone-standard",
                include_str!(
                    "../../../spikes/raw-audio/device-results/2026-12-12-iphone-ios18.7-safari-raw-standard.json"
                ),
                Status::Pass,
                false,
            ),
        ];
        for (name, text, want_bl, want_vi) in files {
            let v = parse(text).unwrap();
            let a = v.get("analysis").unwrap();
            let bands: Vec<f64> = a
                .get("pauseBandDb")
                .and_then(Value::as_arr)
                .unwrap()
                .iter()
                .filter_map(Value::as_f64)
                .collect();
            let sr = a.get("sampleRateAnalysed").and_then(Value::as_f64).unwrap() as u32;
            let out = band_findings(&bands, sr);
            let bl = out.iter().find(|f| f.id == "bandlimit").unwrap().status;
            let vi = out.iter().any(|f| f.id == "voice-isolation");
            assert_eq!((bl, vi), (want_bl, want_vi), "{name}: {out:?}");
        }
    }

    #[test]
    fn passage_quality_reads_snr_and_clipping() {
        let x = session(16000, 0.001, |_| {});
        let q = quality_json(&x, 16000, "{\"speech\":[[3.0,6.0]],\"noise\":[[0.2,2.2]]}");
        let v = parse(&q).unwrap();
        assert!(v.get("snr_db").and_then(Value::as_f64).unwrap() > 30.0, "{q}");
        assert_eq!(v.get("clip_frac").and_then(Value::as_f64), Some(0.0));
    }

    #[test]
    fn report_is_valid_json_with_thresholds() {
        let j = check_json(&session(16000, 0.001, |_| {}), 16000);
        let v = parse(&j).unwrap();
        assert!(v.get("findings").and_then(Value::as_arr).is_some());
        assert!(matches!(
            v.get("thresholds").and_then(|t| t.get("provisional")),
            Some(Value::Bool(true))
        ));
    }
}
