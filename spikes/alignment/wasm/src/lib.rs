//! Small forced-alignment engine for the browser: log-mel front-end, dilated CNN phone classifier
//! (int8 weights, f32 maths) and an HMM Viterbi over the known phone sequence. No dependencies.
//! Exports (all raw C ABI, called from web/align_wasm.js): alloc, dealloc, load_model, n_classes,
//! n_frames, posteriors, viterbi. Mirrors scripts/feats.py and scripts/hmm_lib.py.
use std::f32::consts::PI;

const NMEL: usize = 40;
const NFFT: usize = 512;
const WIN: usize = 400;
const HOP: usize = 160;

struct Layer { cout: usize, cin: usize, k: usize, scale: Vec<f32>, bias: Vec<f32>, w: Vec<f32> } // w: (K, Cin, Cout)
struct Model { layers: Vec<Layer>, ncls: usize, fb: Vec<f32>, hann: Vec<f32>, twid: Vec<(f32, f32)> }
static mut MODEL: Option<Model> = None;

#[no_mangle] pub extern "C" fn alloc(n: usize) -> *mut u8 { let mut v = Vec::<u8>::with_capacity(n); let p = v.as_mut_ptr(); std::mem::forget(v); p }
#[no_mangle] pub unsafe extern "C" fn dealloc(p: *mut u8, n: usize) { drop(Vec::from_raw_parts(p, 0, n)); }

fn mel_fb() -> Vec<f32> {
    let mel = |f: f64| 2595.0 * (1.0 + f / 700.0).log10();
    let inv = |m: f64| 700.0 * (10f64.powf(m / 2595.0) - 1.0);
    let (lo, hi) = (mel(60.0), mel(7600.0));
    let pts: Vec<f64> = (0..NMEL + 2).map(|i| inv(lo + (hi - lo) * i as f64 / (NMEL + 1) as f64)).collect();
    let nb = NFFT / 2 + 1; let mut fb = vec![0f32; NMEL * nb];
    for i in 0..NMEL { let (l, c, r) = (pts[i], pts[i + 1], pts[i + 2]);
        for j in 0..nb { let f = j as f64 * 16000.0 / NFFT as f64;
            let v = ((f - l) / (c - l)).min((r - f) / (r - c)).max(0.0); fb[i * nb + j] = v as f32; } }
    fb
}

#[no_mangle] pub unsafe extern "C" fn load_model(p: *const u8, len: usize) -> i32 {
    let b = std::slice::from_raw_parts(p, len);
    let rd = |o: usize| i32::from_le_bytes([b[o], b[o + 1], b[o + 2], b[o + 3]]);
    if rd(0) != 0x434e4e31 { return -1; }
    let n = rd(4) as usize; let mut dims = vec![]; let mut o = 8;
    for _ in 0..n { dims.push((rd(o) as usize, rd(o + 4) as usize, rd(o + 8) as usize)); o += 12; }
    let ncls = rd(o) as usize; o += 4;
    let mut layers = vec![];
    for &(cout, cin, k) in &dims {
        let f = |o: usize| f32::from_le_bytes([b[o], b[o + 1], b[o + 2], b[o + 3]]);
        let scale: Vec<f32> = (0..cout).map(|i| f(o + 4 * i)).collect(); o += 4 * cout;
        let bias: Vec<f32> = (0..cout).map(|i| f(o + 4 * i)).collect(); o += 4 * cout;
        let nw = k * cin * cout;
        let mut w = vec![0f32; nw];
        for i in 0..nw { w[i] = (b[o + i] as i8) as f32 * scale[i % cout]; } o += nw;   // dequantise once
        layers.push(Layer { cout, cin, k, scale, bias, w });
    }
    let hann: Vec<f32> = (0..WIN).map(|i| 0.5 - 0.5 * (2.0 * PI * i as f32 / WIN as f32).cos()).collect();
    let twid: Vec<(f32, f32)> = (0..NFFT / 2).map(|i| { let a = -2.0 * PI * i as f32 / NFFT as f32; (a.cos(), a.sin()) }).collect();
    MODEL = Some(Model { layers, ncls, fb: mel_fb(), hann, twid });
    ncls as i32
}
#[no_mangle] pub unsafe extern "C" fn n_classes() -> i32 { MODEL.as_ref().map_or(0, |m| m.ncls as i32) }
#[no_mangle] pub extern "C" fn n_frames(n_samples: usize) -> usize { if n_samples < WIN { 0 } else { 1 + (n_samples - WIN) / HOP } }

fn fft(re: &mut [f32], im: &mut [f32], tw: &[(f32, f32)]) {      // in-place radix-2, length NFFT
    let n = re.len(); let mut j = 0;
    for i in 1..n { let mut bit = n >> 1; while j & bit != 0 { j ^= bit; bit >>= 1; } j ^= bit; if i < j { re.swap(i, j); im.swap(i, j); } }
    let mut len = 2;
    while len <= n { let step = n / len;
        for s in (0..n).step_by(len) { for k in 0..len / 2 { let (c, sn) = tw[k * step];
            let (a, b) = (s + k, s + k + len / 2);
            let (tr, ti) = (re[b] * c - im[b] * sn, re[b] * sn + im[b] * c);
            re[b] = re[a] - tr; im[b] = im[a] - ti; re[a] += tr; im[a] += ti; } }
        len <<= 1; }
}

/// Convolution, same padding, dilation d, optional ReLU and residual add. x,y: (T, C) row-major. Inner loop over Cout vectorises to simd128.
fn conv(l: &Layer, x: &[f32], t: usize, d: usize, relu: bool, resid: Option<&[f32]>, y: &mut [f32]) {
    let pad = (d * (l.k - 1) / 2) as isize;
    for ti in 0..t {
        let row = &mut y[ti * l.cout..(ti + 1) * l.cout];
        row.copy_from_slice(&l.bias);
        for kk in 0..l.k {
            let src = ti as isize + (kk * d) as isize - pad;
            if src < 0 || src >= t as isize { continue; }
            let xs = &x[src as usize * l.cin..(src as usize + 1) * l.cin];
            for ci in 0..l.cin { let xv = xs[ci]; if xv == 0.0 { continue; }
                let w = &l.w[(kk * l.cin + ci) * l.cout..(kk * l.cin + ci + 1) * l.cout];
                for co in 0..l.cout { row[co] += xv * w[co]; } }
        }
        if relu { for v in row.iter_mut() { if *v < 0.0 { *v = 0.0; } } }
        if let Some(r) = resid { for co in 0..l.cout { row[co] += r[ti * l.cout + co]; } }
    }
}

/// audio f32 (n samples) -> out (T x ncls) log posteriors. Returns T.
#[no_mangle] pub unsafe extern "C" fn posteriors(audio: *const f32, n: usize, out: *mut f32) -> usize {
    let m = MODEL.as_ref().unwrap(); let x = std::slice::from_raw_parts(audio, n);
    let t = n_frames(n); if t == 0 { return 0; }
    let nb = NFFT / 2 + 1; let mut feat = vec![0f32; t * NMEL];
    let (mut re, mut im) = (vec![0f32; NFFT], vec![0f32; NFFT]);
    for ti in 0..t {
        re.iter_mut().for_each(|v| *v = 0.0); im.iter_mut().for_each(|v| *v = 0.0);
        for i in 0..WIN { re[i] = x[ti * HOP + i] * m.hann[i]; }
        fft(&mut re, &mut im, &m.twid);
        for b in 0..NMEL { let mut s = 0f32; let f = &m.fb[b * nb..(b + 1) * nb];
            for j in 0..nb { s += f[j] * (re[j] * re[j] + im[j] * im[j]); }
            feat[ti * NMEL + b] = (s + 1e-6).ln(); }
    }
    for b in 0..NMEL {      // per-utterance mean / std normalisation
        let mut mu = 0f64; for ti in 0..t { mu += feat[ti * NMEL + b] as f64; } mu /= t as f64;
        let mut var = 0f64; for ti in 0..t { let d = feat[ti * NMEL + b] as f64 - mu; var += d * d; } var /= t as f64;
        let sd = (var.sqrt() + 1e-5) as f32;
        for ti in 0..t { feat[ti * NMEL + b] = (feat[ti * NMEL + b] - mu as f32) / sd; }
    }
    let w = m.layers[0].cout;
    let mut h = vec![0f32; t * w]; let mut tmp = vec![0f32; t * w];
    conv(&m.layers[0], &feat, t, 1, true, None, &mut h);
    for (i, d) in [1usize, 2, 4, 8].iter().enumerate() {
        conv(&m.layers[i + 1], &h, t, *d, true, Some(&h.clone()), &mut tmp); std::mem::swap(&mut h, &mut tmp);
    }
    let o = std::slice::from_raw_parts_mut(out, t * m.ncls);
    conv(&m.layers[5], &h, t, 1, false, None, o);
    for ti in 0..t { let r = &mut o[ti * m.ncls..(ti + 1) * m.ncls];
        let mx = r.iter().cloned().fold(f32::MIN, f32::max); let s: f32 = r.iter().map(|v| (v - mx).exp()).sum(); let ls = s.ln() + mx;
        for v in r.iter_mut() { *v -= ls; } }
    t
}

/// Viterbi over graph [G0] P1 [G1] ... PN [GN]. em (T x C) emission scores (log post - alpha log prior), labels (N class ids),
/// d = min frames per phone. node_out (T) gets 2k for gap k, 2k+1 for phone k.
#[no_mangle] pub unsafe extern "C" fn viterbi(em: *const f32, t: usize, c: usize, labels: *const u16, n: usize, d: usize, sil: usize, node_out: *mut i32) {
    let em = std::slice::from_raw_parts(em, t * c); let lab = std::slice::from_raw_parts(labels, n);
    let per = d + 1; let s = (n + 1) + n * d;            // state layout: for k in 0..=N: gap k, then (if k<N) d phone states
    let gap = |k: usize| k * per; let ph = |k: usize, j: usize| k * per + 1 + j;
    let mut cls = vec![sil; s]; let mut node = vec![0i32; s];
    for k in 0..=n { cls[gap(k)] = sil; node[gap(k)] = 2 * k as i32;
        if k < n { for j in 0..d { cls[ph(k, j)] = lab[k] as usize; node[ph(k, j)] = 2 * k as i32 + 1; } } }
    const NEG: f32 = -1e30;
    let mut dp = vec![NEG; s]; let mut nx = vec![NEG; s]; let mut bp = vec![0u32; t * s];
    dp[gap(0)] = em[sil]; dp[ph(0, 0)] = em[lab[0] as usize];
    for ti in 1..t {
        let e = &em[ti * c..(ti + 1) * c];
        for k in 0..=n {
            // gap k
            let g = gap(k); let mut best = dp[g]; let mut from = g;
            if k > 0 { let p = ph(k - 1, d - 1); if dp[p] > best { best = dp[p]; from = p; } }
            nx[g] = best + e[sil]; bp[ti * s + g] = from as u32;
            if k < n {
                for j in 0..d {
                    let q = ph(k, j); let (mut best, mut from) = (NEG, q);
                    if j == 0 { best = dp[g]; from = g; if k > 0 { let p = ph(k - 1, d - 1); if dp[p] > best { best = dp[p]; from = p; } } }
                    else { best = dp[q - 1]; from = q - 1; }
                    if j == d - 1 && dp[q] > best { best = dp[q]; from = q; }
                    nx[q] = best + e[lab[k] as usize]; bp[ti * s + q] = from as u32;
                }
            }
        }
        std::mem::swap(&mut dp, &mut nx);
    }
    let (a, b) = (gap(n), ph(n - 1, d - 1)); let mut cur = if dp[a] >= dp[b] { a } else { b };
    let out = std::slice::from_raw_parts_mut(node_out, t);
    for ti in (0..t).rev() { out[ti] = node[cur]; cur = bp[ti * s + cur] as usize; }
}
