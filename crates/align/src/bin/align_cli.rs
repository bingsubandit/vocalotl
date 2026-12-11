//! Native batch aligner used by the evaluation scripts and tests.
//! usage: align_cli MODEL.bin BATCH.tsv OUT.tsv
//! BATCH.tsv lines (tab separated): id, audio.f32 (raw little-endian f32, 16 kHz), graph (see lib.rs parse_graph), mode, [params]
//!   mode: "strict" or "robust"; params (optional, space separated key=value): alpha d skip rep back garb enter
//!   (a line "post" in place of audio is not supported; audio only).
//! OUT.tsv rows: id S kind word var phone start end conf_post conf_gop   (segments, frames)
//!               id V word var n_phones start end conf_mean conf_min      (word visits)
//!               id T n_frames decode_ms posteriors_ms work_bytes
use vocalotl_align::{cnn::Model, decode, parse_graph};
use std::io::Write;
use std::time::Instant;

fn main() {
    let a: Vec<String> = std::env::args().collect();
    if a.len() < 4 {
        eprintln!("usage: align_cli MODEL.bin BATCH.tsv OUT.tsv");
        std::process::exit(2);
    }
    let m = Model::load(&std::fs::read(&a[1]).expect("model")).expect("model format");
    let batch = std::fs::read_to_string(&a[2]).expect("batch");
    let mut out = std::io::BufWriter::new(std::fs::File::create(&a[3]).expect("out"));
    for line in batch.lines() {
        let f: Vec<&str> = line.split('\t').collect();
        if f.len() < 4 {
            continue;
        }
        let bytes = std::fs::read(f[1]).expect("audio");
        let audio: Vec<f32> = bytes.chunks_exact(4).map(|b| f32::from_le_bytes([b[0], b[1], b[2], b[3]])).collect();
        let words = parse_graph(f[2]).expect("graph");
        let mut p = if f[3] == "strict" { decode::Params::strict(0.5, 4) } else { decode::Params::robust(0.5, 4) };
        if let Some(kv) = f.get(4) {
            for x in kv.split_whitespace() {
                let (k, v) = x.split_once('=').expect("key=value");
                let v: f32 = v.parse().expect("number");
                match k {
                    "alpha" => p.alpha = v,
                    "d" => p.d = v as usize,
                    "skip" => p.skip_pen = v,
                    "rep" => p.rep_pen = v,
                    "back" => p.rep_back = v as usize,
                    "garb" => p.garb_pen = v,
                    "enter" => p.garb_enter = v,
                    _ => panic!("unknown param {}", k),
                }
            }
        }
        let t0 = Instant::now();
        let (t, lp) = m.posteriors(&audio);
        let t1 = Instant::now();
        let g = decode::compile(&words, p.d);
        let r = decode::align(&g, &p, &lp, t, m.ncls, &m.log_prior);
        let t2 = Instant::now();
        for s in &r.segs {
            writeln!(out, "{}\tS\t{}\t{}\t{}\t{}\t{}\t{}\t{:.4}\t{:.4}", f[0], s.kind, s.word, s.var, s.phone, s.start, s.end, s.conf_post, s.conf_gop).unwrap();
        }
        for v in &r.visits {
            writeln!(out, "{}\tV\t{}\t{}\t{}\t{}\t{}\t{:.4}\t{:.4}", f[0], v.word, v.var, v.n_phones, v.start, v.end, v.conf_mean, v.conf_min).unwrap();
        }
        writeln!(out, "{}\tT\t{}\t{:.1}\t{:.1}\t{}", f[0], t, (t2 - t1).as_secs_f64() * 1e3, (t1 - t0).as_secs_f64() * 1e3, g.working_bytes(t, decode::default_block(t))).unwrap();
    }
}
