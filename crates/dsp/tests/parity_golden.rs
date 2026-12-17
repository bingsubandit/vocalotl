//! The native half of the native/browser parity test: the code in this crate must still give the committed reference
//! (`app/tests/fixtures/parity/golden.json`, written by `examples/parity_dump.rs`), which `app/src/lib/parity.test.ts` then compares with
//! the built WASM. If this fails after a deliberate change of the dsp, regenerate with `app/scripts/update-parity.sh` and review the diff.
use std::process::Command;
use vocalotl_dsp::json::{parse, Value};

fn flatten(v: &Value, path: &str, out: &mut Vec<(String, f64)>) {
    match v {
        Value::Num(x) => out.push((path.to_string(), *x)),
        Value::Arr(a) => a.iter().enumerate().for_each(|(i, e)| flatten(e, &format!("{path}[{i}]"), out)),
        Value::Obj(o) => o.iter().for_each(|(k, e)| flatten(e, &format!("{path}.{k}"), out)),
        _ => {}
    }
}

#[test]
fn native_output_equals_the_committed_reference() {
    let root = concat!(env!("CARGO_MANIFEST_DIR"), "/../../app/tests/fixtures");
    let out = Command::new(env!("CARGO"))
        .args(["run", "--release", "--quiet", "--example", "parity_dump", "--"])
        .args([
            format!("{root}/fixture.wav"),
            format!("{root}/parity/request.json"),
            format!("{root}/parity/quality.json"),
        ])
        .current_dir(env!("CARGO_MANIFEST_DIR"))
        .output()
        .unwrap();
    assert!(out.status.success(), "{}", String::from_utf8_lossy(&out.stderr));
    let now = parse(std::str::from_utf8(&out.stdout).unwrap()).unwrap();
    let gold = parse(&std::fs::read_to_string(format!("{root}/parity/golden.json")).unwrap()).unwrap();
    let (mut a, mut b) = (vec![], vec![]);
    flatten(&now, "", &mut a);
    flatten(&gold, "", &mut b);
    assert_eq!(a.len(), b.len(), "different number of numeric fields");
    for ((p, x), (q, y)) in a.iter().zip(&b) {
        assert_eq!(p, q);
        // the same machine code: equal, with a margin for a libm of another platform (CI runner vs the box that wrote it)
        assert!((x - y).abs() <= 1e-9 + 1e-8 * x.abs().max(y.abs()), "{p}: {x} vs {y}");
    }
}
