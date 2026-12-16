//! Vowel-token records of the M3b round: everything the scale estimators need from one aligned vowel token, without the audio.
//!
//! A token holds the DAP formant tracks at the five M0 ceilings (the input of `m0avg`) and the harmonic frames (the input of HSTW,
//! `hstw.rs`), plus the covariates of the token weights (stress, aligner confidence, neighbouring phone classes). Extraction runs
//! once per recording ([`extract_tokens`]); records are written and read as JSON lines ([`Token::to_json`], [`Token::from_json`]),
//! so templates can be fitted and estimators compared without touching audio again.

use crate::analysis::token_f0;
use crate::f0::track_f0;
use crate::formants::{frame_times, Method, Tracker, CEILINGS};
use crate::hstw::{harmonic_frame, HFrame, HarmonicScratch};
use crate::json::{num, parse, string, Value};

/// Phone classes of the neighbours of a vowel (consonant context, Stevens and House 1963).
pub const CTX_NAMES: [&str; 8] = [
    "none",
    "vowel",
    "stop",
    "fricative",
    "nasal",
    "liquid",
    "glide",
    "pause",
];

/// One vowel interval to extract, with the covariates the aligner and the dictionary give.
#[derive(Clone, Debug)]
pub struct TokenIn {
    pub label: String,
    pub start: f64,
    pub end: f64,
    /// CMUdict lexical stress 0, 1, 2; -1 unknown.
    pub stress: i8,
    /// Aligner posterior confidence of the interval (0..1; NaN unknown).
    pub conf: f64,
    pub prev: u8,
    pub next: u8,
    pub utt: u32,
    /// Session (LibriSpeech chapter) of the recording, 0 if none.
    pub sess: u32,
    /// Half (0/1) used by synthetic readings, 0 otherwise.
    pub half: u8,
}

#[derive(Clone, Debug)]
pub struct Token {
    pub label: String,
    pub start: f64,
    pub dur: f64,
    pub stress: i8,
    pub conf: f32,
    pub prev: u8,
    pub next: u8,
    pub utt: u32,
    pub sess: u32,
    pub half: u8,
    pub f0: f32,
    /// Per M0 ceiling, per frame: F1, F2, F3 in Hz (NaN where the tracker found fewer than three poles).
    pub formants: Vec<Vec<[f32; 3]>>,
    pub frames: Vec<HFrame>,
}

pub fn extract_tokens(pcm: &[f32], fs: u32, ivs: &[TokenIn], min_dur: f64) -> Vec<Token> {
    extract_tokens_with(pcm, fs, ivs, min_dur, None, &[])
}

/// Formants of one interval at each of the five M0 `CEILINGS`, in f32 (the `Token::formants` layout).
pub type KnownFormants = Vec<Vec<[f32; 3]>>;

/// [`extract_tokens`] with work the caller already did: `f0` = the F0 track of exactly this `pcm` (else it is tracked here) and
/// `known[i]` = the DAP (order 10) formants of interval `i` at the `CEILINGS`, when the caller tracked the very same segment with the
/// same F0 frames (the values are the ones this function would compute, so nothing changes).
pub fn extract_tokens_with(
    pcm: &[f32],
    fs: u32,
    ivs: &[TokenIn],
    min_dur: f64,
    f0: Option<&crate::f0::F0Track>,
    known: &[Option<KnownFormants>],
) -> Vec<Token> {
    let x: Vec<f64> = pcm.iter().map(|&v| v as f64).collect();
    let f0_own;
    let f0 = match f0 {
        Some(t) => t,
        None => {
            f0_own = track_f0(&x, fs);
            &f0_own
        }
    };
    let mut tracker = Tracker::default();
    let mut hs = HarmonicScratch::default();
    let mut out = Vec::new();
    for (ii, iv) in ivs.iter().enumerate() {
        let (a, b) = (
            (iv.start * fs as f64) as usize,
            ((iv.end * fs as f64) as usize).min(x.len()),
        );
        if iv.end - iv.start < min_dur || b <= a {
            continue;
        }
        let seg = &x[a..b];
        let dur = seg.len() as f64 / fs as f64;
        let f0s = token_f0(f0, iv.start, dur);
        if !f0s.iter().any(|v| v.is_finite()) {
            continue;
        }
        let formants: Vec<Vec<[f32; 3]>> = match known.get(ii).and_then(|k| k.as_ref()) {
            Some(k) => k.clone(),
            None => CEILINGS
                .iter()
                .map(|&c| {
                    let tr = tracker.track(seg, fs, c, Method::Dap, 10, &f0s);
                    tr.f.iter().map(|f| [f[0] as f32, f[1] as f32, f[2] as f32]).collect()
                })
                .collect(),
        };
        let times = frame_times(dur);
        let mut frames = Vec::new();
        for (i, t) in times.iter().enumerate() {
            let centre = a + (t * fs as f64) as usize;
            if let Some(h) = harmonic_frame(&x, fs, centre, f0s[i], &mut hs) {
                frames.push(h);
            }
        }
        let mut fv: Vec<f64> = f0s.clone();
        let f0m = crate::scale::median(&mut fv);
        out.push(Token {
            label: iv.label.clone(),
            start: iv.start,
            dur,
            stress: iv.stress,
            conf: iv.conf as f32,
            prev: iv.prev,
            next: iv.next,
            utt: iv.utt,
            sess: iv.sess,
            half: iv.half,
            f0: f0m as f32,
            formants,
            frames,
        });
    }
    out
}

impl Token {
    /// One JSON object, no newline. Frequencies are rounded to 1 Hz, dB values to 0.1 dB.
    pub fn to_json(&self) -> String {
        let fm: Vec<String> = self
            .formants
            .iter()
            .map(|c| {
                let v: Vec<String> = c
                    .iter()
                    .flat_map(|f| {
                        f.iter().map(|&x| {
                            if x.is_finite() {
                                format!("{}", x.round() as i32)
                            } else {
                                "0".into()
                            }
                        })
                    })
                    .collect();
                format!("[{}]", v.join(","))
            })
            .collect();
        let hf: Vec<String> = self
            .frames
            .iter()
            .map(|h| {
                let db: Vec<String> = h.db.iter().map(|v| format!("{:.0}", (v * 10.0).round())).collect();
                let sn: Vec<String> = h.snr.iter().map(|v| format!("{:.0}", (v * 10.0).round())).collect();
                format!("[{:.1},[{}],[{}]]", h.f0, db.join(","), sn.join(","))
            })
            .collect();
        format!(
            "{{\"v\":{},\"t\":{:.3},\"d\":{:.3},\"st\":{},\"cf\":{},\"p\":{},\"n\":{},\"u\":{},\"se\":{},\"h\":{},\"f0\":{:.1},\"fm\":[{}],\"hf\":[{}]}}",
            string(&self.label),
            self.start,
            self.dur,
            self.stress,
            num(self.conf as f64),
            self.prev,
            self.next,
            self.utt,
            self.sess,
            self.half,
            self.f0,
            fm.join(","),
            hf.join(",")
        )
    }

    pub fn from_json(v: &Value) -> Option<Token> {
        let f = |k: &str| v.get(k).and_then(Value::as_f64);
        let formants = v
            .get("fm")?
            .as_arr()?
            .iter()
            .map(|c| {
                let a: Vec<f32> = c
                    .as_arr()
                    .unwrap_or(&[])
                    .iter()
                    .map(|x| x.as_f64().unwrap_or(0.0) as f32)
                    .collect();
                a.chunks_exact(3)
                    .map(|q| {
                        let g = |x: f32| if x > 0.0 { x } else { f32::NAN };
                        [g(q[0]), g(q[1]), g(q[2])]
                    })
                    .collect()
            })
            .collect();
        let frames = v
            .get("hf")?
            .as_arr()?
            .iter()
            .filter_map(|h| {
                let h = h.as_arr()?;
                let db: Vec<f32> = h
                    .get(1)?
                    .as_arr()?
                    .iter()
                    .map(|x| x.as_f64().unwrap_or(0.0) as f32 / 10.0)
                    .collect();
                let snr: Vec<f32> = h
                    .get(2)?
                    .as_arr()?
                    .iter()
                    .map(|x| x.as_f64().unwrap_or(0.0) as f32 / 10.0)
                    .collect();
                Some(HFrame {
                    f0: h.first()?.as_f64()? as f32,
                    db,
                    snr,
                })
            })
            .collect();
        Some(Token {
            label: v.get("v")?.as_str()?.to_string(),
            start: f("t")?,
            dur: f("d")?,
            stress: f("st")? as i8,
            conf: f("cf").unwrap_or(f64::NAN) as f32,
            prev: f("p")? as u8,
            next: f("n")? as u8,
            utt: f("u")? as u32,
            sess: f("se")? as u32,
            half: f("h")? as u8,
            f0: f("f0")? as f32,
            formants,
            frames,
        })
    }
}

pub fn parse_token_line(line: &str) -> Option<Token> {
    Token::from_json(&parse(line).ok()?)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn json_round_trip() {
        let t = Token {
            label: "AA".into(),
            start: 1.25,
            dur: 0.11,
            stress: 1,
            conf: 0.8,
            prev: 2,
            next: 4,
            utt: 3,
            sess: 7,
            half: 1,
            f0: 120.5,
            formants: vec![vec![[700.0, 1200.0, f32::NAN]]; 5],
            frames: vec![HFrame {
                f0: 120.4,
                db: vec![40.5, 38.0],
                snr: vec![20.0, 15.5],
            }],
        };
        let b = parse_token_line(&t.to_json()).unwrap();
        assert_eq!(b.label, "AA");
        assert_eq!((b.utt, b.sess, b.half, b.prev, b.next, b.stress), (3, 7, 1, 2, 4, 1));
        assert_eq!(b.formants.len(), 5);
        assert!(b.formants[0][0][2].is_nan());
        assert_eq!(b.formants[0][0][0], 700.0);
        assert!((b.frames[0].db[0] - 40.5).abs() < 0.06);
        assert!((b.frames[0].snr[1] - 15.5).abs() < 0.06);
    }
}
