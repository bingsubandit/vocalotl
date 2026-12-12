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
    pack(crate::checks::check_json(std::slice::from_raw_parts(pcm, n), sample_rate))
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
    pack(crate::checks::quality_json(std::slice::from_raw_parts(pcm, n), sample_rate, req))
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
