//! F0 tracker and end-to-end API checks on the parity fixtures.

use vocalotl_dsp::analysis::analyze_json;
use vocalotl_dsp::f0::track_f0;
use vocalotl_dsp::json::{parse, Value};

fn f32s(path: &str) -> Vec<f32> {
    std::fs::read(path)
        .unwrap()
        .chunks_exact(4)
        .map(|c| f32::from_le_bytes([c[0], c[1], c[2], c[3]]))
        .collect()
}

const DIR: &str = concat!(env!("CARGO_MANIFEST_DIR"), "/tests/fixtures");

#[test]
fn f0_synthetic_matches_truth() {
    let meta = parse(&std::fs::read_to_string(format!("{DIR}/synth.json")).unwrap()).unwrap();
    let audio = f32s(&format!("{DIR}/synth.f32"));
    let (mut worst_med, mut worst_p90) = (0.0f64, 0.0f64);
    let mut n = 0;
    for t in meta.get("tokens").unwrap().as_arr().unwrap() {
        let o = t.get("offset").unwrap().as_f64().unwrap() as usize;
        let len = t.get("n").unwrap().as_f64().unwrap() as usize;
        let x: Vec<f64> = audio[o..o + len].iter().map(|&v| v as f64).collect();
        let s = track_f0(&x, 16000).summary();
        let tm = t.get("f0_median").unwrap().as_f64().unwrap();
        let tp = t.get("f0_p90").unwrap().as_f64().unwrap();
        worst_med = worst_med.max((s.median_hz / tm - 1.0).abs());
        // p90 of the voiced track in Hz vs truth
        let p90_hz = 100.0 * 2f64.powf(s.p90_st / 12.0);
        worst_p90 = worst_p90.max((p90_hz / tp - 1.0).abs());
        n += 1;
    }
    println!(
        "F0 synth ({n} tokens, 100-350 Hz): worst median error {:.2}%  worst p90 error {:.2}%",
        worst_med * 100.0,
        worst_p90 * 100.0
    );
    assert!(worst_med < 0.02 && worst_p90 < 0.03);
}

#[test]
fn f0_real_vs_praat() {
    let meta = parse(&std::fs::read_to_string(format!("{DIR}/real.json")).unwrap()).unwrap();
    let p = meta.get("praat_f0").unwrap();
    let x: Vec<f64> = f32s(&format!("{DIR}/real_clip.f32"))
        .iter()
        .map(|&v| v as f64)
        .collect();
    let s = track_f0(&x, 16000).summary();
    let g = |k: &str| p.get(k).unwrap().as_f64().unwrap();
    println!(
        "F0 real 15 s: median {:.2} Hz (Praat {:.2}), median st {:.2} ({:.2}), p90 st {:.2} ({:.2}), sd st {:.2} ({:.2}), voiced {:.2} ({:.2})",
        s.median_hz, g("median_hz"), s.median_st, g("median_st"), s.p90_st, g("p90_st"), s.sd_st, g("sd_st"), s.voiced_frac, g("voiced_frac")
    );
    assert!((s.median_st - g("median_st")).abs() < 0.5);
    assert!((s.p90_st - g("p90_st")).abs() < 1.0);
}

/// Group-1 synthetic speaker: (recording, interval JSON objects, norms JSON body, true scale).
fn synth_speaker() -> (Vec<f32>, Vec<String>, String, f64) {
    let meta = parse(&std::fs::read_to_string(format!("{DIR}/synth.json")).unwrap()).unwrap();
    let audio = f32s(&format!("{DIR}/synth.f32"));
    let mut pcm: Vec<f32> = Vec::new();
    let mut ivs = Vec::new();
    let mut s_true = 0.0;
    for t in meta.get("tokens").unwrap().as_arr().unwrap() {
        if t.get("group").unwrap().as_f64().unwrap() != 1.0 {
            continue;
        }
        s_true = t.get("s_true").unwrap().as_f64().unwrap();
        let o = t.get("offset").unwrap().as_f64().unwrap() as usize;
        let n = t.get("n").unwrap().as_f64().unwrap() as usize;
        pcm.extend(std::iter::repeat_n(0.0, 1600));
        let st = pcm.len() as f64 / 16000.0;
        pcm.extend_from_slice(&audio[o..o + n]);
        ivs.push(format!(
            "{{\"label\":\"{}\",\"start\":{st},\"end\":{}}}",
            t.get("vowel").unwrap().as_str().unwrap(),
            st + n as f64 / 16000.0
        ));
    }
    let mut norms = String::new();
    if let Some(Value::Obj(o)) = meta.get("norms") {
        for (k, v) in o {
            let a = v.as_arr().unwrap();
            norms += &format!(
                "\"{k}\":[{},{},{}],",
                a[0].as_f64().unwrap(),
                a[1].as_f64().unwrap(),
                a[2].as_f64().unwrap()
            );
        }
    }
    (pcm, ivs, norms.trim_end_matches(',').to_string(), s_true)
}

#[test]
fn api_end_to_end_synthetic_speaker() {
    let (pcm, ivs, norms, s_true) = synth_speaker();
    let req = format!(
        "{{\"intervals\":[{}],\"norms\":{{{}}},\"method\":\"dap\",\"bootstrap\":200}}",
        ivs.join(","),
        norms
    );
    let out = analyze_json(&pcm, 16000, &req);
    println!("{out}");
    let v = parse(&out).unwrap();
    let f = v.get("formants").unwrap();
    let s = f.get("scale").unwrap().as_f64().unwrap();
    let ci = f.get("scale_ci95").unwrap().as_arr().unwrap();
    let (lo, hi) = (ci[0].as_f64().unwrap(), ci[1].as_f64().unwrap());
    println!("s = {s:.4} [{lo:.4}, {hi:.4}] true {s_true:.4}");
    assert!((s / s_true - 1.0).abs() < 0.04, "scale off by more than 4%");
    assert!(lo <= s && s <= hi);
    assert!(v.get("f0").unwrap().get("median_hz").unwrap().as_f64().unwrap() > 90.0);
    assert!(v.get("weight").unwrap().get("n_tokens").unwrap().as_f64().unwrap() > 0.0);
}

#[test]
fn api_scale_method_2_is_fuse_and_matches_the_m3b_path() {
    use vocalotl_dsp::m3b::Models;
    use vocalotl_dsp::tokens::{extract_tokens, TokenIn};
    let (pcm, ivs, _, s_true) = synth_speaker();
    // fuse uses the frozen models' ARPA norms, not the request's, so the synthetic labels are renamed to ARPA and the request keeps the shipped ARPA norms. The synthetic
    // vowel positions are not the real-speaker norms', hence fuse is compared with the m3b path and m0avg, not with s_true.
    fn arpa(l: &str) -> &str {
        match l {
        "E" => "EH",
        "a" => "AA",
        "i" => "IY",
        "o" => "AO",
        "u" => "UW",
        o => o,
        }
    }
    let ivs: Vec<String> = ivs
        .iter()
        .map(|j| {
            let v = parse(j).unwrap();
            format!(
                "{{\"label\":\"{}\",\"start\":{},\"end\":{}}}",
                arpa(v.get("label").unwrap().as_str().unwrap()),
                v.get("start").unwrap().as_f64().unwrap(),
                v.get("end").unwrap().as_f64().unwrap()
            )
        })
        .collect();
    let body = |sm: &str| {
        format!(
            "{{\"intervals\":[{}],\"method\":\"dap\",\"bootstrap\":200,\"seed\":7{sm}}}",
            ivs.join(",")
        )
    };
    let m1 = parse(&analyze_json(&pcm, 16000, &body(""))).unwrap();
    let m2 = parse(&analyze_json(&pcm, 16000, &body(",\"scale_method\":2"))).unwrap();
    let (f1, f2) = (m1.get("formants").unwrap(), m2.get("formants").unwrap());
    assert_eq!(f1.get("criterion").unwrap().as_str().unwrap(), "m0avg");
    assert!(f1.get("scale_m0avg").is_none(), "method 1 output has no new fields");
    assert_eq!(f2.get("criterion").unwrap().as_str().unwrap(), "fuse");
    let s = f2.get("scale").unwrap().as_f64().unwrap();
    let s0 = f2.get("scale_m0avg").unwrap().as_f64().unwrap();
    assert!((s0 - f1.get("scale").unwrap().as_f64().unwrap()).abs() < 1e-9, "scale_m0avg is the old value");
    let ci = f2.get("scale_ci95").unwrap().as_arr().unwrap();
    let (lo, hi) = (ci[0].as_f64().unwrap(), ci[1].as_f64().unwrap());
    println!("synthetic speaker: fuse {s:.5} [{lo:.5}, {hi:.5}], m0avg {s0:.5}, true {s_true:.5}");
    assert!(lo <= s && s <= hi);

    // The m3b path: the same models file, the same tokens (min duration 0.04 s), 100 draws, the request's seed.
    let models = Models::from_json(
        &std::fs::read_to_string(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/m3b/models_real_dev.json")).unwrap(),
    )
    .unwrap();
    let tin: Vec<TokenIn> = ivs
        .iter()
        .map(|j| {
            let v = parse(j).unwrap();
            TokenIn {
                label: v.get("label").unwrap().as_str().unwrap().to_string(),
                start: v.get("start").unwrap().as_f64().unwrap(),
                end: v.get("end").unwrap().as_f64().unwrap(),
                stress: -1,
                conf: f64::NAN,
                prev: 0,
                next: 0,
                utt: 0,
                sess: 0,
                half: 0,
            }
        })
        .collect();
    let toks = extract_tokens(&pcm, 16000, &tin, 0.04);
    let refs: Vec<_> = toks.iter().collect();
    let r = models.full(&refs, 100, 7);
    assert!((r.fuse.exp() - s).abs() < 1e-6, "analyze fuse {s} vs m3b {}", r.fuse.exp());
    // the reduced reading analyze uses (no token-weighted estimators, per-token and per-frame work shared by the draws) is the same, bit for bit
    let rf = models.full_fuse(&refs, 100, 7);
    let bits = |r: &vocalotl_dsp::m3b::Reading| {
        [r.m0, r.hs, r.lam, r.sd_m0, r.sd_hs, r.corr, r.fuse, r.neff_ceil, r.ceil, r.n_tokens as f64].map(f64::to_bits)
    };
    assert_eq!(bits(&r), bits(&rf), "full_fuse differs from full");
}

#[test]
fn api_scale_method_2_falls_back_to_m0avg_without_usable_tokens() {
    let (pcm, ivs, norms, _) = synth_speaker();
    // one token only: HSTW/bootstrap cannot give a fuse reading
    let req = format!(
        "{{\"intervals\":[{}],\"norms\":{{{}}},\"scale_method\":2}}",
        ivs[0], norms
    );
    let v = parse(&analyze_json(&pcm, 16000, &req)).unwrap();
    let f = v.get("formants").unwrap();
    assert_eq!(f.get("criterion").unwrap().as_str().unwrap(), "m0avg");
    assert!(f.get("scale_m0avg").is_none());
}

#[test]
fn api_reports_bad_request() {
    let out = analyze_json(&[0.0; 100], 16000, "{not json");
    assert!(out.contains("error"));
}

#[test]
fn weight_measures_sanity() {
    use vocalotl_dsp::f0::F0Track;
    use vocalotl_dsp::weight::token_weight;
    let fs = 16000u32;
    let f0 = 150.0;
    // harmonic tone: H1 12 dB above H2, harmonics decaying 12 dB/octave
    let x: Vec<f64> = (0..8000)
        .map(|i| {
            let t = i as f64 / fs as f64;
            (1..=20)
                .map(|h| {
                    10f64.powf(-12.0 * (h as f64).log2() / 20.0)
                        * (2.0 * std::f64::consts::PI * f0 * h as f64 * t).sin()
                })
                .sum()
        })
        .collect();
    let track = F0Track {
        hop: 0.01,
        f0: vec![f0; 60],
        voiced_prob: vec![1.0; 60],
    };
    let w = token_weight(&x, fs, 0.0, &track, None).unwrap();
    let mut seed = 12345u64;
    let noise: Vec<f64> = (0..8000)
        .map(|_| {
            seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            (seed >> 33) as f64 / (1u64 << 31) as f64 - 0.5
        })
        .collect();
    let wn = token_weight(&noise, fs, 0.0, &track, None).unwrap();
    println!(
        "H1-H2 {:.2} dB (set 12), CPPS tone {:.2} dB vs noise {:.2} dB",
        w.h1h2_db, w.cpps_db, wn.cpps_db
    );
    assert!((w.h1h2_db - 12.0).abs() < 1.0);
    assert!(w.cpps_db > wn.cpps_db + 5.0);
}

#[test]
fn default_method_and_shipped_norms_report_the_new_fields() {
    let meta = parse(&std::fs::read_to_string(format!("{DIR}/synth.json")).unwrap()).unwrap();
    let audio = f32s(&format!("{DIR}/synth.f32"));
    let arpa = [
        ("i", "IY"),
        ("I", "IH"),
        ("E", "EH"),
        ("ae", "ae"),
        ("a", "AA"),
        ("o", "AO"),
        ("U", "UH"),
        ("u", "UW"),
        ("V", "ah1"),
        ("er", "ER"),
    ];
    let mut pcm: Vec<f32> = Vec::new();
    let mut ivs = Vec::new();
    for t in meta.get("tokens").unwrap().as_arr().unwrap() {
        if t.get("group").unwrap().as_f64().unwrap() != 1.0 {
            continue;
        }
        let o = t.get("offset").unwrap().as_f64().unwrap() as usize;
        let n = t.get("n").unwrap().as_f64().unwrap() as usize;
        pcm.extend(std::iter::repeat_n(0.0, 1600));
        let st = pcm.len() as f64 / 16000.0;
        pcm.extend_from_slice(&audio[o..o + n]);
        let v = t.get("vowel").unwrap().as_str().unwrap();
        let lab = arpa.iter().find(|(a, _)| *a == v).unwrap().1;
        ivs.push(format!(
            "{{\"label\":\"{lab}\",\"start\":{st},\"end\":{}}}",
            st + n as f64 / 16000.0
        ));
    }
    let req = format!(
        "{{\"intervals\":[{}],\"method\":\"dap\",\"bootstrap\":100}}",
        ivs.join(",")
    );
    let out = analyze_json(&pcm, 16000, &req);
    let v = parse(&out).unwrap();
    let f = v.get("formants").unwrap();
    assert_eq!(f.get("criterion").unwrap().as_str().unwrap(), "m0avg");
    assert!(f.get("norms").unwrap().as_str().unwrap().starts_with("arpa_norms_m1v2"));
    assert!(
        f.get("tokens_used").unwrap().as_f64().unwrap() >= 8.0,
        "labels must match the shipped norms"
    );
    let s = f.get("scale").unwrap().as_f64().unwrap();
    let get2 = |k: &str| {
        let a = f.get(k).unwrap().as_arr().unwrap();
        (a[0].as_f64().unwrap(), a[1].as_f64().unwrap())
    };
    let (rlo, rhi) = get2("scale_ci95_raw");
    let (lo, hi) = get2("scale_ci95");
    let k = f.get("ci_inflation").unwrap().as_f64().unwrap();
    assert_eq!(k, 1.95);
    assert!(lo < rlo && rhi < hi && lo < s && s < hi);
    // inflation is applied in log space about s
    assert!(((s / lo).ln() - k * (s / rlo).ln()).abs() < 1e-9);
    assert!(((hi / s).ln() - k * (rhi / s).ln()).abs() < 1e-9);
    let w: f64 = f
        .get("ceiling_weights")
        .unwrap()
        .as_arr()
        .unwrap()
        .iter()
        .map(|x| x.as_f64().unwrap())
        .sum();
    assert!((w - 1.0).abs() < 1e-9);
    let ne = f.get("n_eff_ceilings").unwrap().as_f64().unwrap();
    assert!((1.0..=5.0).contains(&ne));
}
