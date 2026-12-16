//! `vocalotl-cues --sessions N`: one line per (speaker, session), the first N usable clips in clip-number order, no clip names in the output.
//! Synthetic input only: the app's Rainbow Passage fixture (public-domain LJ Speech voice through Piper) under made-up clip names.
use std::io::Write;
use std::process::Command;
use vocalotl_dsp::json::{parse, Value};

fn run(manifest_rows: &[String], extra: &[&str]) -> (Vec<Value>, String, bool) {
    let m = env!("CARGO_MANIFEST_DIR");
    let d = std::env::temp_dir().join(format!("vocalotl-sessions-test-{}-{}", std::process::id(), manifest_rows.len()));
    std::fs::create_dir_all(&d).unwrap();
    let mf = d.join("manifest.tsv");
    let mut f = std::fs::File::create(&mf).unwrap();
    for r in manifest_rows {
        writeln!(f, "{r}").unwrap();
    }
    let dict = format!("{m}/tests/fixtures/rainbow.dict");
    let out = d.join("out.jsonl");
    let st = Command::new(env!("CARGO_BIN_EXE_vocalotl-cues"))
        .args(["--manifest", mf.to_str().unwrap(), "--cmudict", &dict, "--out", out.to_str().unwrap(), "--boot", "10", "--scale-method", "2"])
        .args(extra)
        .output()
        .unwrap();
    let txt = std::fs::read_to_string(&out).unwrap_or_default();
    let lines = txt.lines().map(|l| parse(l).expect("valid JSON line")).collect();
    (lines, txt, st.status.success())
}

fn row(speaker: &str, session: u32, clip: u64, wav: &str, table: u32) -> String {
    let m = env!("CARGO_MANIFEST_DIR");
    let text = std::fs::read_to_string(format!("{m}/../align/data/rainbow.txt")).unwrap().trim().to_string();
    format!(
        "commonvoice\t{speaker}\tcommon_voice_en_{clip}\t{wav}\t{text}\tsex=F;session={session};session_clips={table}"
    )
}

fn num(v: &Value, k: &str) -> Option<f64> {
    v.get(k).and_then(Value::as_f64)
}

#[test]
fn first_n_usable_in_clip_order_one_line_per_session() {
    let m = env!("CARGO_MANIFEST_DIR");
    let good = format!("{m}/../../app/tests/fixtures/fixture.wav");
    let missing = "/nonexistent/clip.wav";
    // session 0 of spk1: clip numbers listed out of order; the clip with the lowest number is unreadable (a failed clip, skipped), 
    // clips 101..=105 are readable (5 usable), clip 900 is unreadable but comes after the 4th usable clip (--sessions 4), so it is never processed.
    let mut rows = vec![row("spk1", 0, 900, missing, 7)];
    for n in (101..=105).rev() {
        rows.push(row("spk1", 0, n, &good, 7));
    }
    rows.push(row("spk1", 0, 100, missing, 7));
    // session 1 of spk1: 2 usable clips only (kept, marked)
    for n in [60_000_201u64, 60_000_202] {
        rows.push(row("spk1", 1, n, &good, 2));
    }
    let (lines, txt, ok) = run(&rows, &["--sessions", "4", "--threads", "2"]);
    assert!(ok);
    assert_eq!(lines.len(), 2, "one line per session and no clip lines: {txt}");
    for l in &lines {
        assert_eq!(l.get("kind").and_then(Value::as_str), Some("session"));
        assert_eq!(l.get("speaker").and_then(Value::as_str), Some("spk1"));
        assert_eq!(l.get("status").and_then(Value::as_str), Some("ok"), "{txt}");
    }
    assert!(!txt.contains("common_voice") && !txt.contains("\"utt\""), "no clip name in the output");
    let (s0, s1) = (&lines[0], &lines[1]);
    // output schema: the keys of a session line (no `utt`, no clip or client field)
    let keys: Vec<&str> = match s0 {
        Value::Obj(o) => o.iter().map(|(k, _)| k.as_str()).collect(),
        _ => panic!("object expected"),
    };
    for k in [
        "kind", "corpus", "speaker", "meta", "version", "status", "n_utterances", "n_utterances_ok", "session", "n_clips", "n_clips_table", "n_clips_fetched",
        "n_failed", "complete", "native_rate_min", "native_rate_max", "voiced_s", "cues", "quality", "dsp",
    ] {
        assert!(keys.contains(&k), "key {k} missing from {keys:?}");
    }
    assert!(!keys.contains(&"utt"));
    let meta = s0.get("meta").unwrap();
    assert_eq!(meta.get("sex").and_then(Value::as_str), Some("F"));
    assert_eq!(num(s0, "session"), Some(0.0));
    assert_eq!(num(s0, "n_clips"), Some(4.0));
    assert_eq!(num(s0, "n_clips_fetched"), Some(5.0)); // 100 failed, then 101..=104 usable; 105 and 900 unprocessed
    assert_eq!(num(s0, "n_failed"), Some(1.0));
    assert_eq!(num(s0, "n_clips_table"), Some(7.0));
    assert_eq!(s0.get("complete"), Some(&Value::Bool(true)));
    assert_eq!(num(s0, "native_rate_min"), num(s0, "native_rate_max"));
    assert_eq!(num(s1, "session"), Some(1.0));
    assert_eq!(num(s1, "n_clips"), Some(2.0));
    assert_eq!(s1.get("complete"), Some(&Value::Bool(false)));
    // the pool is the first 4 only: voiced seconds of the 4-clip pool exceed the 2-clip pool's, and the 2 s rule value is exposed
    assert!(num(s0, "voiced_s").unwrap() > num(s1, "voiced_s").unwrap());
    let c = s0.get("cues").unwrap();
    for k in ["f0g_median_hz", "f0g_median_st_re100", "scale", "scale_m0avg"] {
        assert!(num(c, k).is_some(), "{k} missing: {txt}");
    }
    assert_eq!(c.get("criterion").and_then(Value::as_str), Some("fuse"));
    assert_eq!(c.get("scale_ci95").and_then(Value::as_arr).map(|a| a.len()), Some(2));
    // determinism: another thread count, same bytes
    let (_, txt2, _) = run(&rows, &["--sessions", "4", "--threads", "1"]);
    assert_eq!(txt, txt2);
}

#[test]
fn session_with_no_usable_clip_is_kept_as_failed_with_counts() {
    let rows: Vec<String> = (1..=3).map(|n| row("spk2", 4, n, "/nonexistent/clip.wav", 3)).collect();
    let (lines, txt, ok) = run(&rows, &["--sessions", "12"]);
    assert!(ok);
    assert_eq!(lines.len(), 1, "{txt}");
    let l = &lines[0];
    assert_eq!(l.get("status").and_then(Value::as_str), Some("failed"));
    assert_eq!((num(l, "session"), num(l, "n_clips"), num(l, "n_failed")), (Some(4.0), Some(0.0), Some(3.0)));
}

#[test]
fn sessions_need_the_session_meta() {
    let m = env!("CARGO_MANIFEST_DIR");
    let good = format!("{m}/../../app/tests/fixtures/fixture.wav");
    let r = format!("commonvoice\tspk\tcommon_voice_en_1\t{good}\tthe sea\tsex=F");
    let (_, _, ok) = run(&[r], &["--sessions", "12"]);
    assert!(!ok);
}
