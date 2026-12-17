//! CPPS against Praat's `PowerCepstrogram: Get CPPS...` (parselmouth 0.4.7 = Praat 6.4) on the 15 s LibriSpeech clip of
//! the parity fixtures (CC BY 4.0), whole and in 3 s pieces, for the three trend-fit methods, with Praat's documented
//! default settings. Fixture: `tests/fixtures/cpps_praat.json` (`tools/gen_cpps_fixture.py`).
//! Target (brief): within 0.5 dB median on real speech.

use vocalotl_dsp::cpps::{cpps, cpps_within, CppsSettings, TrendFit};
use vocalotl_dsp::json::{parse, Value};
use vocalotl_dsp::scale::median;

const DIR: &str = concat!(env!("CARGO_MANIFEST_DIR"), "/tests/fixtures");
const FITS: [(&str, TrendFit); 3] = [
    ("robust", TrendFit::Robust),
    ("slow", TrendFit::RobustSlow),
    ("ls", TrendFit::LeastSquares),
];

fn clip() -> Vec<f64> {
    std::fs::read(format!("{DIR}/real_clip.f32"))
        .unwrap()
        .chunks_exact(4)
        .map(|c| f32::from_le_bytes([c[0], c[1], c[2], c[3]]) as f64)
        .collect()
}

fn settings(fit: TrendFit) -> CppsSettings {
    CppsSettings {
        fit,
        ..CppsSettings::default()
    }
}

#[test]
fn cpps_matches_praat_on_real_speech() {
    let x = clip();
    let fx = parse(&std::fs::read_to_string(format!("{DIR}/cpps_praat.json")).unwrap()).unwrap();
    let g = |v: &Value, k: &str| v.get(k).unwrap().as_f64().unwrap();
    let pieces = fx.get("pieces").unwrap().as_arr().unwrap();
    for (name, fit) in FITS {
        let mut d = Vec::new();
        for p in pieces {
            let (a, b) = ((g(p, "start") * 16000.0) as usize, (g(p, "end") * 16000.0) as usize);
            let mine = cpps(&x[a..b], 16000, &settings(fit)).unwrap().cpps_db;
            d.push(mine - g(p, name));
        }
        let mut ad: Vec<f64> = d.iter().map(|v| v.abs()).collect();
        let (med_abs, max_abs) = (median(&mut ad.clone()), ad.iter().cloned().fold(0.0, f64::max));
        let mut dd = d.clone();
        let med_signed = median(&mut dd);
        ad.clear();
        // whole clip (slow fit: about 6 s)
        let whole = cpps(&x, 16000, &settings(fit)).unwrap().cpps_db;
        let dw = whole - g(fx.get("whole").unwrap(), name);
        println!(
            "CPPS {name:6}: {} 3 s pieces, crate - Praat: median {med_signed:+.3} dB, median |diff| {med_abs:.3}, max |diff| {max_abs:.3}; whole 15 s clip: {whole:.3} vs Praat {:.3} ({dw:+.3})",
            d.len(),
            g(fx.get("whole").unwrap(), name)
        );
        assert!(med_abs < 0.5, "{name}: median |diff| {med_abs}");
        assert!(dw.abs() < 0.5, "{name}: whole clip off by {dw}");
    }
}

#[test]
fn cpps_is_higher_for_a_periodic_signal_than_for_noise() {
    let fs = 16000u32;
    let n = fs as usize * 2;
    // glottal-pulse-like train at 120 Hz through a one-pole low-pass, vs white noise
    let mut seed = 7u64;
    let mut rnd = || {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (seed >> 33) as f64 / (1u64 << 31) as f64 - 0.5
    };
    let period = (fs as f64 / 120.0).round() as usize;
    let mut y = 0.0;
    let voiced: Vec<f64> = (0..n)
        .map(|i| {
            let e = if i % period == 0 { 1.0 } else { 0.0 } + 0.01 * rnd();
            y = 0.9 * y + e;
            y
        })
        .collect();
    let noise: Vec<f64> = (0..n).map(|_| rnd()).collect();
    let s = settings(TrendFit::Robust);
    let (a, b) = (cpps(&voiced, fs, &s).unwrap().cpps_db, cpps(&noise, fs, &s).unwrap().cpps_db);
    println!("CPPS pulse train {a:.2} dB, noise {b:.2} dB");
    assert!(a > b + 5.0);
}

#[test]
fn cpps_other_sample_rates_and_short_input() {
    let x = clip();
    let s = settings(TrendFit::Robust);
    let a = cpps(&x[..32000], 16000, &s).unwrap().cpps_db;
    // 8 kHz decimation: the same speech below 4 kHz (max frequency stays 5000 Hz: upsampled to 10 kHz by the resampler)
    let d: Vec<f64> = x[..32000].iter().step_by(2).cloned().collect();
    let b = cpps(&d, 8000, &s).unwrap().cpps_db;
    println!("CPPS 16 kHz {a:.3}, naive 8 kHz decimation {b:.3}");
    assert!(a.is_finite() && b.is_finite());
    assert!(cpps(&x[..1000], 16000, &s).is_none());
}

#[test]
fn cpps_within_intervals_equals_the_mean_of_the_full_run_over_those_frames_bit_for_bit() {
    let x = clip();
    let iv = [(0.4, 1.1), (2.0, 2.05), (3.3, 4.9), (14.0, 15.0), (20.0, 21.0)];
    for (_, fit) in FITS {
        let s = settings(fit);
        let full = cpps(&x, 16000, &s).unwrap();
        let part = cpps_within(&x, 16000, &s, Some(&iv)).unwrap();
        assert!(!part.t.is_empty() && part.t.len() < full.t.len() / 2);
        let mut it = full.t.iter().zip(&full.cpp_db);
        for (t, c) in part.t.iter().zip(&part.cpp_db) {
            let (_, fc) = it.find(|(ft, _)| *ft == t).expect("frame missing in the full run");
            assert_eq!(c.to_bits(), fc.to_bits());
        }
        assert_eq!(part.cpps_db, part.mean_within(&iv));
        assert_eq!(part.mean_within(&iv), full.mean_within(&iv));
        assert_eq!(part.count_within(&iv), full.count_within(&iv));
    }
}
