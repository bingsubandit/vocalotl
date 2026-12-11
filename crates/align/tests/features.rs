use vocalotl_align::features::{n_frames, FrontEnd, NMEL};

fn read_f32(p: &str) -> Vec<f32> {
    let b = std::fs::read(format!("{}/tests/golden/{}", env!("CARGO_MANIFEST_DIR"), p)).unwrap();
    b.chunks_exact(4).map(|c| f32::from_le_bytes([c[0], c[1], c[2], c[3]])).collect()
}

#[test]
fn features_match_python_mirror() {
    let x = read_f32("audio.f32");
    let want = read_f32("feat_scale3.f32");
    let got = FrontEnd::new().features(&x, 18.42, 3.0);
    assert_eq!(got.len(), n_frames(x.len()) * NMEL);
    assert_eq!(got.len(), want.len());
    let worst = got.iter().zip(&want).map(|(a, b)| (a - b).abs()).fold(0f32, f32::max);
    assert!(worst < 2e-3, "max abs difference {}", worst);
}
