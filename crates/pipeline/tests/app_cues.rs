//! Cue parity between the batch pipeline (which produced the model's training cues) and the app: the pipeline's cues on the committed
//! synthetic fixture, and on the same audio with mains hum added, are the golden `app/tests/fixtures/parity/model_cues.json`. The app's
//! path (`app/src/lib/m3cues.test.ts`) runs on the same audio and is compared with the same golden, cue by cue, to the tolerances stated there.
//! Audio: the Rainbow Passage part of `fixture.wav` (13 s of session check and noise before it, 2 s after it), alone. Hum: 50 Hz at 0.01
//! amplitude plus 0.005 at 100 and 150 Hz (about -37 dBFS), added to the 16-bit samples and rounded back to 16 bit.
//! Regenerate after a deliberate change: `UPDATE_GOLDEN=1 cargo test --release --test app_cues` and review the diff.
use vocalotl_dsp::json::{parse, Value};
use vocalotl_align::cnn::Model;
use vocalotl_pipeline::process::{process_utt, Config, UttIn};
use vocalotl_pipeline::{text, wav};

static MODEL: &[u8] = include_bytes!("../../align/models/align.bin");
const ROOT: &str = concat!(env!("CARGO_MANIFEST_DIR"), "/../..");

fn passage_audio(hum: bool) -> Vec<f32> {
    let b = std::fs::read(format!("{ROOT}/app/tests/fixtures/fixture.wav")).unwrap();
    let w = wav::parse(&b).unwrap();
    assert_eq!(w.rate, 16000);
    let (a, z) = (13 * 16000, w.samples.len() - 2 * 16000);
    w.samples[a..z]
        .iter()
        .enumerate()
        .map(|(i, &v)| {
            let x = v as f64 * 32768.0;
            let t = i as f64 / 16000.0;
            let h = if hum {
                let tau = 2.0 * std::f64::consts::PI;
                32768.0 * (0.01 * (tau * 50.0 * t).sin() + 0.005 * (tau * 100.0 * t).sin() + 0.005 * (tau * 150.0 * t).sin())
            } else {
                0.0
            };
            ((x + h).round().clamp(-32768.0, 32767.0) / 32768.0) as f32
        })
        .collect()
}

fn num(v: Option<&Value>) -> Option<f64> {
    v.and_then(Value::as_f64)
}

fn cues_of(hum: bool) -> Vec<(&'static str, Option<f64>)> {
    let model = Model::load(MODEL).unwrap();
    let dict = text::load_cmudict(&std::fs::read(format!("{ROOT}/crates/pipeline/tests/fixtures/rainbow.dict")).unwrap());
    let path = std::env::temp_dir().join(format!("vocalotl-app-cues-{}-{hum}.wav", std::process::id()));
    std::fs::write(&path, wav::write16(&passage_audio(hum), 16000)).unwrap();
    let u = UttIn {
        corpus: "test".into(),
        speaker: "s".into(),
        utt: "u".into(),
        wav: path,
        text: std::fs::read_to_string(format!("{ROOT}/crates/align/data/rainbow.txt")).unwrap(),
        meta: vec![],
    };
    let cfg = Config { n_boot: 100, seed: 1, synth: None, scale_method: 2 };
    let line = process_utt(&model, &dict, &u, &cfg).line;
    let v = parse(&line).unwrap();
    assert_eq!(v.get("status").and_then(Value::as_str), Some("ok"), "{line}");
    let c = v.get("cues").unwrap();
    let w = v.get("dsp").unwrap().get("weight").unwrap();
    let ci = c.get("scale_ci95").and_then(Value::as_arr).unwrap();
    vec![
        ("f0g_median_hz", num(c.get("f0g_median_hz"))),
        ("f0g_median_st_re100", num(c.get("f0g_median_st_re100"))),
        ("f0g_p90_st_re100", num(c.get("f0g_p90_st_re100"))),
        ("f0g_sd_st", num(c.get("f0g_sd_st"))),
        ("f0g_uncensored_frames", num(c.get("f0g_uncensored_frames"))),
        ("scale", num(c.get("scale"))),
        ("scale_ci95_lo", ci[0].as_f64()),
        ("scale_ci95_hi", ci[1].as_f64()),
        ("f2_norm_median", num(c.get("f2_norm_median"))),
        ("s_peak_hz_median", num(c.get("s_peak_hz_median"))),
        ("vowel_dispersion", num(c.get("vowel_dispersion"))),
        ("h1h2_star_db", num(w.get("h1h2_star_db"))),
        ("cpps_praat_vowels_db", num(w.get("cpps_praat_vowels_db"))),
    ]
}

fn to_json(clean: &[(&str, Option<f64>)], hum: &[(&str, Option<f64>)]) -> String {
    let one = |v: &[(&str, Option<f64>)]| {
        v.iter()
            .map(|(k, x)| format!("  \"{k}\": {}", x.map_or("null".into(), |x| format!("{x:?}"))))
            .collect::<Vec<_>>()
            .join(",\n")
    };
    format!("{{\n\"clean\": {{\n{}\n}},\n\"hum\": {{\n{}\n}}\n}}\n", one(clean), one(hum))
}

#[test]
fn pipeline_cues_equal_the_committed_golden() {
    let (clean, hum) = (cues_of(false), cues_of(true));
    let path = format!("{ROOT}/app/tests/fixtures/parity/model_cues.json");
    let now = to_json(&clean, &hum);
    if std::env::var("UPDATE_GOLDEN").is_ok() {
        std::fs::write(&path, &now).unwrap();
        return;
    }
    let gold = parse(&std::fs::read_to_string(&path).unwrap()).unwrap();
    for (name, set) in [("clean", &clean), ("hum", &hum)] {
        for (k, x) in set {
            let g = gold.get(name).unwrap().get(k).and_then(Value::as_f64);
            match (x, g) {
                (Some(x), Some(g)) => assert!((x - g).abs() <= 1e-9 + 1e-8 * g.abs(), "{name}.{k}: {x} vs {g}"),
                (None, None) => {}
                _ => panic!("{name}.{k}: {x:?} vs {g:?}"),
            }
        }
    }
}
