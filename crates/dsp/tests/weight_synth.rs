//! H1*-H2* and H2*-H4* against a known source spectrum: harmonic source with set H1-H2 and H2-H4, shaped by an
//! analog cascade of resonators (F1..F3 of five vowels plus F4, F5 that the correction does not know about), at
//! F0 = 100..300 Hz. The corrected value must recover the source difference within 1 dB; the uncorrected error is
//! printed to show what the correction buys.

use vocalotl_dsp::f0::F0Track;
use vocalotl_dsp::formants::{frame_times, FormantTrack, Method, Tracker};
use vocalotl_dsp::harmonics::{HarmonicAnalyzer, Model};
use vocalotl_dsp::scale::median;
use vocalotl_dsp::weight::token_weight;

const FS: u32 = 16000;
const CEIL: f64 = 5500.0;

/// (name, F1..F3, B1..B3); F4 3500 (B 200) and F5 4500 (B 250) are always present in the synthetic vocal tract.
const VOWELS: [(&str, [f64; 3], [f64; 3]); 5] = [
    ("a", [700.0, 1220.0, 2600.0], [60.0, 90.0, 150.0]),
    ("i", [300.0, 2300.0, 3000.0], [50.0, 100.0, 180.0]),
    ("u", [320.0, 800.0, 2400.0], [50.0, 80.0, 140.0]),
    ("e", [480.0, 1900.0, 2500.0], [55.0, 90.0, 150.0]),
    ("o", [500.0, 900.0, 2400.0], [55.0, 80.0, 140.0]),
];

fn resonator_db(f: f64, formant: f64, bw: f64) -> f64 {
    let b2 = (bw / 2.0).powi(2);
    10.0 * ((formant * formant + b2).powi(2) / (((f - formant).powi(2) + b2) * ((f + formant).powi(2) + b2))).log10()
}

/// Source level (dB) of harmonic k (1-based): H1 = 0, H2 = -d12, H4 = -d12 - d24, H3 between, then -12 dB/octave.
fn source_db(k: usize, d12: f64, d24: f64) -> f64 {
    match k {
        1 => 0.0,
        2 => -d12,
        3 => -d12 - 0.5 * d24 - 1.5,
        4 => -d12 - d24,
        _ => -d12 - d24 - 12.0 * (k as f64 / 4.0).log2(),
    }
}

fn synth(f0: f64, formants: &[f64; 3], bws: &[f64; 3], d12: f64, d24: f64, dur: f64) -> Vec<f64> {
    let n = (dur * FS as f64) as usize;
    let mut x = vec![0.0; n];
    let kmax = ((FS as f64 / 2.0 - 100.0) / f0) as usize;
    let mut seed = 99u64;
    for k in 1..=kmax {
        let f = k as f64 * f0;
        let mut l = source_db(k, d12, d24);
        for (&fm, &b) in formants.iter().zip(bws) {
            l += resonator_db(f, fm, b);
        }
        l += resonator_db(f, 3500.0, 200.0) + resonator_db(f, 4500.0, 250.0);
        let amp = 10f64.powf(l / 20.0);
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let ph = (seed >> 11) as f64 / (1u64 << 53) as f64 * 2.0 * std::f64::consts::PI;
        for (i, v) in x.iter_mut().enumerate() {
            *v += amp * (2.0 * std::f64::consts::PI * f * i as f64 / FS as f64 + ph).cos();
        }
    }
    let peak = x.iter().fold(0.0f64, |a, v| a.max(v.abs()));
    x.iter().map(|v| v / peak * 0.5).collect()
}

fn f0_track(f0: f64) -> F0Track {
    F0Track {
        hop: 0.01,
        f0: vec![f0; 100],
        voiced_prob: vec![1.0; 100],
    }
}

/// Oracle formants (true F, B), both correction readings: medians of (raw H1-H2, corrected sampled, corrected analog,
/// raw H2-H4, corrected H2-H4 sampled).
fn oracle(x: &[f64], f0: f64, fm: &[f64; 3], bw: &[f64; 3]) -> [f64; 5] {
    let dur = x.len() as f64 / FS as f64;
    let fb = [(fm[0], bw[0]), (fm[1], bw[1]), (fm[2], bw[2])];
    let mut ha = HarmonicAnalyzer::default();
    let mut v: [Vec<f64>; 5] = Default::default();
    for &t in &frame_times(dur) {
        let h = ha.measure(x, FS, (t * FS as f64) as usize, f0, Some(fm[2])).unwrap();
        let (s, _) = h.corrected(&fb, Model::Sampled(2.0 * CEIL));
        let (a, _) = h.corrected(&fb, Model::Analog);
        v[0].push(h.h[0] - h.h[1]);
        v[1].push(s[0] - s[1]);
        v[2].push(a[0] - a[1]);
        v[3].push(h.h[1] - h.h[3]);
        v[4].push(s[1] - s[3]);
    }
    let mut out = [0.0; 5];
    for i in 0..5 {
        out[i] = median(&mut v[i]);
    }
    out
}

#[test]
fn corrected_h1h2_recovers_the_source() {
    let (mut worst_raw, mut worst_oracle, mut worst_analog, mut worst_tracker) = (0.0f64, 0.0f64, 0.0f64, 0.0f64);
    let (mut worst_raw24, mut worst_or24, mut worst_tr24) = (0.0f64, 0.0f64, 0.0f64);
    let mut worst_tracker_low = 0.0f64;
    let mut by_f0 = [0.0f64; 5];
    println!("vowel F0  src12 | H1-H2 raw  err | oracle H1*-H2* err (analog) | tracker H1*-H2* err | H2-H4: raw err  oracle err  tracker err");
    for (name, fm, bw) in VOWELS {
        for f0 in [100.0, 150.0, 200.0, 250.0, 300.0] {
            for d12 in [3.0, 9.0] {
                let d24 = 4.0;
                let x = synth(f0, &fm, &bw, d12, d24, 0.5);
                let o = oracle(&x, f0, &fm, &bw);
                let dur = x.len() as f64 / FS as f64;
                let nfr = frame_times(dur).len();
                let mut tr = Tracker::default();
                let track: FormantTrack = tr.track(&x, FS, CEIL, Method::Dap, 10, &vec![f0; nfr]);
                let w = token_weight(&x, FS, 0.0, &f0_track(f0), Some((&track, CEIL))).unwrap();
                let (e_raw, e_or, e_an) = (o[0] - d12, o[1] - d12, o[2] - d12);
                let e_tr = w.h1h2_star_db - d12;
                let (e_raw24, e_or24, e_tr24) = (o[3] - d24, o[4] - d24, w.h2h4_star_db - d24);
                println!(
                    "{name}  {f0:5.0} {d12:5.1} | {:6.2} {:6.2} | {:6.2} {:6.2} ({:6.2}) | {:6.2} {:6.2} | {:6.2} {:6.2} {:6.2}",
                    o[0], e_raw, o[1], e_or, e_an, w.h1h2_star_db, e_tr, e_raw24, e_or24, e_tr24
                );
                worst_raw = worst_raw.max(e_raw.abs());
                worst_oracle = worst_oracle.max(e_or.abs());
                worst_analog = worst_analog.max(e_an.abs());
                worst_tracker = worst_tracker.max(e_tr.abs());
                if f0 <= 200.0 {
                    worst_tracker_low = worst_tracker_low.max(e_tr.abs());
                }
                let bin = ((f0 - 100.0) / 50.0) as usize;
                by_f0[bin] = by_f0[bin].max(e_tr.abs());
                worst_raw24 = worst_raw24.max(e_raw24.abs());
                worst_or24 = worst_or24.max(e_or24.abs());
                worst_tr24 = worst_tr24.max(e_tr24.abs());
            }
        }
    }
    println!(
        "WORST |H1-H2 error| dB: uncorrected {worst_raw:.2}, corrected with true formants {worst_oracle:.2} (analog reading {worst_analog:.2}), corrected with tracked formants {worst_tracker:.2} (F0 <= 200: {worst_tracker_low:.2})"
    );
    println!(
        "WORST |H2-H4 error| dB: uncorrected {worst_raw24:.2}, corrected with true formants {worst_or24:.2}, corrected with tracked formants {worst_tr24:.2}"
    );
    println!("WORST |H1*-H2* error| with tracked formants by F0 (100, 150, 200, 250, 300 Hz): {by_f0:.2?}");
    assert!(by_f0[0] < 1.0, "tracked-formant correction off by {} dB at F0 100 Hz", by_f0[0]);
    assert!(worst_oracle < 1.0, "true-formant correction off by {worst_oracle} dB");
    assert!(worst_analog < 1.0, "analog reading off by {worst_analog} dB");
    assert!(worst_or24 < 1.0, "H2-H4 true-formant correction off by {worst_or24} dB");
    assert!(worst_raw > worst_oracle, "the correction must help");
}
