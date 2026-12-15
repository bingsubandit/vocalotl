//! vocalotl-cues: recording + transcript -> cue vector, one JSON line per utterance and per speaker.
//!
//! usage:
//!   vocalotl-cues --manifest M.tsv --cmudict cmudict.dict --out OUT.jsonl [--threads N] [--boot N] [--seed N] [--scale-method 1|2]
//!   vocalotl-cues --audio A.wav --text "words spoken" --cmudict cmudict.dict [--speaker ID] [--out OUT.jsonl]
//! Manifest: UTF-8 TSV, one utterance per line: corpus, speaker, utt, wav (relative to the manifest), transcript,
//! optional meta ("key=value;key=value", passed through). Lines starting with # are skipped. Utterances of one speaker
//! need not be adjacent. Output order: speakers in order of first appearance, their utterances, then the speaker line.
use std::collections::BTreeMap;
use std::io::Write;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{mpsc, Arc};
use std::time::Instant;
use vocalotl_align::cnn::Model;
use vocalotl_pipeline::process::{process_speaker, process_utt, Config, Synth, UttIn, UttOut};
use vocalotl_pipeline::text;

static MODEL: &[u8] = include_bytes!("../../align/models/align.bin");

fn usage() -> ! {
    eprintln!("usage: vocalotl-cues --manifest M.tsv --cmudict D --out OUT.jsonl [--threads N] [--boot N] [--seed N] [--scale-method 1|2]\n       vocalotl-cues --audio A.wav --text TEXT --cmudict D [--speaker ID] [--out OUT.jsonl]");
    std::process::exit(2)
}

fn arg(a: &[String], k: &str) -> Option<String> {
    a.iter().position(|x| x == k).and_then(|i| a.get(i + 1).cloned())
}

/// `--synth-pad S` switches the F0-gating experiment conditions on: room tone padding of S seconds at `--synth-noise-db` (default -65) and,
/// with `--synth-mains 50|60`, a hum of `--synth-level-db` dBFS with the relative harmonic amplitudes `--synth-shape a1,a2,a3,a4`.
fn synth_args(a: &[String]) -> Option<Synth> {
    let pad: f64 = arg(a, "--synth-pad")?.parse().ok()?;
    let shape: Vec<f64> = arg(a, "--synth-shape")
        .map(|s| s.split(',').filter_map(|v| v.parse().ok()).collect())
        .unwrap_or_else(|| vec![1.0, 1.0, 1.0, 1.0]);
    Some(Synth {
        pad_s: pad,
        noise_db: arg(a, "--synth-noise-db").and_then(|v| v.parse().ok()).unwrap_or(-65.0),
        mains: arg(a, "--synth-mains").and_then(|v| v.parse().ok()),
        level_db: arg(a, "--synth-level-db").and_then(|v| v.parse().ok()).unwrap_or(-60.0),
        shape: [shape[0], shape[1], shape[2], shape[3]],
    })
}

fn read_manifest(path: &str) -> Vec<UttIn> {
    let dir = std::path::Path::new(path)
        .parent()
        .unwrap_or(std::path::Path::new("."))
        .to_path_buf();
    let txt = std::fs::read_to_string(path).unwrap_or_else(|e| {
        eprintln!("cannot read manifest: {e}");
        std::process::exit(2)
    });
    txt.lines()
        .filter(|l| !l.trim().is_empty() && !l.starts_with('#'))
        .filter_map(|l| {
            let f: Vec<&str> = l.split('\t').collect();
            if f.len() < 5 {
                eprintln!(
                    "skipping manifest line with {} fields: {}",
                    f.len(),
                    l.chars().take(60).collect::<String>()
                );
                return None;
            }
            let meta = f
                .get(5)
                .map(|m| {
                    m.split(';')
                        .filter_map(|kv| kv.split_once('='))
                        .map(|(k, v)| (k.to_string(), v.to_string()))
                        .collect()
                })
                .unwrap_or_default();
            Some(UttIn {
                corpus: f[0].into(),
                speaker: f[1].into(),
                utt: f[2].into(),
                wav: dir.join(f[3]),
                text: f[4].into(),
                meta,
            })
        })
        .collect()
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    if a.len() < 2 || arg(&a, "--cmudict").is_none() {
        usage();
    }
    let dict = Arc::new(text::load_cmudict(
        &std::fs::read(arg(&a, "--cmudict").unwrap()).unwrap_or_else(|e| {
            eprintln!("cannot read cmudict: {e}");
            std::process::exit(2)
        }),
    ));
    let uts: Vec<UttIn> = if let Some(m) = arg(&a, "--manifest") {
        read_manifest(&m)
    } else if let (Some(w), Some(t)) = (arg(&a, "--audio"), arg(&a, "--text")) {
        vec![UttIn {
            corpus: "adhoc".into(),
            speaker: arg(&a, "--speaker").unwrap_or("spk".into()),
            utt: "utt".into(),
            wav: w.into(),
            text: t,
            meta: vec![],
        }]
    } else {
        usage()
    };
    let cfg = Arc::new(Config {
        n_boot: arg(&a, "--boot").and_then(|v| v.parse().ok()).unwrap_or(100),
        seed: arg(&a, "--seed").and_then(|v| v.parse().ok()).unwrap_or(1),
        synth: synth_args(&a),
        scale_method: match arg(&a, "--scale-method").as_deref() {
            None | Some("1") => 1,
            Some("2") => 2,
            Some(v) => {
                eprintln!("--scale-method must be 1 (m0avg) or 2 (fuse), got {v}");
                std::process::exit(2)
            }
        },
    });
    let threads = arg(&a, "--threads")
        .and_then(|v| v.parse().ok())
        .unwrap_or_else(|| std::thread::available_parallelism().map_or(1, |n| n.get()));
    let model = Arc::new(Model::load(MODEL).expect("embedded aligner model"));

    // group by speaker, first-appearance order
    let mut order: Vec<String> = vec![];
    let mut groups: BTreeMap<String, Vec<UttIn>> = BTreeMap::new();
    for u in uts {
        let key = format!("{}\t{}", u.corpus, u.speaker);
        if !groups.contains_key(&key) {
            order.push(key.clone());
        }
        groups.entry(key).or_default().push(u);
    }
    let jobs: Arc<Vec<Vec<UttIn>>> = Arc::new(order.iter().map(|k| groups.remove(k).unwrap()).collect());
    let next = Arc::new(AtomicUsize::new(0));
    let (tx, rx) = mpsc::channel::<(usize, Vec<String>, f64, usize)>();
    let t_start = Instant::now();
    let mut hs = vec![];
    for _ in 0..threads.max(1) {
        let (jobs, next, tx, model, dict, cfg) = (
            jobs.clone(),
            next.clone(),
            tx.clone(),
            model.clone(),
            dict.clone(),
            cfg.clone(),
        );
        hs.push(std::thread::spawn(move || loop {
            let i = next.fetch_add(1, Ordering::SeqCst);
            if i >= jobs.len() {
                break;
            }
            let outs: Vec<UttOut> = jobs[i].iter().map(|u| process_utt(&model, &dict, u, &cfg)).collect();
            let spk = process_speaker(&jobs[i][0], &outs, &cfg);
            let mut lines: Vec<String> = outs.into_iter().map(|o| o.line).collect();
            lines.push(spk);
            let (audio_s, n_ok) = lines.iter().fold((0.0, 0), |(d, n), l| {
                match l.contains("\"kind\":\"utterance\"") && l.contains("\"status\":\"ok\"") {
                    true => (d + dur_of(l), n + 1),
                    false => (d, n),
                }
            });
            let _ = tx.send((i, lines, audio_s, n_ok));
        }));
    }
    drop(tx);
    let mut out: Box<dyn Write> = match arg(&a, "--out") {
        Some(p) => Box::new(std::io::BufWriter::new(std::fs::File::create(p).expect("output file"))),
        None => Box::new(std::io::stdout()),
    };
    let mut pending: BTreeMap<usize, Vec<String>> = BTreeMap::new();
    let (mut want, mut audio_total, mut ok_total, mut n_utt, mut n_fail) = (0usize, 0.0, 0usize, 0usize, 0usize);
    for (i, lines, audio_s, n_ok) in rx {
        audio_total += audio_s;
        ok_total += n_ok;
        n_utt += lines.len() - 1;
        n_fail += lines.iter().filter(|l| l.contains("\"status\":\"failed\"")).count();
        pending.insert(i, lines);
        while let Some(l) = pending.remove(&want) {
            for x in l {
                writeln!(out, "{x}").unwrap();
            }
            out.flush().unwrap();
            want += 1;
        }
    }
    for h in hs {
        let _ = h.join();
    }
    let el = t_start.elapsed().as_secs_f64();
    eprintln!(
        "{} speakers, {} utterances ({} ok, {} failed lines incl. speakers), {:.1} min audio in {:.1} s wall with {} threads = {:.2} s wall per min of audio",
        jobs.len(), n_utt, ok_total, n_fail, audio_total / 60.0, el, threads, el / (audio_total / 60.0).max(1e-9)
    );
}

/// duration_s of an utterance line (first occurrence, in `quality`).
fn dur_of(l: &str) -> f64 {
    l.split("\"duration_s\":")
        .nth(1)
        .and_then(|s| s.split(|c| c == ',' || c == '}').next())
        .and_then(|s| s.parse().ok())
        .unwrap_or(0.0)
}
