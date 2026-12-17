//! Native reference for the native/browser parity test (`app/src/lib/parity.test.ts`).
//!
//! `parity_dump WAV ANALYZE.json QUALITY.json > golden.json`: runs every WASM entry point of the crate on a 16 kHz mono 16-bit WAV
//! natively, exactly as the app calls them (`app/src/lib/analysis.ts`): at 16 kHz, and as a 48 kHz recording that the app resamples
//! to 16 kHz first. ANALYZE.json is the analysis request (intervals, speech, pauses from the aligner), QUALITY.json the
//! `vl_quality` request. Regenerate with `app/scripts/update-parity.sh`; `tests/parity_golden.rs` keeps the file in step with the code.
use vocalotl_dsp::analysis::analyze_json;
use vocalotl_dsp::checks::{check_json, quality_json};
use vocalotl_dsp::f0::track_f0;
use vocalotl_dsp::resample::resample_to;

fn wav16(b: &[u8]) -> (u32, Vec<f32>) {
    assert!(&b[0..4] == b"RIFF" && &b[8..12] == b"WAVE", "not a WAV");
    let (mut o, mut rate) = (12, 0u32);
    while o + 8 <= b.len() {
        let size = u32::from_le_bytes([b[o + 4], b[o + 5], b[o + 6], b[o + 7]]) as usize;
        if &b[o..o + 4] == b"fmt " {
            let ch = u16::from_le_bytes([b[o + 10], b[o + 11]]);
            let bits = u16::from_le_bytes([b[o + 22], b[o + 23]]);
            assert!(ch == 1 && bits == 16, "mono 16-bit only");
            rate = u32::from_le_bytes([b[o + 12], b[o + 13], b[o + 14], b[o + 15]]);
        } else if &b[o..o + 4] == b"data" {
            let n = size.min(b.len() - o - 8);
            let x = b[o + 8..o + 8 + n]
                .chunks_exact(2)
                .map(|c| i16::from_le_bytes([c[0], c[1]]) as f32 / 32768.0)
                .collect();
            return (rate, x);
        }
        o += 8 + size + (size & 1);
    }
    panic!("no data chunk");
}

/// What the browser's `Dsp.resample` returns: the resampled signal rounded to f32.
fn resample32(x: &[f32], from: u32, to: u32) -> Vec<f32> {
    let y: Vec<f64> = x.iter().map(|&v| v as f64).collect();
    resample_to(&y, from, to).into_iter().map(|v| v as f32).collect()
}

fn track(x: &[f32], rate: u32) -> String {
    let y: Vec<f64> = x.iter().map(|&v| v as f64).collect();
    let t = track_f0(&y, rate);
    // the WASM returns f32 per frame
    t.f0.iter().map(|&v| format!("{}", v as f32)).collect::<Vec<_>>().join(",")
}

fn stats(x: &[f32]) -> String {
    let n = x.len();
    let (mut s, mut a, mut q) = (0f64, 0f64, 0f64);
    for &v in x {
        s += v as f64;
        a += (v as f64).abs();
        q += (v as f64) * (v as f64);
    }
    let pick: Vec<String> = (0..16).map(|k| format!("{}", x[(k * (n - 1)) / 15])).collect();
    format!("{{\"n\":{n},\"sum\":{s},\"sum_abs\":{a},\"sum_sq\":{q},\"samples\":[{}]}}", pick.join(","))
}

fn case(name: &str, rec: &[f32], rate: u32, pcm16: &[f32], analyze: &str, quality: &str) -> String {
    format!(
        "{{\"name\":\"{name}\",\"rate\":{rate},\"check\":{},\"analyze\":{},\"quality\":{},\"f0_track\":[{}],\"pcm16\":{}}}",
        check_json(rec, rate),
        analyze_json(pcm16, 16000, analyze),
        quality_json(pcm16, 16000, quality),
        track(pcm16, 16000),
        stats(pcm16),
    )
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let (rate, x) = wav16(&std::fs::read(&a[1]).unwrap());
    assert_eq!(rate, 16000, "fixture must be 16 kHz");
    let analyze = std::fs::read_to_string(&a[2]).unwrap();
    let quality = std::fs::read_to_string(&a[3]).unwrap();
    let up = resample32(&x, 16000, 48000);
    let back = resample32(&up, 48000, 16000);
    let cases = [
        case("16k", &x, 16000, &x, &analyze, &quality),
        case("48k", &up, 48000, &back, &analyze, &quality),
    ];
    println!("{{\"cases\":[{}],\"upsampled48k\":{}}}", cases.join(","), stats(&up));
}
