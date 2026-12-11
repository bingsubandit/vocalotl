//! Parity of the Rust crate with the Python spikes (fixtures from `tools/gen_fixtures.py`).
//! Run `cargo test --release -- --nocapture` to see the numbers.

use vocalotl_dsp::ceiling::{select_ceiling, CeilingCandidate, FitCriterion, TokenFit};
use vocalotl_dsp::formants::{Method, Tracker, CEILINGS};
use vocalotl_dsp::json::{parse, Value};
use vocalotl_dsp::scale::{fit_scale, median, percentile};

struct Tok {
    group: i64,
    vowel: String,
    x: Vec<f64>,
    f0: Vec<f64>,
    res: Value,
}

struct Set {
    fs: u32,
    norms: Vec<(String, [f64; 3])>,
    toks: Vec<Tok>,
    meta: Value,
}

fn f32s(path: &str) -> Vec<f64> {
    let b = std::fs::read(path).unwrap();
    b.chunks_exact(4)
        .map(|c| f32::from_le_bytes([c[0], c[1], c[2], c[3]]) as f64)
        .collect()
}

fn load(name: &str) -> Set {
    let dir = concat!(env!("CARGO_MANIFEST_DIR"), "/tests/fixtures");
    let meta = parse(&std::fs::read_to_string(format!("{dir}/{name}.json")).unwrap()).unwrap();
    let audio = if name == "real" {
        f32s(&format!("{dir}/real_clip.f32"))
    } else {
        f32s(&format!("{dir}/synth.f32"))
    };
    let fs = meta.get("fs").unwrap().as_f64().unwrap() as u32;
    let mut norms = Vec::new();
    if let Some(Value::Obj(o)) = meta.get("norms") {
        for (k, v) in o {
            let a = v.as_arr().unwrap();
            norms.push((
                k.clone(),
                [a[0].as_f64().unwrap(), a[1].as_f64().unwrap(), a[2].as_f64().unwrap()],
            ));
        }
    }
    let mut toks = Vec::new();
    for t in meta.get("tokens").unwrap().as_arr().unwrap() {
        let x = if name == "real" {
            let (s, e) = (
                t.get("start").unwrap().as_f64().unwrap(),
                t.get("end").unwrap().as_f64().unwrap(),
            );
            audio[(s * fs as f64) as usize..(e * fs as f64) as usize].to_vec()
        } else {
            let o = t.get("offset").unwrap().as_f64().unwrap() as usize;
            let n = t.get("n").unwrap().as_f64().unwrap() as usize;
            audio[o..o + n].to_vec()
        };
        let r = t.get("ref").unwrap().clone();
        let f0 = r
            .get("f0_frames")
            .unwrap()
            .as_arr()
            .unwrap()
            .iter()
            .map(|v| v.as_f64().unwrap())
            .collect();
        toks.push(Tok {
            group: t.get("group").unwrap().as_f64().unwrap() as i64,
            vowel: t.get("vowel").unwrap().as_str().unwrap().to_string(),
            x,
            f0,
            res: r.get("res").unwrap().clone(),
        });
    }
    Set { fs, norms, toks, meta }
}

fn opt(v: &Value) -> f64 {
    v.as_f64().unwrap_or(f64::NAN)
}

struct FrameStats {
    med_rel: f64,
    p99_rel: f64,
    nan_mismatch: usize,
    frames: usize,
}

/// Compare every frame of every token at every ceiling for one method.
fn frame_parity(set: &Set, m: Method) -> (FrameStats, Vec<CeilingCandidate>) {
    let mut tr = Tracker::default();
    let mut rel = Vec::new();
    let (mut mism, mut frames) = (0, 0);
    let mut cands = Vec::new();
    for &c in CEILINGS.iter() {
        let mut tokens = Vec::new();
        for t in &set.toks {
            let r = tr.track(&t.x, set.fs, c, m, 10, &t.f0);
            let refd = t.res.get(&format!("{}:{}", m.name(), c)).unwrap();
            let rf = refd.get("F").unwrap().as_arr().unwrap();
            assert_eq!(rf.len(), r.f.len(), "frame count differs");
            for (i, fr) in r.f.iter().enumerate() {
                frames += 1;
                let row = rf[i].as_arr().unwrap();
                for k in 0..3 {
                    let a = opt(&row[k]);
                    let b = fr[k];
                    if a.is_nan() != b.is_nan() {
                        mism += 1;
                    } else if a.is_finite() {
                        rel.push((b - a).abs() / a);
                    }
                }
            }
            let ni = set.norms.iter().position(|(l, _)| *l == t.vowel).unwrap();
            let mu = set.norms[ni].1;
            let d =
                r.f.iter()
                    .flat_map(|f| (0..3).map(move |k| f[k].ln() - mu[k].ln()))
                    .collect();
            tokens.push(TokenFit { vowel: ni, track: r, d });
        }
        cands.push(CeilingCandidate { ceiling: c, tokens });
    }
    let med = median(&mut rel.clone());
    let p99 = percentile(&mut rel, 99.0);
    (
        FrameStats {
            med_rel: med,
            p99_rel: p99,
            nan_mismatch: mism,
            frames,
        },
        cands,
    )
}

/// Selected ceiling and s per group against the Python selection. Returns max |s ratio - 1|.
fn speaker_parity(set: &Set, m: Method, cands: &[CeilingCandidate]) -> (f64, usize, usize) {
    let sel = set.meta.get("selected").unwrap().get(m.name()).unwrap();
    let mut max_ds = 0.0f64;
    let (mut ceil_ok, mut groups) = (0, 0);
    let mut gs: Vec<i64> = set.toks.iter().map(|t| t.group).collect();
    gs.sort();
    gs.dedup();
    for g in gs {
        let idx: Vec<usize> = (0..set.toks.len()).filter(|&i| set.toks[i].group == g).collect();
        let sub: Vec<CeilingCandidate> = cands
            .iter()
            .map(|c| CeilingCandidate {
                ceiling: c.ceiling,
                tokens: idx.iter().map(|&i| c.tokens[i].clone()).collect(),
            })
            .collect();
        let (best, _) = select_ceiling(&FitCriterion, &sub);
        let r = sel.get(&g.to_string()).unwrap();
        let rc = r.get("ceiling").unwrap().as_f64().unwrap();
        let rs = r.get("s").unwrap().as_f64().unwrap();
        groups += 1;
        if sub[best].ceiling == rc {
            ceil_ok += 1;
        }
        // s at the Python-selected ceiling (isolates the scale model from the ceiling choice)
        let ci = sub.iter().position(|c| c.ceiling == rc).unwrap();
        let d: Vec<Vec<f64>> = sub[ci].tokens.iter().map(|t| t.d.clone()).collect();
        let s = fit_scale(&d, 0, 1).s;
        max_ds = max_ds.max((s / rs - 1.0).abs());
    }
    (max_ds, ceil_ok, groups)
}

fn run(name: &str, m: Method, med_tol: f64, s_tol: f64) {
    let set = load(name);
    let (st, cands) = frame_parity(&set, m);
    let (ds, ok, g) = speaker_parity(&set, m, &cands);
    println!(
        "PARITY {name:5} {:5}: frames {:5} median |dF|/F {:.4}%  p99 {:.3}%  NaN mismatches {}  | s max rel diff {:.4}%  ceiling agrees {ok}/{g}",
        m.name(),
        st.frames,
        st.med_rel * 100.0,
        st.p99_rel * 100.0,
        st.nan_mismatch,
        ds * 100.0
    );
    assert!(st.med_rel * 100.0 < med_tol, "median formant difference too large");
    assert!(ds * 100.0 < s_tol, "scale difference too large");
}

#[test]
fn synth_lp() {
    run("synth", Method::Autocorr, 0.01, 0.01);
}
#[test]
fn synth_dap() {
    run("synth", Method::Dap, 0.01, 0.01);
}
#[test]
fn synth_burg() {
    run("synth", Method::Burg, 1.0, 0.5);
}
#[test]
fn real_lp() {
    run("real", Method::Autocorr, 0.01, 0.01);
}
#[test]
fn real_dap() {
    run("real", Method::Dap, 0.01, 0.01);
}
#[test]
fn real_burg() {
    run("real", Method::Burg, 1.0, 0.5);
}
