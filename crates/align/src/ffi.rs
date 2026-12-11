//! Raw C ABI for WebAssembly (single-threaded; state lives in statics). Called from web/align.js.
//! Typical call order: load_model, set_graph, posteriors, align, result_len / result_copy.
#![allow(static_mut_refs)]
use crate::{cnn::Model, decode};

static mut MODEL: Option<Model> = None;
static mut GRAPH: Option<decode::Compiled> = None;
static mut GRAPH_D: usize = 0;
static mut RESULT: Option<decode::Alignment> = None;
static mut LAST_WORK: usize = 0;

#[no_mangle]
pub extern "C" fn alloc(n: usize) -> *mut u8 {
    let mut v = Vec::<u8>::with_capacity(n.max(1));
    let p = v.as_mut_ptr();
    std::mem::forget(v);
    p
}
/// # Safety
/// `p` must come from `alloc(n)` with the same `n`.
#[no_mangle]
pub unsafe extern "C" fn dealloc(p: *mut u8, n: usize) {
    drop(Vec::from_raw_parts(p, 0, n.max(1)));
}

/// # Safety
/// `p..p+len` must be readable.
#[no_mangle]
pub unsafe extern "C" fn load_model(p: *const u8, len: usize) -> i32 {
    match Model::load(std::slice::from_raw_parts(p, len)) {
        Ok(m) => {
            let n = m.ncls as i32;
            MODEL = Some(m);
            n
        }
        Err(_) => -1,
    }
}
#[no_mangle]
pub unsafe extern "C" fn n_classes() -> i32 {
    MODEL.as_ref().map_or(0, |m| m.ncls as i32)
}
#[no_mangle]
pub extern "C" fn n_frames(n_samples: usize) -> usize {
    crate::features::n_frames(n_samples)
}
/// Copies the model's log prior (n_classes f32) to `out`.
#[no_mangle]
pub unsafe extern "C" fn log_prior(out: *mut f32) {
    let m = MODEL.as_ref().unwrap();
    std::slice::from_raw_parts_mut(out, m.ncls).copy_from_slice(&m.log_prior);
}

/// audio (n f32) -> out (T x n_classes log posteriors). Returns T.
#[no_mangle]
pub unsafe extern "C" fn posteriors(audio: *const f32, n: usize, out: *mut f32) -> usize {
    let m = MODEL.as_ref().unwrap();
    let (t, lp) = m.posteriors(std::slice::from_raw_parts(audio, n));
    std::slice::from_raw_parts_mut(out, lp.len()).copy_from_slice(&lp);
    t
}

/// Graph as u16 array: n_words, then per word n_variants, then per variant n_phones followed by class ids.
/// `d` = states per phone (min duration in frames, at least 2). Returns the number of HMM states, or -1.
#[no_mangle]
pub unsafe extern "C" fn set_graph(p: *const u16, len: usize, d: usize) -> i32 {
    let a = std::slice::from_raw_parts(p, len);
    let mut o = 1usize;
    let mut words: decode::Words = vec![];
    let nw = *a.first().unwrap_or(&0) as usize;
    for _ in 0..nw {
        let Some(&nv) = a.get(o) else { return -1 };
        o += 1;
        let mut vars = vec![];
        for _ in 0..nv {
            let Some(&n) = a.get(o) else { return -1 };
            o += 1;
            let Some(ph) = a.get(o..o + n as usize) else { return -1 };
            if n == 0 {
                return -1;
            }
            vars.push(ph.to_vec());
            o += n as usize;
        }
        words.push(vars);
    }
    if d < 2 {
        return -1;
    }
    let g = decode::compile(&words, d);
    let s = g.n_states() as i32;
    GRAPH = Some(g);
    GRAPH_D = d;
    s
}

/// params (8 f32): alpha, d, skip_pen, rep_pen, rep_back, garb_pen, garb_enter, garb_on. `d` must equal the set_graph d.
/// lp = T x n_classes log posteriors. Returns the number of segments, or -1.
#[no_mangle]
pub unsafe extern "C" fn align(lp: *const f32, t: usize, params: *const f32) -> i32 {
    let (Some(m), Some(g)) = (MODEL.as_ref(), GRAPH.as_ref()) else { return -1 };
    let q = std::slice::from_raw_parts(params, 8);
    if q[1] as usize != GRAPH_D || t == 0 {
        return -1;
    }
    let p = decode::Params { alpha: q[0], d: q[1] as usize, skip_pen: q[2], rep_pen: q[3], rep_back: q[4] as usize, garb_pen: q[5], garb_enter: q[6], garb_on: q[7] != 0.0 };
    let c = m.ncls;
    let r = decode::align(g, &p, std::slice::from_raw_parts(lp, t * c), t, c, &m.log_prior);
    LAST_WORK = g.working_bytes(t, decode::default_block(t));
    let n = r.segs.len() as i32;
    RESULT = Some(r);
    n
}

/// Bytes held by the last decode (checkpoints plus one block of backpointers).
#[no_mangle]
pub unsafe extern "C" fn last_decode_bytes() -> usize {
    LAST_WORK
}

/// kind 0: phone/silence/garbage segments, kind 1: word visits. Rows of 8 f32.
/// kind 0: [type (0 sil, 1 garbage, 2 phone), word, variant, phone, start_frame, end_frame, conf_post, conf_gop]
/// kind 1: [word, variant, n_phones, start_frame, end_frame, conf_mean, conf_min, 0]
#[no_mangle]
pub unsafe extern "C" fn result_len(kind: i32) -> usize {
    RESULT.as_ref().map_or(0, |r| if kind == 0 { r.segs.len() } else { r.visits.len() })
}
#[no_mangle]
pub unsafe extern "C" fn result_copy(kind: i32, out: *mut f32) {
    let r = RESULT.as_ref().unwrap();
    let o = std::slice::from_raw_parts_mut(out, 8 * result_len(kind));
    if kind == 0 {
        for (i, s) in r.segs.iter().enumerate() {
            o[8 * i..8 * i + 8].copy_from_slice(&[s.kind as f32, s.word as f32, s.var as f32, s.phone as f32, s.start as f32, s.end as f32, s.conf_post, s.conf_gop]);
        }
    } else {
        for (i, v) in r.visits.iter().enumerate() {
            o[8 * i..8 * i + 8].copy_from_slice(&[v.word as f32, v.var as f32, v.n_phones as f32, v.start as f32, v.end as f32, v.conf_mean, v.conf_min, 0.0]);
        }
    }
}
