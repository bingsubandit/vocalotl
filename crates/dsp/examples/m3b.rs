//! M3b benchmark tool: token extraction from synthetic audio, template fitting with cross-validation by speaker on development data,
//! readings of every candidate method, frozen-model scoring. Output is CSV for `bench/m3b_report.py`.
//!
//!   m3b extract-synth INDEX_DIR... --out tokens.jsonl
//!   m3b eval-syn --tokens a.jsonl,b.jsonl --truth truth.json --out readings.csv [--folds 5] [--boot 30] [--per-vowel]
//!   m3b eval-real --tokens a.jsonl,... --out readings.csv [--folds 5] [--boot 30] [--train-dev-only]
//!   m3b train-final --domain syn|real --tokens ... [--truth truth.json] --out models.json
//!   m3b apply --models models.json --tokens ... --out readings.csv [--domain syn|real]
//! A token file has one JSON object per unit: {"unit","id","arm","band","f0c","variant","tokens":[...]}.

use std::io::Write;
use vocalotl_dsp::hstw::{self, TrainUnit};
use vocalotl_dsp::json::{parse, Value};
use vocalotl_dsp::m3b::{self, fit_norms, m0avg, token_dev, Models, Reading, WeightModel};
use vocalotl_dsp::scale::Rng;
use vocalotl_dsp::tokens::{extract_tokens, Token, TokenIn};

fn arg(a: &[String], k: &str) -> Option<String> {
    a.iter().position(|x| x == k).and_then(|i| a.get(i + 1).cloned())
}
fn has(a: &[String], k: &str) -> bool {
    a.iter().any(|x| x == k)
}
fn fnv(s: &str) -> u64 {
    let mut h = 0xcbf29ce484222325u64;
    for b in s.bytes() {
        h ^= b as u64;
        h = h.wrapping_mul(0x100000001b3);
    }
    h
}

struct Unit {
    name: String,
    id: String,
    arm: String,
    band: i64,
    f0c: f64,
    variant: String,
    tokens: Vec<Token>,
}

fn load_units(files: &str) -> Vec<Unit> {
    let min_dur: f64 = std::env::var("M3B_MIN_DUR")
        .ok()
        .and_then(|v| v.parse().ok())
        .unwrap_or(0.08);
    let mut out = vec![];
    for f in files.split(',') {
        let txt = std::fs::read_to_string(f).unwrap_or_else(|e| panic!("{f}: {e}"));
        for l in txt.lines().filter(|l| !l.trim().is_empty()) {
            let v = parse(l).expect("token line");
            let s = |k: &str| v.get(k).and_then(Value::as_str).unwrap_or("").to_string();
            let n = |k: &str| v.get(k).and_then(Value::as_f64).unwrap_or(f64::NAN);
            let tokens: Vec<Token> = v
                .get("tokens")
                .and_then(Value::as_arr)
                .unwrap_or(&[])
                .iter()
                .filter_map(Token::from_json)
                .filter(|t| t.dur >= min_dur)
                .collect();
            out.push(Unit {
                name: s("unit"),
                id: s("id"),
                arm: s("arm"),
                band: n("band") as i64,
                f0c: n("f0c"),
                variant: s("variant"),
                tokens,
            });
        }
    }
    out
}

fn cmd_extract_synth(a: &[String]) {
    let out = arg(a, "--out").expect("--out");
    let dirs: Vec<&String> = a.iter().skip(1).take_while(|x| !x.starts_with("--")).collect();
    let mut jobs: Vec<(std::path::PathBuf, Value)> = vec![];
    for d in dirs {
        let mut files: Vec<_> = std::fs::read_dir(d)
            .unwrap()
            .filter_map(|e| e.ok())
            .map(|e| e.path())
            .filter(|p| p.file_name().unwrap().to_string_lossy().starts_with("index_"))
            .collect();
        files.sort();
        for f in files {
            for l in std::fs::read_to_string(&f)
                .unwrap()
                .lines()
                .filter(|l| !l.trim().is_empty())
            {
                jobs.push((std::path::PathBuf::from(d), parse(l).unwrap()));
            }
        }
    }
    let next = std::sync::atomic::AtomicUsize::new(0);
    let results = std::sync::Mutex::new(vec![]);
    let nth = std::thread::available_parallelism().map_or(4, |n| n.get());
    std::thread::scope(|sc| {
        for _ in 0..nth {
            sc.spawn(|| loop {
                let i = next.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
                if i >= jobs.len() {
                    break;
                }
                let (dir, v) = &jobs[i];
                let name = v.get("name").and_then(Value::as_str).unwrap();
                let raw = std::fs::read(dir.join(format!("{name}.i16"))).unwrap();
                let pcm: Vec<f32> = raw.chunks_exact(2).map(|b| i16::from_le_bytes([b[0], b[1]]) as f32 / 32768.0).collect();
                let mut seen = std::collections::HashMap::new();
                let ivs: Vec<TokenIn> = v
                    .get("intervals")
                    .and_then(Value::as_arr)
                    .unwrap()
                    .iter()
                    .map(|iv| {
                        let a = iv.as_arr().unwrap();
                        let l = a[0].as_str().unwrap().to_string();
                        let k = seen.entry(l.clone()).or_insert(0usize);
                        let half = if *k < 2 { 0 } else { 1 };
                        *k += 1;
                        TokenIn { label: l, start: a[1].as_f64().unwrap(), end: a[2].as_f64().unwrap(), stress: -1, conf: f64::NAN, prev: 0, next: 0, utt: 0, sess: 0, half }
                    })
                    .collect();
                let toks = extract_tokens(&pcm, 16000, &ivs, 0.04);
                let line = format!(
                    "{{\"unit\":\"{name}\",\"id\":\"{}\",\"arm\":\"{}\",\"band\":{},\"f0c\":{},\"variant\":\"\",\"tokens\":[{}]}}",
                    v.get("id").and_then(Value::as_str).unwrap(),
                    v.get("arm").and_then(Value::as_str).unwrap(),
                    v.get("band").and_then(Value::as_f64).unwrap(),
                    v.get("f0_center").and_then(Value::as_f64).unwrap(),
                    toks.iter().map(|t| t.to_json()).collect::<Vec<_>>().join(",")
                );
                results.lock().unwrap().push((i, line));
            });
        }
    });
    let mut r = results.into_inner().unwrap();
    r.sort();
    let mut f = std::io::BufWriter::new(std::fs::File::create(out).unwrap());
    for (_, l) in r {
        writeln!(f, "{l}").unwrap();
    }
}

// ---- training ----------------------------------------------------------------------------------------------------------------

struct Train<'a> {
    /// one reading (unit) per entry: its tokens, speaker index, known theta (synthetic truth) if any
    readings: Vec<(Vec<&'a Token>, usize, Option<f64>)>,
    names: Vec<String>,
}

fn rmse(v: &[f64]) -> f64 {
    (v.iter().map(|x| x * x).sum::<f64>() / v.len().max(1) as f64).sqrt()
}

/// Train every component on the readings. `theta_known`: the readings' truth (synthetic) else EM from m0avg (real).
fn train_models(tr: &Train, em_rounds: usize, lambda: Option<f64>) -> Models {
    let units: Vec<Vec<&Token>> = tr.readings.iter().map(|r| r.0.clone()).collect();
    let group: Vec<usize> = tr.readings.iter().map(|r| r.1).collect();
    let norms = fit_norms(&units, &group, &tr.names, 4);
    // token weights: squared deviation of each token from its reading
    let (mut tk, mut y): (Vec<&Token>, Vec<f64>) = (vec![], vec![]);
    for r in &tr.readings {
        if let Some(e) = m0avg(&r.0, &norms, None) {
            let d = token_dev(&r.0, &norms, e.best, e.log_s);
            for (t, v) in r.0.iter().zip(d) {
                tk.push(t);
                y.push(v * v);
            }
        }
    }
    let wm = WeightModel::fit(&tk, &y, 1e-3);
    // templates
    let flat: Vec<&Token> = tr.readings.iter().flat_map(|r| r.0.iter().cloned()).collect();
    let mut off = vec![];
    let mut o = 0;
    for r in &tr.readings {
        off.push(o);
        o += r.0.len();
    }
    let mut theta: Vec<f64> = tr
        .readings
        .iter()
        .map(|r| {
            r.2.unwrap_or_else(|| m0avg(&r.0, &norms, None).map_or(0.0, |e| e.log_s))
        })
        .collect();
    let known = tr.readings.iter().all(|r| r.2.is_some());
    let mk_units = |theta: &[f64]| -> Vec<TrainUnit> {
        tr.readings
            .iter()
            .enumerate()
            .map(|(i, r)| TrainUnit {
                theta: theta[i],
                tokens: (off[i]..off[i] + r.0.len()).collect(),
            })
            .collect()
    };
    let lam = lambda.unwrap_or(1e-3);
    let mut tm = hstw::train(&flat, &mk_units(&theta), tr.names.clone(), None, lam, 4);
    if !known {
        for _ in 0..em_rounds {
            // re-estimate every reading with the current templates, keep the training gauge (mean theta of the speakers = 0)
            let new: Vec<f64> = tr
                .readings
                .iter()
                .enumerate()
                .map(|(i, r)| {
                    let rows = hstw::build_rows(&r.0, &tm, None);
                    let sel: Vec<usize> = (0..rows.spans.len()).collect();
                    hstw::fit(&rows, &tm, &sel, None).map_or(theta[i], |f| f.theta)
                })
                .collect();
            let c0 = theta.iter().sum::<f64>() / theta.len() as f64;
            let c1 = new.iter().sum::<f64>() / new.len() as f64;
            theta = new.iter().map(|v| v - c1 + c0).collect();
            tm = hstw::train(&flat, &mk_units(&theta), tr.names.clone(), None, lam, 4);
        }
    }
    // multi-frame DAP norms (own norms: the multi-frame formants have other biases)
    let mut sc = vocalotl_dsp::lpc::DapScratch::default();
    let conv: Vec<Vec<Token>> = tr
        .readings
        .iter()
        .map(|r| r.0.iter().filter_map(|t| m3b::mf_token(t, &mut sc)).collect())
        .collect();
    let cu: Vec<Vec<&Token>> = conv.iter().map(|v| v.iter().collect()).collect();
    let mf_norms = Some(fit_norms(&cu, &group, &tr.names, 4));
    Models {
        norms,
        tmpl: tm,
        wm,
        mf_norms,
    }
}

/// Choose the smoothing by one inner hold-out of 20% of the training speakers (theta known) on the held-out RMSE.
fn choose_lambda(tr: &Train) -> f64 {
    let ns = tr.readings.iter().map(|r| r.1).max().unwrap_or(0) + 1;
    let hold = |s: usize| fnv(&format!("inner{s}")) % 5 == 0;
    let fit_set = Train {
        readings: tr.readings.iter().filter(|r| !hold(r.1)).cloned().collect(),
        names: tr.names.clone(),
    };
    let test: Vec<&(Vec<&Token>, usize, Option<f64>)> =
        tr.readings.iter().filter(|r| hold(r.1) && r.2.is_some()).collect();
    let _ = ns;
    let flat: Vec<&Token> = fit_set.readings.iter().flat_map(|r| r.0.iter().cloned()).collect();
    let mut off = vec![];
    let mut o = 0;
    for r in &fit_set.readings {
        off.push(o);
        o += r.0.len();
    }
    let units: Vec<TrainUnit> = fit_set
        .readings
        .iter()
        .enumerate()
        .map(|(i, r)| TrainUnit {
            theta: r.2.unwrap(),
            tokens: (off[i]..off[i] + r.0.len()).collect(),
        })
        .collect();
    let mut best = (f64::INFINITY, 1e-3);
    for lam in [1e-4, 1e-3, 1e-2, 1e-1] {
        let tm = hstw::train(&flat, &units, fit_set.names.clone(), None, lam, 4);
        let e: Vec<f64> = test
            .iter()
            .filter_map(|r| {
                let rows = hstw::build_rows(&r.0, &tm, None);
                let sel: Vec<usize> = (0..rows.spans.len()).collect();
                hstw::fit(&rows, &tm, &sel, None).map(|f| f.theta - r.2.unwrap())
            })
            .collect();
        let v = rmse(&e);
        eprintln!("  inner lambda {lam}: held-out RMSE {v:.4} ({} readings)", e.len());
        if v < best.0 {
            best = (v, lam);
        }
    }
    best.1
}

// ---- output ----------------------------------------------------------------------------------------------------------------------

const HEADER: &str =
    "kind,fold,unit,id,arm,variant,band,f0c,vowel,n,m0,hs,m0w,hsw,fuse,fusew,mf,lam,lamw,sd_m0,sd_hs,corr,neffc,ceil";

fn row(kind: &str, fold: usize, u: &Unit, vowel: &str, r: &Reading) -> String {
    let f = |v: f64| {
        if v.is_finite() {
            format!("{v:.5}")
        } else {
            String::new()
        }
    };
    format!(
        "{kind},{fold},{},{},{},{},{},{:.2},{vowel},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{}",
        u.name,
        u.id,
        u.arm,
        u.variant,
        u.band,
        u.f0c,
        r.n_tokens,
        f(r.m0),
        f(r.hs),
        f(r.m0w),
        f(r.hsw),
        f(r.fuse),
        f(r.fusew),
        f(r.mf),
        f(r.lam),
        f(r.lamw),
        f(r.sd_m0),
        f(r.sd_hs),
        f(r.corr),
        f(r.neff_ceil),
        f(r.ceil)
    )
}

fn par_map<T: Sync, R: Send>(items: &[T], f: impl Fn(&T) -> R + Sync) -> Vec<R> {
    let next = std::sync::atomic::AtomicUsize::new(0);
    let res = std::sync::Mutex::new(Vec::with_capacity(items.len()));
    let nth = std::thread::available_parallelism().map_or(4, |n| n.get());
    std::thread::scope(|sc| {
        for _ in 0..nth {
            sc.spawn(|| loop {
                let i = next.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
                if i >= items.len() {
                    break;
                }
                let r = f(&items[i]);
                res.lock().unwrap().push((i, r));
            });
        }
    });
    let mut v = res.into_inner().unwrap();
    v.sort_by_key(|x| x.0);
    v.into_iter().map(|x| x.1).collect()
}

fn refs(t: &[Token]) -> Vec<&Token> {
    t.iter().collect()
}

/// Rows of one synthetic unit (full, halves, per vowel).
fn eval_syn_unit(m: &Models, u: &Unit, fold: usize, boot: usize, per_vowel: bool) -> Vec<String> {
    let all = refs(&u.tokens);
    let mut out = vec![];
    if all.len() < 8 {
        return out;
    }
    let mut full = m.full(&all, boot, fnv(&u.name));
    full.mf = m.mf(&all);
    out.push(row("full", fold, u, "", &full));
    for (h, kind) in [(0u8, "A"), (1u8, "B")] {
        let sub: Vec<&Token> = all.iter().cloned().filter(|t| t.half == h).collect();
        let mut r = m.quick(&sub, full.lam, full.lamw);
        r.mf = m.mf(&sub);
        out.push(row(kind, fold, u, "", &r));
    }
    if per_vowel {
        let mut names: Vec<&str> = all.iter().map(|t| t.label.as_str()).collect();
        names.sort();
        names.dedup();
        for v in names {
            let sub: Vec<&Token> = all.iter().cloned().filter(|t| t.label == v).collect();
            if sub.len() >= 3 {
                out.push(row("vowel", fold, u, v, &m.quick(&sub, 0.5, 0.5)));
            }
        }
    }
    out
}

fn syn_names(units: &[Unit]) -> Vec<String> {
    let mut n: Vec<String> = units
        .iter()
        .flat_map(|u| u.tokens.iter().map(|t| t.label.clone()))
        .collect();
    n.sort();
    n.dedup();
    n
}

fn cmd_eval_syn(a: &[String]) {
    let units = load_units(&arg(a, "--tokens").expect("--tokens"));
    let truth: std::collections::HashMap<String, f64> =
        match parse(&std::fs::read_to_string(arg(a, "--truth").expect("--truth")).unwrap()).unwrap() {
            Value::Obj(o) => o.into_iter().filter_map(|(k, v)| v.as_f64().map(|x| (k, x))).collect(),
            _ => panic!("truth"),
        };
    let nf: usize = arg(a, "--folds").map_or(5, |s| s.parse().unwrap());
    let boot: usize = arg(a, "--boot").map_or(30, |s| s.parse().unwrap());
    let per_vowel = has(a, "--per-vowel");
    let names = syn_names(&units);
    let mut spk: Vec<String> = units.iter().map(|u| u.id.clone()).collect();
    spk.sort();
    spk.dedup();
    let fold_of = |id: &str| (fnv(id) % nf as u64) as usize;
    let mut f = std::io::BufWriter::new(std::fs::File::create(arg(a, "--out").expect("--out")).unwrap());
    writeln!(f, "{HEADER}").unwrap();
    for fold in 0..nf {
        let tr = Train {
            readings: units
                .iter()
                .filter(|u| u.arm == "clean" && fold_of(&u.id) != fold && truth.contains_key(&u.id))
                .map(|u| {
                    (
                        refs(&u.tokens),
                        spk.iter().position(|s| *s == u.id).unwrap(),
                        Some(truth[&u.id]),
                    )
                })
                .collect(),
            names: names.clone(),
        };
        eprintln!("fold {fold}: {} training readings", tr.readings.len());
        let lam = choose_lambda(&tr);
        let m = train_models(&tr, 0, Some(lam));
        eprintln!("fold {fold}: lambda {lam}, sigma_t {:.2}", m.tmpl.sigma_t);
        let test: Vec<&Unit> = units.iter().filter(|u| fold_of(&u.id) == fold).collect();
        let rows = par_map(&test, |u| eval_syn_unit(&m, u, fold, boot, per_vowel));
        for r in rows.into_iter().flatten() {
            writeln!(f, "{r}").unwrap();
        }
    }
}

// ---- real ---------------------------------------------------------------------------------------------------------------------------

fn real_halves(u: &Unit) -> (Vec<&Token>, Vec<&Token>) {
    let mut utts: Vec<u32> = u.tokens.iter().map(|t| t.utt).collect();
    utts.sort();
    utts.dedup();
    let mut rng = Rng(fnv(&u.id));
    let mut perm: Vec<usize> = (0..utts.len()).collect();
    for i in (1..perm.len()).rev() {
        perm.swap(i, rng.below(i + 1));
    }
    let a: std::collections::HashSet<u32> = perm[..utts.len() / 2].iter().map(|&i| utts[i]).collect();
    (
        u.tokens.iter().filter(|t| a.contains(&t.utt)).collect(),
        u.tokens.iter().filter(|t| !a.contains(&t.utt)).collect(),
    )
}

fn sessions(u: &Unit) -> Option<(Vec<&Token>, Vec<&Token>)> {
    let mut c: std::collections::BTreeMap<u32, usize> = Default::default();
    for t in &u.tokens {
        *c.entry(t.sess).or_default() += 1;
    }
    let mut v: Vec<(u32, usize)> = c.into_iter().collect();
    v.sort_by_key(|x| std::cmp::Reverse(x.1));
    if v.len() < 2 || v[1].1 < 60 {
        return None;
    }
    let (s1, s2) = (v[0].0, v[1].0);
    Some((
        u.tokens.iter().filter(|t| t.sess == s1).collect(),
        u.tokens.iter().filter(|t| t.sess == s2).collect(),
    ))
}

fn eval_real_speaker(m: &Models, orig: &Unit, variants: &[&Unit], fold: usize, boot: usize) -> Vec<String> {
    let mut out = vec![];
    let all = refs(&orig.tokens);
    if all.len() < 20 {
        return out;
    }
    let mut full = m.full(&all, boot, fnv(&orig.name));
    full.mf = m.mf(&all);
    out.push(row("full", fold, orig, "", &full));
    let (a, b) = real_halves(orig);
    for (kind, s) in [("A", a), ("B", b)] {
        if s.len() >= 8 {
            let mut r = m.quick(&s, full.lam, full.lamw);
            r.mf = m.mf(&s);
            out.push(row(kind, fold, orig, "", &r));
        }
    }
    if let Some((s1, s2)) = sessions(orig) {
        for (kind, s) in [("S1", s1), ("S2", s2)] {
            let mut r = m.quick(&s, full.lam, full.lamw);
            r.mf = m.mf(&s);
            out.push(row(kind, fold, orig, "", &r));
        }
    }
    for v in variants {
        let vt = refs(&v.tokens);
        if vt.len() >= 8 {
            let mut r = m.quick(&vt, full.lam, full.lamw);
            r.mf = m.mf(&vt);
            out.push(row("var", fold, v, "", &r));
        }
    }
    out
}

fn real_train(units: &[&Unit], names: &[String], spk_idx: &dyn Fn(&str) -> usize) -> Models {
    let tr = Train {
        readings: units.iter().map(|u| (refs(&u.tokens), spk_idx(&u.id), None)).collect(),
        names: names.to_vec(),
    };
    train_models(&tr, 3, None)
}

fn cmd_eval_real(a: &[String]) {
    let units = load_units(&arg(a, "--tokens").expect("--tokens"));
    let nf: usize = arg(a, "--folds").map_or(5, |s| s.parse().unwrap());
    let boot: usize = arg(a, "--boot").map_or(30, |s| s.parse().unwrap());
    let origs: Vec<&Unit> = units.iter().filter(|u| u.variant.is_empty()).collect();
    let names = {
        let mut n: Vec<String> = origs
            .iter()
            .flat_map(|u| u.tokens.iter().map(|t| t.label.clone()))
            .collect();
        n.sort();
        n.dedup();
        n
    };
    let mut spk: Vec<&str> = origs.iter().map(|u| u.id.as_str()).collect();
    spk.sort();
    spk.dedup();
    let spk_idx = |id: &str| spk.iter().position(|s| *s == id).unwrap();
    let fold_of = |id: &str| (fnv(id) % nf as u64) as usize;
    let mut f = std::io::BufWriter::new(std::fs::File::create(arg(a, "--out").expect("--out")).unwrap());
    writeln!(f, "{HEADER}").unwrap();
    for fold in 0..nf {
        let train: Vec<&Unit> = origs.iter().cloned().filter(|u| fold_of(&u.id) != fold).collect();
        eprintln!("fold {fold}: {} training speakers", train.len());
        let m = real_train(&train, &names, &spk_idx);
        eprintln!("fold {fold}: sigma_t {:.2}", m.tmpl.sigma_t);
        let test: Vec<&Unit> = origs.iter().cloned().filter(|u| fold_of(&u.id) == fold).collect();
        let rows = par_map(&test, |o| {
            let vars: Vec<&Unit> = units.iter().filter(|u| u.id == o.id && !u.variant.is_empty()).collect();
            eval_real_speaker(&m, o, &vars, fold, boot)
        });
        for r in rows.into_iter().flatten() {
            writeln!(f, "{r}").unwrap();
        }
    }
}

fn cmd_train_final(a: &[String]) {
    let units = load_units(&arg(a, "--tokens").expect("--tokens"));
    let domain = arg(a, "--domain").expect("--domain");
    let out = arg(a, "--out").expect("--out");
    let m = if domain == "syn" {
        let truth: std::collections::HashMap<String, f64> =
            match parse(&std::fs::read_to_string(arg(a, "--truth").expect("--truth")).unwrap()).unwrap() {
                Value::Obj(o) => o.into_iter().filter_map(|(k, v)| v.as_f64().map(|x| (k, x))).collect(),
                _ => panic!(),
            };
        let names = syn_names(&units);
        let mut spk: Vec<String> = units.iter().map(|u| u.id.clone()).collect();
        spk.sort();
        spk.dedup();
        let tr = Train {
            readings: units
                .iter()
                .filter(|u| u.arm == "clean" && truth.contains_key(&u.id))
                .map(|u| {
                    (
                        refs(&u.tokens),
                        spk.iter().position(|s| *s == u.id).unwrap(),
                        Some(truth[&u.id]),
                    )
                })
                .collect(),
            names,
        };
        let lam = choose_lambda(&tr);
        eprintln!("lambda {lam}");
        train_models(&tr, 0, Some(lam))
    } else {
        let origs: Vec<&Unit> = units.iter().filter(|u| u.variant.is_empty()).collect();
        let mut names: Vec<String> = origs
            .iter()
            .flat_map(|u| u.tokens.iter().map(|t| t.label.clone()))
            .collect();
        names.sort();
        names.dedup();
        let mut spk: Vec<&str> = origs.iter().map(|u| u.id.as_str()).collect();
        spk.sort();
        spk.dedup();
        real_train(&origs, &names, &|id| spk.iter().position(|s| *s == id).unwrap())
    };
    std::fs::write(&out, m.to_json()).unwrap();
    eprintln!("wrote {out}, sigma_t {:.2}", m.tmpl.sigma_t);
}

fn cmd_apply(a: &[String]) {
    let m =
        Models::from_json(&std::fs::read_to_string(arg(a, "--models").expect("--models")).unwrap()).expect("models");
    let units = load_units(&arg(a, "--tokens").expect("--tokens"));
    let boot: usize = arg(a, "--boot").map_or(30, |s| s.parse().unwrap());
    let domain = arg(a, "--domain").unwrap_or("syn".into());
    let mut f = std::io::BufWriter::new(std::fs::File::create(arg(a, "--out").expect("--out")).unwrap());
    writeln!(f, "{HEADER}").unwrap();
    if domain == "syn" {
        let rows = par_map(&units.iter().collect::<Vec<_>>(), |u| {
            eval_syn_unit(&m, u, 0, boot, has(a, "--per-vowel"))
        });
        for r in rows.into_iter().flatten() {
            writeln!(f, "{r}").unwrap();
        }
    } else {
        let origs: Vec<&Unit> = units.iter().filter(|u| u.variant.is_empty()).collect();
        let rows = par_map(&origs, |o| {
            let vars: Vec<&Unit> = units.iter().filter(|u| u.id == o.id && !u.variant.is_empty()).collect();
            eval_real_speaker(&m, o, &vars, 0, boot)
        });
        for r in rows.into_iter().flatten() {
            writeln!(f, "{r}").unwrap();
        }
    }
}

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    match a.first().map(String::as_str) {
        Some("extract-synth") => cmd_extract_synth(&a),
        Some("eval-syn") => cmd_eval_syn(&a),
        Some("eval-real") => cmd_eval_real(&a),
        Some("train-final") => cmd_train_final(&a),
        Some("apply") => cmd_apply(&a),
        _ => {
            eprintln!("usage: m3b extract-synth|eval-syn|eval-real|train-final|apply ... (see the file header)");
            std::process::exit(2)
        }
    }
}
