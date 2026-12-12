//! vocalotl-tokens: aligned vowel tokens (formant tracks at the M0 ceilings and harmonic frames) per speaker, for the M3b estimators.
//! usage: vocalotl-tokens --manifest M.tsv --cmudict D --out OUT.jsonl [--threads N]
//! Manifest as for vocalotl-cues; the last column may carry `chapter=NNN`. A speaker id `ID~variant` is a processed copy of speaker ID
//! (WORLD warps): its line has id ID and the variant name. One JSON line per speaker, in first-appearance order.
use std::io::Write;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{mpsc, Arc};
use vocalotl_align::cnn::Model;
use vocalotl_pipeline::process::{load_stress, token_utt, UttIn};
use vocalotl_pipeline::text;

static MODEL: &[u8] = include_bytes!("../../../align/models/align.bin");

fn arg(a: &[String], k: &str) -> Option<String> {
    a.iter().position(|x| x == k).and_then(|i| a.get(i + 1).cloned())
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let (Some(man), Some(cm), Some(out)) = (arg(&a, "--manifest"), arg(&a, "--cmudict"), arg(&a, "--out")) else {
        eprintln!("usage: vocalotl-tokens --manifest M.tsv --cmudict D --out OUT.jsonl [--threads N]");
        std::process::exit(2)
    };
    let bytes = std::fs::read(cm).expect("cmudict");
    let dict = Arc::new(text::load_cmudict(&bytes));
    let stress = Arc::new(load_stress(&bytes));
    let dir = std::path::Path::new(&man)
        .parent()
        .unwrap_or(std::path::Path::new("."))
        .to_path_buf();
    let mut order: Vec<String> = vec![];
    let mut utt_n: std::collections::HashMap<String, u32> = Default::default();
    let mut uts: Vec<(UttIn, u32, u32)> = vec![];
    for l in std::fs::read_to_string(&man)
        .expect("manifest")
        .lines()
        .filter(|l| !l.trim().is_empty() && !l.starts_with('#'))
    {
        let f: Vec<&str> = l.split('\t').collect();
        if f.len() < 5 {
            continue;
        }
        if !order.iter().any(|s| s == f[1]) {
            order.push(f[1].to_string());
        }
        let n = utt_n.entry(f[1].to_string()).or_insert(0);
        let chapter = f
            .get(5)
            .and_then(|m| m.split(';').find_map(|kv| kv.strip_prefix("chapter=")))
            .and_then(|c| c.parse().ok())
            .unwrap_or(0);
        uts.push((
            UttIn {
                corpus: f[0].into(),
                speaker: f[1].into(),
                utt: f[2].into(),
                wav: dir.join(f[3]),
                text: f[4].into(),
                meta: vec![],
            },
            *n,
            chapter,
        ));
        *n += 1;
    }
    let threads = arg(&a, "--threads")
        .and_then(|v| v.parse().ok())
        .unwrap_or_else(|| std::thread::available_parallelism().map_or(1, |n| n.get()));
    let model = Arc::new(Model::load(MODEL).expect("embedded aligner model"));
    let uts = Arc::new(uts);
    let next = Arc::new(AtomicUsize::new(0));
    let (tx, rx) = mpsc::channel::<(usize, Result<Vec<String>, String>)>();
    let mut hs = vec![];
    for _ in 0..threads.max(1) {
        let (uts, next, tx, model, dict, stress) = (
            uts.clone(),
            next.clone(),
            tx.clone(),
            model.clone(),
            dict.clone(),
            stress.clone(),
        );
        hs.push(std::thread::spawn(move || loop {
            let i = next.fetch_add(1, Ordering::SeqCst);
            if i >= uts.len() {
                break;
            }
            let (u, k, ch) = &uts[i];
            let r = token_utt(&model, &dict, &stress, u, *k, *ch).map(|t| t.iter().map(|x| x.to_json()).collect());
            let _ = tx.send((i, r));
        }));
    }
    drop(tx);
    let mut by: std::collections::HashMap<String, Vec<String>> = Default::default();
    let (mut ok, mut failed) = (0, 0);
    let mut res: Vec<(usize, Result<Vec<String>, String>)> = rx.iter().collect();
    res.sort_by_key(|x| x.0);
    for (i, r) in res {
        match r {
            Ok(t) => {
                ok += 1;
                by.entry(uts[i].0.speaker.clone()).or_default().extend(t);
            }
            Err(e) => {
                failed += 1;
                eprintln!("failed {}: {e}", uts[i].0.utt);
            }
        }
    }
    for h in hs {
        let _ = h.join();
    }
    let mut f = std::io::BufWriter::new(std::fs::File::create(out).expect("out"));
    for s in &order {
        let (id, var) = s.split_once('~').unwrap_or((s.as_str(), ""));
        let toks = by.remove(s).unwrap_or_default();
        writeln!(
            f,
            "{{\"unit\":{},\"id\":{},\"arm\":\"\",\"band\":0,\"f0c\":0,\"variant\":{},\"tokens\":[{}]}}",
            js(s),
            js(id),
            js(var),
            toks.join(",")
        )
        .unwrap();
    }
    eprintln!("{ok} utterances ok, {failed} failed, {} units", order.len());
}

fn js(s: &str) -> String {
    vocalotl_dsp::json::string(s)
}
