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
    let cfg = Config { n_boot: 10, seed: 1, synth: None };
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
    let cfg = Config { n_boot: 10, seed: 1, synth: None };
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
