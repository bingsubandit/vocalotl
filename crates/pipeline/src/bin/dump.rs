//! vocalotl-dump: per-token validation dump (see `process::dump_utt`).
//! usage: vocalotl-dump --manifest M.tsv --cmudict D --out OUT.jsonl [--threads N]
//! Manifest as for vocalotl-cues. One JSON line per utterance, in manifest order.
use std::io::Write;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{mpsc, Arc};
use vocalotl_align::cnn::Model;
use vocalotl_pipeline::process::{dump_utt, Config, UttIn};
use vocalotl_pipeline::text;

static MODEL: &[u8] = include_bytes!("../../../align/models/align.bin");

fn arg(a: &[String], k: &str) -> Option<String> {
    a.iter().position(|x| x == k).and_then(|i| a.get(i + 1).cloned())
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let (Some(man), Some(cm), Some(out)) = (arg(&a, "--manifest"), arg(&a, "--cmudict"), arg(&a, "--out")) else {
        eprintln!("usage: vocalotl-dump --manifest M.tsv --cmudict D --out OUT.jsonl [--threads N]");
        std::process::exit(2)
    };
    let dict = Arc::new(text::load_cmudict(&std::fs::read(cm).expect("cmudict")));
    let dir = std::path::Path::new(&man).parent().unwrap_or(std::path::Path::new(".")).to_path_buf();
    let uts: Vec<UttIn> = std::fs::read_to_string(&man)
        .expect("manifest")
        .lines()
        .filter(|l| !l.trim().is_empty() && !l.starts_with('#'))
        .filter_map(|l| {
            let f: Vec<&str> = l.split('\t').collect();
            (f.len() >= 5).then(|| UttIn {
                corpus: f[0].into(),
                speaker: f[1].into(),
                utt: f[2].into(),
                wav: dir.join(f[3]),
                text: f[4].into(),
                meta: vec![],
            })
        })
        .collect();
    let threads = arg(&a, "--threads")
        .and_then(|v| v.parse().ok())
        .unwrap_or_else(|| std::thread::available_parallelism().map_or(1, |n| n.get()));
    let model = Arc::new(Model::load(MODEL).expect("embedded aligner model"));
    let cfg = Arc::new(Config { n_boot: 100, seed: 1, synth: None, scale_method: 1 });
    let uts = Arc::new(uts);
    let next = Arc::new(AtomicUsize::new(0));
    let (tx, rx) = mpsc::channel::<(usize, String)>();
    let mut hs = vec![];
    for _ in 0..threads.max(1) {
        let (uts, next, tx, model, dict, cfg) = (uts.clone(), next.clone(), tx.clone(), model.clone(), dict.clone(), cfg.clone());
        hs.push(std::thread::spawn(move || loop {
            let i = next.fetch_add(1, Ordering::SeqCst);
            if i >= uts.len() {
                break;
            }
            let _ = tx.send((i, dump_utt(&model, &dict, &uts[i], &cfg)));
        }));
    }
    drop(tx);
    let mut f = std::io::BufWriter::new(std::fs::File::create(out).expect("out"));
    let mut pending = std::collections::BTreeMap::new();
    let mut want = 0;
    for (i, l) in rx {
        pending.insert(i, l);
        while let Some(l) = pending.remove(&want) {
            writeln!(f, "{l}").unwrap();
            want += 1;
        }
    }
    for h in hs {
        let _ = h.join();
    }
    eprintln!("{} utterances", uts.len());
}
