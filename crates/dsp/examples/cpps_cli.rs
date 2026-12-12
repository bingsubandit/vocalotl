//! `cpps_cli FILE.f32 SAMPLE_RATE [robust|slow|ls] [dt]`: CPPS of a raw little-endian f32 file with Praat's default settings.
use vocalotl_dsp::cpps::{cpps, CppsSettings, TrendFit};

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let raw = std::fs::read(&a[1]).unwrap();
    let x: Vec<f64> = raw
        .chunks_exact(4)
        .map(|c| f32::from_le_bytes([c[0], c[1], c[2], c[3]]) as f64)
        .collect();
    let fs: u32 = a[2].parse().unwrap();
    let mut s = CppsSettings::default();
    s.fit = match a.get(3).map(String::as_str) {
        Some("robust") => TrendFit::Robust,
        Some("ls") => TrendFit::LeastSquares,
        _ => TrendFit::RobustSlow,
    };
    if let Some(dt) = a.get(4) {
        s.time_step = dt.parse().unwrap();
    }
    let r = cpps(&x, fs, &s).expect("too short");
    println!("{:.4}", r.cpps_db);
}
