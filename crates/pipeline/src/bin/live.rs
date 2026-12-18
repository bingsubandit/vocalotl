//! vocalotl-live: data of the live resonance research (`docs/research/prereg-live-resonance.md`). Not part of the app.
//! usage: vocalotl-live --manifest M.tsv --cmudict D --out OUT.jsonl [--threads N] [--n-a 4] [--n-world 4]
//! Manifest as for vocalotl-cues (meta `sex=F|M`). A speaker's first `n-a` usable-or-not utterances in manifest order are take A (the
//! saved take), the rest take B (the live session). A unit `ID~variant` holds WORLD copies of the first `n-world` utterances of B.
//! Per unit, one JSON line: the saved-take fuse scale (ln) of A, B, the first n-world utterances of B (base) or of the copies (variant),
//! and the live runs of the candidates (`vocalotl_dsp::live`) on the stream of B (base) or of the copies, joined with 0.3 s of silence;
//! the held-vowel candidate on streams of the aligned /IY/ and /UW/ intervals of the same audio (the alignment only cuts the test
//! material; the estimator sees audio and the vowel name). Readings every 0.1 s.
use std::io::Write;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{mpsc, Arc};
use vocalotl_align::cnn::Model;
use vocalotl_dsp::json::{num, parse, string, Value};
use vocalotl_dsp::live::{run_stream, Kind, LiveModels};
use vocalotl_pipeline::process::{process_speaker, process_utt, Config, UttIn, UttOut};
use vocalotl_pipeline::text;

static MODEL: &[u8] = include_bytes!("../../../align/models/align.bin");
const FS: u32 = 16000;
const UTT_GAP_S: f64 = 0.3;
const VOWEL_GAP_S: f64 = 0.05;
const UPDATE_S: f64 = 0.1;

fn arg(a: &[String], k: &str) -> Option<String> {
    a.iter().position(|x| x == k).and_then(|i| a.get(i + 1).cloned())
}

/// ln of the pooled saved-take scale and its criterion (fuse, or m0avg when fuse could not be computed).
fn saved(outs: &[UttOut], first: Option<&UttIn>, cfg: &Config) -> (f64, String) {
    let Some(first) = first else {
        return (f64::NAN, "none".into());
    };
    if outs.is_empty() {
        return (f64::NAN, "none".into());
    }
    let Ok(v) = parse(&process_speaker(first, outs, cfg)) else {
        return (f64::NAN, "parse".into());
    };
    let c = v.get("cues");
    let s = c
        .and_then(|c| c.get("scale"))
        .and_then(Value::as_f64)
        .unwrap_or(f64::NAN);
    let crit = c
        .and_then(|c| c.get("criterion"))
        .and_then(Value::as_str)
        .unwrap_or("failed")
        .to_string();
    (s.ln(), crit)
}

fn join(parts: &[&[f32]], gap_s: f64) -> Vec<f32> {
    let gap = (gap_s * FS as f64) as usize;
    let mut v = vec![0f32; gap];
    for p in parts {
        v.extend_from_slice(p);
        v.extend(std::iter::repeat(0f32).take(gap));
    }
    v
}

fn arr(v: &[f64], dec: usize) -> String {
    format!(
        "[{}]",
        v.iter()
            .map(|x| if x.is_finite() {
                format!("{x:.dec$}")
            } else {
                "null".into()
            })
            .collect::<Vec<_>>()
            .join(",")
    )
}

fn runs(stream: &[f32], kinds: &[(Kind, f64, f64)], lm: &LiveModels) -> Vec<String> {
    let x: Vec<f64> = stream.iter().map(|&v| v as f64).collect();
    let f0 = vocalotl_dsp::f0::track_f0(&x, FS);
    let st = std::time::Instant::now();
    let mut clock = || st.elapsed().as_secs_f64();
    kinds
        .iter()
        .map(|&(k, w, minv)| {
            let r = run_stream(stream, FS, &f0, k, w, UPDATE_S, minv, lm, &mut clock);
            let el: Vec<f64> = r.eligible.iter().map(|&b| if b { 1.0 } else { 0.0 }).collect();
            let ms: Vec<f64> = r.cost_s.iter().map(|c| c * 1e3).collect();
            format!(
                "{{\"kind\":{},\"window_s\":{},\"value\":{},\"eligible\":{},\"cost_ms\":{}}}",
                string(&k.name()),
                num(w),
                arr(&r.value, 4),
                arr(&el, 0),
                arr(&ms, 2)
            )
        })
        .collect()
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let (Some(man), Some(cm), Some(out)) = (arg(&a, "--manifest"), arg(&a, "--cmudict"), arg(&a, "--out")) else {
        eprintln!(
            "usage: vocalotl-live --manifest M.tsv --cmudict D --out OUT.jsonl [--threads N] [--n-a 4] [--n-world 4]"
        );
        std::process::exit(2)
    };
    let n_a: usize = arg(&a, "--n-a").and_then(|v| v.parse().ok()).unwrap_or(4);
    let n_world: usize = arg(&a, "--n-world").and_then(|v| v.parse().ok()).unwrap_or(4);
    let dict = Arc::new(text::load_cmudict(&std::fs::read(cm).expect("cmudict")));
    let dir = std::path::Path::new(&man)
        .parent()
        .unwrap_or(std::path::Path::new("."))
        .to_path_buf();
    let mut units: Vec<(String, String, Vec<UttIn>)> = vec![]; // (unit, sex, utterances)
    for l in std::fs::read_to_string(&man)
        .expect("manifest")
        .lines()
        .filter(|l| !l.trim().is_empty() && !l.starts_with('#'))
    {
        let f: Vec<&str> = l.split('\t').collect();
        if f.len() < 5 {
            continue;
        }
        let sex = f
            .get(5)
            .and_then(|m| m.split(';').find_map(|kv| kv.strip_prefix("sex=")))
            .unwrap_or("?")
            .to_string();
        let u = UttIn {
            corpus: f[0].into(),
            speaker: f[1].into(),
            utt: f[2].into(),
            wav: dir.join(f[3]),
            text: f[4].into(),
            meta: vec![],
        };
        match units.iter_mut().find(|x| x.0 == f[1]) {
            Some(x) => x.2.push(u),
            None => units.push((f[1].to_string(), sex, vec![u])),
        }
    }
    let threads = arg(&a, "--threads")
        .and_then(|v| v.parse().ok())
        .unwrap_or_else(|| std::thread::available_parallelism().map_or(1, |n| n.get()));
    let model = Arc::new(Model::load(MODEL).expect("embedded aligner model"));
    let lm = Arc::new(LiveModels::frozen());
    let units = Arc::new(units);
    let next = Arc::new(AtomicUsize::new(0));
    let (tx, rx) = mpsc::channel::<(usize, String)>();
    let mut hs = vec![];
    for _ in 0..threads.max(1) {
        let (units, next, tx, model, dict, lm) = (
            units.clone(),
            next.clone(),
            tx.clone(),
            model.clone(),
            dict.clone(),
            lm.clone(),
        );
        hs.push(std::thread::spawn(move || {
            let cfg = Config {
                n_boot: 100,
                seed: 1,
                synth: None,
                scale_method: 2,
            };
            loop {
                let i = next.fetch_add(1, Ordering::SeqCst);
                if i >= units.len() {
                    break;
                }
                let (unit, sex, uts) = &units[i];
                let (id, var) = unit.split_once('~').unwrap_or((unit.as_str(), ""));
                let outs: Vec<UttOut> = uts.iter().map(|u| process_utt(&model, &dict, u, &cfg)).collect();
                let base = var.is_empty();
                let (a_rng, b_rng, w_rng) = if base {
                    let na = n_a.min(outs.len());
                    (0..na, na..outs.len(), na..(na + n_world).min(outs.len()))
                } else {
                    (0..0, 0..outs.len(), 0..outs.len())
                };
                // process_speaker pools the usable utterances of a range itself
                let sv = |r: std::ops::Range<usize>| saved(&outs[r.clone()], uts.get(r.start), &cfg);
                let (fa, ca) = sv(a_rng.clone());
                let (fb, cb) = sv(b_rng.clone());
                let (fw, cw) = sv(w_rng.clone());
                let pcm_of = |r: std::ops::Range<usize>| -> Vec<&[f32]> {
                    outs[r]
                        .iter()
                        .filter_map(|o| o.audio_and_vowels().map(|x| x.0))
                        .collect()
                };
                let vowel_stream = |r: std::ops::Range<usize>, v: &str| -> Vec<f32> {
                    let mut parts: Vec<&[f32]> = vec![];
                    for o in &outs[r] {
                        if let Some((p, vs)) = o.audio_and_vowels() {
                            for (l, s, e) in vs {
                                if l == v {
                                    let (x, y) = ((s * FS as f64) as usize, ((e * FS as f64) as usize).min(p.len()));
                                    if y > x {
                                        parts.push(&p[x..y]);
                                    }
                                }
                            }
                        }
                    }
                    join(&parts, VOWEL_GAP_S)
                };
                let speech_kinds = [
                    (Kind::FreeHstw, 3.0, 1.0),
                    (Kind::FreeHstw, 6.0, 2.0),
                    (Kind::PooledFormant, 3.0, 1.0),
                    (Kind::PooledFormant, 6.0, 2.0),
                ];
                let mut fields = vec![
                    format!("\"unit\":{}", string(unit)),
                    format!("\"id\":{}", string(id)),
                    format!("\"variant\":{}", string(var)),
                    format!("\"sex\":{}", string(sex)),
                    format!("\"n_utts\":{}", outs.len()),
                    format!("\"n_ok\":{}", outs.iter().filter(|o| o.ok()).count()),
                    format!("\"saved_a\":{},\"crit_a\":{}", num(fa), string(&ca)),
                    format!("\"saved_b\":{},\"crit_b\":{}", num(fb), string(&cb)),
                    format!("\"saved_w\":{},\"crit_w\":{}", num(fw), string(&cw)),
                ];
                let streams: Vec<(&str, std::ops::Range<usize>)> = if base {
                    vec![("b", b_rng.clone()), ("w", w_rng.clone())]
                } else {
                    vec![("w", w_rng.clone())]
                };
                for (name, r) in streams {
                    let s = join(&pcm_of(r.clone()), UTT_GAP_S);
                    let mut rs = runs(&s, &speech_kinds, &lm);
                    for v in ["IY", "UW"] {
                        let vs = vowel_stream(r.clone(), v);
                        let k = if v == "IY" {
                            Kind::HeldVowel("IY")
                        } else {
                            Kind::HeldVowel("UW")
                        };
                        rs.extend(runs(&vs, &[(k, 1.0, 0.5)], &lm));
                    }
                    fields.push(format!(
                        "\"stream_{name}\":{{\"dur_s\":{},\"runs\":[{}]}}",
                        num(s.len() as f64 / FS as f64),
                        rs.join(",")
                    ));
                }
                let _ = tx.send((i, format!("{{{}}}", fields.join(","))));
                eprintln!("{unit} done");
            }
        }));
    }
    drop(tx);
    let mut res: Vec<(usize, String)> = rx.iter().collect();
    for h in hs {
        let _ = h.join();
    }
    res.sort_by_key(|x| x.0);
    let mut f = std::io::BufWriter::new(std::fs::File::create(out).expect("out"));
    for (_, l) in &res {
        writeln!(f, "{l}").unwrap();
    }
    eprintln!("{} units", res.len());
}
