//! Plain C ABI for WASM (no wasm-bindgen): allocate buffers in linear memory, call `vl_analyze`, read the result.
//!
//! JS: `p = vl_alloc(n*4)`; write Float32 PCM at p; `q = vl_alloc(len)`; write the request UTF-8 JSON at q;
//! `r = vl_analyze(p, n, sampleRate, q, len)`; the result is `[u32 little-endian length][UTF-8 JSON]` at r;
//! free with `vl_free(p, n*4)`, `vl_free(q, len)`, `vl_free_result(r)`.

use crate::analysis::analyze_json;

#[no_mangle]
pub extern "C" fn vl_alloc(n: usize) -> *mut u8 {
    let mut v = Vec::<u8>::with_capacity(n.max(1));
    let p = v.as_mut_ptr();
    std::mem::forget(v);
    p
}

/// # Safety
/// `p` must come from `vl_alloc(n)` with the same `n`.
#[no_mangle]
pub unsafe extern "C" fn vl_free(p: *mut u8, n: usize) {
    drop(Vec::from_raw_parts(p, 0, n.max(1)));
}

/// # Safety
/// `pcm` must point to `n` f32 values (4-byte aligned, as returned by `vl_alloc`), `req` to `req_len` UTF-8 bytes.
#[no_mangle]
pub unsafe extern "C" fn vl_analyze(
    pcm: *const f32,
    n: usize,
    sample_rate: u32,
    req: *const u8,
    req_len: usize,
) -> *mut u8 {
    let pcm = std::slice::from_raw_parts(pcm, n);
    let req = std::str::from_utf8(std::slice::from_raw_parts(req, req_len)).unwrap_or("{}");
    let out = analyze_json(pcm, sample_rate, req);
    let mut buf = Vec::with_capacity(4 + out.len());
    buf.extend_from_slice(&(out.len() as u32).to_le_bytes());
    buf.extend_from_slice(out.as_bytes());
    let boxed = buf.into_boxed_slice();
    Box::into_raw(boxed) as *mut u8
}

/// # Safety
/// `p` must be a pointer returned by `vl_analyze` (not yet freed).
#[no_mangle]
pub unsafe extern "C" fn vl_free_result(p: *mut u8) {
    let len = u32::from_le_bytes([*p, *p.add(1), *p.add(2), *p.add(3)]) as usize + 4;
    drop(Box::from_raw(std::ptr::slice_from_raw_parts_mut(p, len)));
}

fn pack(out: String) -> *mut u8 {
    let mut buf = Vec::with_capacity(4 + out.len());
    buf.extend_from_slice(&(out.len() as u32).to_le_bytes());
    buf.extend_from_slice(out.as_bytes());
    Box::into_raw(buf.into_boxed_slice()) as *mut u8
}

/// Audio checks of a recording at its native rate (`checks::check_json`); result as `vl_analyze`.
///
/// # Safety
/// `pcm` must point to `n` f32 values (4-byte aligned, as returned by `vl_alloc`).
#[no_mangle]
pub unsafe extern "C" fn vl_check(pcm: *const f32, n: usize, sample_rate: u32) -> *mut u8 {
    pack(crate::checks::check_json(
        std::slice::from_raw_parts(pcm, n),
        sample_rate,
    ))
}

/// Passage quality (SNR from the aligner's silence, clipping, peak): request `{"speech":[[a,b]],"noise":[[a,b]]}`.
///
/// # Safety
/// As `vl_analyze`.
#[no_mangle]
pub unsafe extern "C" fn vl_quality(
    pcm: *const f32,
    n: usize,
    sample_rate: u32,
    req: *const u8,
    req_len: usize,
) -> *mut u8 {
    let req = std::str::from_utf8(std::slice::from_raw_parts(req, req_len)).unwrap_or("{}");
    pack(crate::checks::quality_json(
        std::slice::from_raw_parts(pcm, n),
        sample_rate,
        req,
    ))
}

/// Resample to `to` Hz with the crate's polyphase resampler; the result is `[u32 LE sample count][f32 LE samples]`
/// (free with `vl_free_result`'s sibling `vl_free_samples`, or read and call `vl_free_result` with the same layout:
/// the length prefix there counts bytes, so use `vl_free_result` only for JSON results).
///
/// # Safety
/// As `vl_analyze`.
#[no_mangle]
pub unsafe extern "C" fn vl_resample(pcm: *const f32, n: usize, from: u32, to: u32) -> *mut u8 {
    let x: Vec<f64> = std::slice::from_raw_parts(pcm, n).iter().map(|&v| v as f64).collect();
    let y = crate::resample::resample_to(&x, from, to);
    let mut buf = Vec::with_capacity(4 + 4 * y.len());
    buf.extend_from_slice(&(4 * y.len() as u32).to_le_bytes()); // byte count, as the JSON results: vl_free_result frees it
    for v in y {
        buf.extend_from_slice(&(v as f32).to_le_bytes());
    }
    Box::into_raw(buf.into_boxed_slice()) as *mut u8
}

/// The F0 track of the recording (the one `vl_analyze` summarises): `[u32 LE byte count][f32 LE per 10 ms frame]`,
/// 0 = unvoiced. Free with `vl_free_result`. Lets the app compute an interval for the median by resampling.
///
/// # Safety
/// As `vl_analyze`.
#[no_mangle]
pub unsafe extern "C" fn vl_f0_track(pcm: *const f32, n: usize, sample_rate: u32) -> *mut u8 {
    let x: Vec<f64> = std::slice::from_raw_parts(pcm, n).iter().map(|&v| v as f64).collect();
    let t = crate::f0::track_f0(&x, sample_rate);
    let mut buf = Vec::with_capacity(4 + 4 * t.f0.len());
    buf.extend_from_slice(&(4 * t.f0.len() as u32).to_le_bytes());
    for v in t.f0 {
        buf.extend_from_slice(&(v as f32).to_le_bytes());
    }
    Box::into_raw(buf.into_boxed_slice()) as *mut u8
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn f0_track_median_matches_the_analysis_summary() {
        let fs = 16000u32;
        let x: Vec<f32> = (0..fs as usize * 2)
            .map(|i| {
                let t = i as f64 / fs as f64;
                (0..10)
                    .map(|k| (2.0 * std::f64::consts::PI * 180.0 * (k + 1) as f64 * t).sin() / (k + 1) as f64)
                    .sum::<f64>() as f32
                    * 0.1
            })
            .collect();
        let r = unsafe { vl_f0_track(x.as_ptr(), x.len(), fs) };
        let n = u32::from_le_bytes(unsafe { [*r, *r.add(1), *r.add(2), *r.add(3)] }) as usize / 4;
        let v: Vec<f32> = (0..n)
            .map(|i| {
                f32::from_le_bytes(unsafe {
                    [
                        *r.add(4 + 4 * i),
                        *r.add(5 + 4 * i),
                        *r.add(6 + 4 * i),
                        *r.add(7 + 4 * i),
                    ]
                })
            })
            .collect();
        unsafe { vl_free_result(r) };
        let mut voiced: Vec<f64> = v.iter().filter(|f| **f > 0.0).map(|f| *f as f64).collect();
        voiced.sort_by(|a, b| a.partial_cmp(b).unwrap());
        let med = voiced[voiced.len() / 2];
        let a = crate::analysis::analyze_json(&x, fs, "{\"cpps\":false,\"bootstrap\":0}");
        let j = crate::json::parse(&a).unwrap();
        let m = j
            .get("f0")
            .and_then(|f| f.get("median_hz"))
            .and_then(crate::json::Value::as_f64)
            .unwrap();
        assert!((med - m).abs() < 1.0, "{med} vs {m}");
        assert!((m - 180.0).abs() < 3.0, "{m}");
    }
}
