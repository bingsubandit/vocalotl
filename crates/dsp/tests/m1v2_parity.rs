//! Parity of the `m0avg` estimator (AveragedFitCriterion + frozen interval inflation) with `bench/m1v2.py`.
//! Fixtures: `tools/gen_m1v2_fixtures.py` (dev units only). Run `cargo test --release -- --nocapture` for the numbers.
//! Required: s_hat within 0.2%, inflated CI bounds within 0.5%, weights within 1e-3.

use vocalotl_dsp::ceiling::{AveragedFitCriterion, CeilingCriterion, FitCriterion};
use vocalotl_dsp::estimate::{estimate, scale_with_ci, Residuals};
use vocalotl_dsp::json::{parse, Value};

fn fixtures() -> Value {
    let p = concat!(env!("CARGO_MANIFEST_DIR"), "/tests/fixtures/m1v2.json");
    parse(&std::fs::read_to_string(p).unwrap()).unwrap()
}

fn f(v: &Value) -> f64 {
    v.as_f64().unwrap_or(f64::NAN)
}

/// Residual storage of a case: `store[c][t]` is the flat frame-major (frames x 3) log F - mu of token t at ceiling c.
fn residuals(fx: &Value, case: &Value) -> Vec<Vec<Vec<f64>>> {
    let ceilings: Vec<String> = fx
        .get("ceilings")
        .unwrap()
        .as_arr()
        .unwrap()
        .iter()
        .map(|v| format!("{}", f(v) as i64))
        .collect();
    let kind = if case.get("name").unwrap().as_str().unwrap().starts_with("real") {
        "real"
    } else {
        "syn"
    };
    let norms = fx.get("norms_log_hz").unwrap().get(kind).unwrap();
    ceilings
        .iter()
        .map(|c| {
            case.get("tokens")
                .unwrap()
                .as_arr()
                .unwrap()
                .iter()
                .map(|t| {
                    let mu: Vec<f64> = norms
                        .get(t.get("vowel").unwrap().as_str().unwrap())
                        .unwrap()
                        .as_arr()
                        .unwrap()
                        .iter()
                        .map(f)
                        .collect();
                    t.get("logF")
                        .unwrap()
                        .get(c)
                        .unwrap()
                        .as_arr()
                        .unwrap()
                        .iter()
                        .flat_map(|row| {
                            let r = row.as_arr().unwrap();
                            (0..3).map(|k| f(&r[k]) - mu[k]).collect::<Vec<_>>()
                        })
                        .collect()
                })
                .collect()
        })
        .collect()
}

fn view(store: &[Vec<Vec<f64>>]) -> Residuals<'_> {
    store.iter().map(|c| c.iter().map(|t| t.as_slice()).collect()).collect()
}

#[test]
fn m0avg_matches_reference() {
    let fx = fixtures();
    let (mut worst_s, mut worst_ci, mut worst_w, mut worst_ne) = (0.0f64, 0.0f64, 0.0f64, 0.0f64);
    let crit = AveragedFitCriterion;
    for case in fx.get("cases").unwrap().as_arr().unwrap() {
        let name = case.get("name").unwrap().as_str().unwrap();
        let store = residuals(&fx, case);
        let d = view(&store);
        let draws: Vec<Vec<usize>> = case
            .get("draws")
            .unwrap()
            .as_arr()
            .unwrap()
            .iter()
            .map(|r| r.as_arr().unwrap().iter().map(|v| f(v) as usize).collect())
            .collect();
        let r = scale_with_ci(&crit, &d, &draws);
        let ref_ls = f(case.get("log_s").unwrap());
        let ds = (r.s / ref_ls.exp() - 1.0).abs();
        let rel = |a: f64, b: f64| (a / b.exp() - 1.0).abs();
        let dci = rel(r.ci.0, f(case.get("infl_lo").unwrap())).max(rel(r.ci.1, f(case.get("infl_hi").unwrap())));
        let draw_ci =
            rel(r.ci_raw.0, f(case.get("boot_lo").unwrap())).max(rel(r.ci_raw.1, f(case.get("boot_hi").unwrap())));
        let rw: Vec<f64> = case.get("weights").unwrap().as_arr().unwrap().iter().map(f).collect();
        let dw = r
            .estimate
            .weights
            .iter()
            .zip(&rw)
            .map(|(a, b)| (a - b).abs())
            .fold(0.0, f64::max);
        let dne = (r.estimate.n_eff - f(case.get("n_eff").unwrap())).abs();
        let rsc: Vec<f64> = case.get("scores").unwrap().as_arr().unwrap().iter().map(f).collect();
        let dsc = r
            .estimate
            .scores
            .iter()
            .zip(&rsc)
            .map(|(a, b)| (a - b).abs())
            .fold(0.0, f64::max);
        println!(
            "PARITY m0avg {name:44} N={:3} s_hat {:.5}% | CI inflated {:.5}% (raw {:.5}%) | weights {:.2e} | n_eff {:.2e} | scores {:.1e} | ceiling {}",
            r.n_tokens,
            ds * 100.0,
            dci * 100.0,
            draw_ci * 100.0,
            dw,
            dne,
            dsc,
            if r.estimate.best == f(case.get("best").unwrap()) as usize { "same" } else { "DIFFERENT" }
        );
        assert_eq!(
            r.estimate.best,
            f(case.get("best").unwrap()) as usize,
            "{name}: chosen ceiling"
        );
        assert!(ds < 0.002, "{name}: s_hat differs by {:.4}%", ds * 100.0);
        assert!(dci < 0.005, "{name}: inflated CI differs by {:.4}%", dci * 100.0);
        assert!(dw < 1e-3, "{name}: weights differ by {dw}");
        worst_s = worst_s.max(ds);
        worst_ci = worst_ci.max(dci);
        worst_w = worst_w.max(dw);
        worst_ne = worst_ne.max(dne);
    }
    println!(
        "PARITY m0avg worst: s_hat {:.5}% (limit 0.2%), inflated CI {:.5}% (limit 0.5%), weights {:.2e} (limit 1e-3), n_eff {:.2e}",
        worst_s * 100.0,
        worst_ci * 100.0,
        worst_w,
        worst_ne
    );
}

#[test]
fn fit_criterion_is_the_argmin_of_the_same_scores() {
    let fx = fixtures();
    for case in fx.get("cases").unwrap().as_arr().unwrap() {
        let store = residuals(&fx, case);
        let d = view(&store);
        let a = estimate(&AveragedFitCriterion, &d);
        let b = estimate(&FitCriterion, &d);
        assert_eq!(a.scores, b.scores);
        assert_eq!(b.n_eff, 1.0);
        assert_eq!(b.weights.iter().filter(|w| **w == 1.0).count(), 1);
        // the argmin has the largest averaged weight, and averaging only moves s by the spread of the ceilings
        assert_eq!(a.best, b.best);
        assert!((a.log_s - b.log_s).abs() < 0.05);
    }
}

#[test]
fn weights_follow_the_formula() {
    let w = AveragedFitCriterion.weights(&[0.10, 0.11, 0.2], 20);
    // w ~ sigma^-N: (0.10/0.11)^20 = 0.1486 relative to the best
    let z = 1.0 + (0.10f64 / 0.11).powi(20) + (0.10f64 / 0.2).powi(20);
    assert!((w[0] - 1.0 / z).abs() < 1e-12);
    assert!((w.iter().sum::<f64>() - 1.0).abs() < 1e-12);
}
