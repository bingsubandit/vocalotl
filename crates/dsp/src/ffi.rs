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
