//! Shipped vowel norms for real voices (ARPA labels), as used by the benchmarked M1 v2 estimator.
//!
//! Source and provenance are in `data/arpa_norms_m1v2.json` (the bench commit and the sha256 of
//! `bench/m1v2_frozen_params.json`): fitted on the real development speakers only, never on test speakers.

use crate::json::{parse, Value};

const DATA: &str = include_str!("../data/arpa_norms_m1v2.json");

/// Short provenance string reported in the result JSON.
pub const PROVENANCE: &str =
    "arpa_norms_m1v2 (bench e713b62, mu_real all|m0avg, real dev speakers; see data/arpa_norms_m1v2.json)";

/// (label, [F1, F2, F3] in Hz).
pub fn arpa_norms() -> Vec<(String, [f64; 3])> {
    let v = parse(DATA).expect("bundled norms parse");
    let mut out = Vec::new();
    if let Some(Value::Obj(o)) = v.get("hz") {
        for (k, a) in o {
            let a = a.as_arr().expect("norm array");
            out.push((
                k.clone(),
                [a[0].as_f64().unwrap(), a[1].as_f64().unwrap(), a[2].as_f64().unwrap()],
            ));
        }
    }
    out
}

/// Label normalised for matching: upper case, stress digit removed (`ih1` -> `IH`).
fn canon(l: &str) -> String {
    l.trim_end_matches(|c: char| c.is_ascii_digit()).to_uppercase()
}

/// Index of the norm for an interval label: exact match first, then case- and stress-insensitive.
pub fn find(norms: &[(String, [f64; 3])], label: &str) -> Option<usize> {
    norms
        .iter()
        .position(|(l, _)| l == label)
        .or_else(|| norms.iter().position(|(l, _)| canon(l) == canon(label)))
}
