//! The pipeline never crashes on a bad input and writes a reason; output lines are valid JSON and deterministic.
use vocalotl_align::cnn::Model;
use vocalotl_dsp::json::{parse, Value};
use vocalotl_pipeline::process::{process_speaker, process_utt, Config, UttIn};
use vocalotl_pipeline::{text, wav};

const DICT: &[u8] = b"the dh ah0\nthe(2) dh iy0\nsea s iy1\nsee s iy1\nsaw s ao1\nsit s ih1 t\nsat s ae1 t\nbed b eh1 d\nbad b ae1 d\nfather f aa1 dh er0\n";
static MODEL: &[u8] = include_bytes!("../../align/models/align.bin");

fn tmp(name: &str, bytes: &[u8]) -> std::path::PathBuf {
    let d = std::env::temp_dir().join(format!("vocalotl-pipeline-test-{}", std::process::id()));
    std::fs::create_dir_all(&d).unwrap();
    let p = d.join(name);
    std::fs::write(&p, bytes).unwrap();
    p
}

/// A voiced buzz (150 Hz, harmonics decaying) with a slow amplitude modulation, 16 kHz.
fn buzz(secs: f64, rate: u32) -> Vec<f32> {
    (0..(secs * rate as f64) as usize)
        .map(|i| {
            let t = i as f64 / rate as f64;
            let v: f64 = (1..30)
                .map(|h| (2.0 * std::f64::consts::PI * 150.0 * h as f64 * t).sin() / h as f64)
                .sum();
            (0.2 * v * (0.6 + 0.4 * (2.0 * std::f64::consts::PI * 3.0 * t).sin())) as f32
        })
        .collect()
}

fn utt(name: &str, wavbytes: &[u8], text: &str) -> UttIn {
    UttIn {
        corpus: "test".into(),
        speaker: "s1".into(),
        utt: name.into(),
        wav: tmp(&format!("{name}.wav"), wavbytes),
        text: text.into(),
        meta: vec![("sex".into(), "F".into())],
    }
}

fn status(line: &str) -> (String, String) {
    let v = parse(line).expect("every output line is valid JSON");
    let s = v.get("status").and_then(Value::as_str).unwrap().to_string();
    (s, v.get("reason").and_then(Value::as_str).unwrap_or("").to_string())
}

#[test]
fn failures_are_reported_not_fatal() {
    let model = Model::load(MODEL).unwrap();
    let dict = text::load_cmudict(DICT);
    let cfg = Config { n_boot: 10, seed: 1, synth: None, scale_method: 1 };
    let good = wav::write16(&buzz(3.0, 16000), 16000);
    let cases: Vec<(UttIn, &str)> = vec![
        (
            UttIn {
                wav: "/nonexistent/x.wav".into(),
                ..utt("missing", &good, "the sea")
            },
            "cannot read audio",
        ),
        (utt("notwav", b"hello", "the sea"), "audio:"),
        (utt("empty", &good, "123 !!"), "empty transcript"),
        (utt("oov", &good, "zzzqx qqq"), "dictionary"),
        (
            utt(
                "short",
                &wav::write16(&buzz(0.2, 16000), 16000),
                "the sea saw the father sit",
            ),
            "too short",
        ),
    ];
    let mut outs = vec![];
    for (u, why) in &cases {
        let o = process_utt(&model, &dict, u, &cfg);
        let (st, reason) = status(&o.line);
        assert_eq!(st, "failed", "{}", o.line);
        assert!(reason.contains(why), "{reason} should contain {why}");
        outs.push(o);
    }
    // a speaker whose utterances all failed gets a failed speaker line
    let sp = process_speaker(&cases[0].0, &outs, &cfg);
    assert_eq!(status(&sp).0, "failed");
}

#[test]
fn output_is_valid_and_deterministic() {
    let model = Model::load(MODEL).unwrap();
    let dict = text::load_cmudict(DICT);
    let cfg = Config { n_boot: 10, seed: 1, synth: None, scale_method: 1 };
    let w48 = wav::write16(&buzz(4.0, 48000), 48000); // other rate: resampled to 16 kHz
    let u = utt("a", &w48, "the sea saw the father sit on the bed");
    let (a, b) = (
        process_utt(&model, &dict, &u, &cfg),
        process_utt(&model, &dict, &u, &cfg),
    );
    assert_eq!(a.line, b.line);
    let (st, reason) = status(&a.line);
    // a buzz is not speech: either a measurement or a recorded reason, never a crash
    assert!(st == "ok" || !reason.is_empty(), "{}", a.line);
    let s1 = process_speaker(&u, &[a], &cfg);
    status(&s1);
}

#[test]
fn wav_reader_formats() {
    let x = buzz(0.1, 16000);
    let w = wav::parse(&wav::write16(&x, 16000)).unwrap();
    assert_eq!((w.rate, w.samples.len()), (16000, x.len()));
    assert!((w.samples[40] - x[40]).abs() < 1e-4);
    assert!(wav::parse(b"RIFFxxxxWAVE").is_err());
}

/// Real-speech-like fixture: the synthetic Rainbow Passage recording of the app tests (public-domain LJ Speech voice through Piper,
/// `app/tests/fixtures/make_fixture.py`) with the passage text and a CMUdict subset (`tests/fixtures/rainbow.dict`: the passage's words,
/// ARPAbet vowels with stress digits, as the shipped norms and the fuse models need). The `buzz` signals above are not speech.
fn rainbow_utt() -> UttIn {
    let m = env!("CARGO_MANIFEST_DIR");
    UttIn {
        corpus: "test".into(),
        speaker: "s1".into(),
        utt: "rainbow".into(),
        wav: format!("{m}/../../app/tests/fixtures/fixture.wav").into(),
        text: std::fs::read_to_string(format!("{m}/../align/data/rainbow.txt")).unwrap().trim().into(),
        meta: vec![],
    }
}

fn json_at<'a>(v: &'a Value, path: &[&str]) -> &'a Value {
    path.iter().fold(v, |v, k| v.get(k).unwrap_or_else(|| panic!("missing {k}")))
}

/// `--scale-method` 1 (default) keeps the m0avg output; 2 gives criterion "fuse" and the m0avg value for utterance and speaker lines.
#[test]
fn scale_method_2_is_fuse_default_is_m0avg() {
    let model = Model::load(MODEL).unwrap();
    let dict = text::load_cmudict(&std::fs::read(format!("{}/tests/fixtures/rainbow.dict", env!("CARGO_MANIFEST_DIR"))).unwrap());
    let u = rainbow_utt();
    let run = |sm: u32| {
        let cfg = Config { n_boot: 20, seed: 1, synth: None, scale_method: sm };
        let outs = vec![process_utt(&model, &dict, &u, &cfg)];
        let spk = process_speaker(&u, &outs, &cfg);
        (outs[0].line.clone(), spk)
    };
    let (u1, s1) = run(1);
    let (u2, s2) = run(2);
    for (l1, l2) in [(&u1, &u2), (&s1, &s2)] {
        let (v1, v2) = (parse(l1).unwrap(), parse(l2).unwrap());
        assert_eq!(status(l1).0, "ok", "{l1}");
        assert_eq!(json_at(&v1, &["version", "scale_method"]).as_f64(), Some(1.0));
        assert_eq!(json_at(&v2, &["version", "scale_method"]).as_f64(), Some(2.0));
        // default: m0avg, no new cue fields
        assert_eq!(json_at(&v1, &["dsp", "formants", "criterion"]).as_str(), Some("m0avg"));
        assert!(v1.get("cues").unwrap().get("criterion").is_none() && v1.get("cues").unwrap().get("scale_m0avg").is_none());
        // method 2: fuse, with the m0avg value kept; the default's scale is that m0avg value
        assert_eq!(json_at(&v2, &["dsp", "formants", "criterion"]).as_str(), Some("fuse"), "{l2}");
        assert_eq!(json_at(&v2, &["cues", "criterion"]).as_str(), Some("fuse"));
        let (s_m0, s_fuse) = (
            json_at(&v2, &["cues", "scale_m0avg"]).as_f64().unwrap(),
            json_at(&v2, &["cues", "scale"]).as_f64().unwrap(),
        );
        let s_default = json_at(&v1, &["cues", "scale"]).as_f64().unwrap();
        assert!((s_m0 - s_default).abs() < 1e-9, "scale_m0avg {s_m0} vs default scale {s_default}");
        assert!(s_fuse != s_default && s_fuse > 0.5 && s_fuse < 2.0);
        // F0 and the other cues do not depend on the scale method
        assert_eq!(
            json_at(&v1, &["cues", "f0g_median_hz"]).as_f64(),
            json_at(&v2, &["cues", "f0g_median_hz"]).as_f64()
        );
    }
}
