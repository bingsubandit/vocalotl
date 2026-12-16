//! Dilated residual CNN phone classifier (int8 weights, f32 maths) and the model file format.
//!
//! File `align.bin` (little endian):
//!   i32 magic 0x434e4e32 ("CNN2"), i32 n_layers, n_layers x (cout, cin, k, dilation, kind) as i32,
//!   i32 n_classes, f32 range (nats), f32 scale, n_classes x f32 log prior,
//!   per layer: cout x f32 scale, cout x f32 bias, then int8 weights laid out (K, Cin, Cout).
//! Layer kinds: 0 = conv + ReLU, 1 = residual (h = h + ReLU(conv h)), 2 = linear output (log-softmax follows).
use crate::features::{FrontEnd, NMEL};

pub const MAGIC: i32 = 0x434e4e32;

pub struct Layer {
    pub cout: usize,
    pub cin: usize,
    pub k: usize,
    pub dil: usize,
    pub kind: i32,
    pub bias: Vec<f32>,
    pub w: Vec<f32>, // (K, Cin, Cout), dequantised once at load
}

pub struct Model {
    pub layers: Vec<Layer>,
    pub ncls: usize,
    pub range: f32,
    pub scale: f32,
    pub log_prior: Vec<f32>,
    pub fe: FrontEnd,
}

fn rd_i(b: &[u8], o: usize) -> Result<i32, String> {
    b.get(o..o + 4).map(|s| i32::from_le_bytes([s[0], s[1], s[2], s[3]])).ok_or_else(|| "model file truncated".to_string())
}
fn rd_f(b: &[u8], o: usize) -> Result<f32, String> {
    b.get(o..o + 4).map(|s| f32::from_le_bytes([s[0], s[1], s[2], s[3]])).ok_or_else(|| "model file truncated".to_string())
}

impl Model {
    pub fn load(b: &[u8]) -> Result<Model, String> {
        if rd_i(b, 0)? != MAGIC {
            return Err("bad magic".into());
        }
        let n = rd_i(b, 4)? as usize;
        if n == 0 || n > 64 {
            return Err("bad layer count".into());
        }
        let mut dims = vec![];
        let mut o = 8;
        for _ in 0..n {
            let g = |i: usize| rd_i(b, o + 4 * i).map(|v| v as usize);
            dims.push((g(0)?, g(1)?, g(2)?, g(3)?, rd_i(b, o + 16)?));
            o += 20;
        }
        let ncls = rd_i(b, o)? as usize;
        let range = rd_f(b, o + 4)?;
        let scale = rd_f(b, o + 8)?;
        o += 12;
        let mut log_prior = Vec::with_capacity(ncls);
        for i in 0..ncls {
            log_prior.push(rd_f(b, o + 4 * i)?);
        }
        o += 4 * ncls;
        let mut layers = vec![];
        for &(cout, cin, k, dil, kind) in &dims {
            let sc: Vec<f32> = (0..cout).map(|i| rd_f(b, o + 4 * i)).collect::<Result<_, _>>()?;
            o += 4 * cout;
            let bias: Vec<f32> = (0..cout).map(|i| rd_f(b, o + 4 * i)).collect::<Result<_, _>>()?;
            o += 4 * cout;
            let nw = k * cin * cout;
            let raw = b.get(o..o + nw).ok_or("model file truncated")?;
            let w: Vec<f32> = raw.iter().enumerate().map(|(i, &q)| (q as i8) as f32 * sc[i % cout]).collect();
            o += nw;
            layers.push(Layer { cout, cin, k, dil, kind, bias, w });
        }
        if layers[0].cin != NMEL || layers[n - 1].cout != ncls {
            return Err("model dimensions do not match the front-end".into());
        }
        Ok(Model { layers, ncls, range, scale, log_prior, fe: FrontEnd::new() })
    }

    /// Convolution, same padding, dilation d, optional ReLU and residual add. x, y: (T, C) row-major.
    /// For each frame the non-zero inputs of the kernel window are listed once (in tap, then channel order); each tile of output channels
    /// then runs through that list with its accumulators in registers. Every output channel still adds the same products to the bias in the
    /// same order (taps ascending, channels ascending, zeros skipped), so the result is the same as the plain loop nest.
    fn conv(l: &Layer, x: &[f32], t: usize, relu: bool, resid: Option<&[f32]>, y: &mut [f32]) {
        let pad = (l.dil * (l.k - 1) / 2) as isize;
        let mut nz: Vec<(usize, f32)> = Vec::with_capacity(l.k * l.cin);
        for ti in 0..t {
            nz.clear();
            for kk in 0..l.k {
                let src = ti as isize + (kk * l.dil) as isize - pad;
                if src < 0 || src >= t as isize {
                    continue;
                }
                let xs = &x[src as usize * l.cin..(src as usize + 1) * l.cin];
                for (ci, &xv) in xs.iter().enumerate() {
                    if xv == 0.0 {
                        continue;
                    }
                    nz.push(((kk * l.cin + ci) * l.cout, xv));
                }
            }
            let row = &mut y[ti * l.cout..(ti + 1) * l.cout];
            let mut co0 = 0;
            while co0 < l.cout {
                let left = l.cout - co0;
                if left >= 32 {
                    Self::tile::<32>(l, &nz, co0, row);
                    co0 += 32;
                } else if left >= 8 {
                    Self::tile::<8>(l, &nz, co0, row);
                    co0 += 8;
                } else {
                    Self::tile::<1>(l, &nz, co0, row);
                    co0 += 1;
                }
            }
            if relu {
                for v in row.iter_mut() {
                    if *v < 0.0 {
                        *v = 0.0;
                    }
                }
            }
            if let Some(r) = resid {
                for co in 0..l.cout {
                    row[co] += r[ti * l.cout + co];
                }
            }
        }
    }

    #[inline(always)]
    fn tile<const B: usize>(l: &Layer, nz: &[(usize, f32)], co0: usize, row: &mut [f32]) {
        let mut acc = [0f32; B];
        acc.copy_from_slice(&l.bias[co0..co0 + B]);
        for &(off, xv) in nz {
            let w = &l.w[off + co0..off + co0 + B];
            for j in 0..B {
                acc[j] += xv * w[j];
            }
        }
        row[co0..co0 + B].copy_from_slice(&acc);
    }

    /// Features (T x NMEL) -> log posteriors (T x ncls).
    pub fn forward(&self, feat: &[f32]) -> Vec<f32> {
        let t = feat.len() / NMEL;
        let w = self.layers[0].cout;
        let mut h = vec![0f32; t * w];
        let mut tmp = vec![0f32; t * w];
        let mut out = vec![0f32; t * self.ncls];
        let mut first = true;
        for l in &self.layers {
            match l.kind {
                0 => {
                    if first {
                        Self::conv(l, feat, t, true, None, &mut h);
                    } else {
                        Self::conv(l, &h, t, true, None, &mut tmp);
                        std::mem::swap(&mut h, &mut tmp);
                    }
                }
                1 => {
                    Self::conv(l, &h, t, true, Some(&h), &mut tmp);
                    std::mem::swap(&mut h, &mut tmp);
                }
                _ => Self::conv(l, &h, t, false, None, &mut out),
            }
            first = false;
        }
        for ti in 0..t {
            let r = &mut out[ti * self.ncls..(ti + 1) * self.ncls];
            let mx = r.iter().cloned().fold(f32::MIN, f32::max);
            let s: f32 = r.iter().map(|v| (v - mx).exp()).sum();
            let ls = s.ln() + mx;
            for v in r.iter_mut() {
                *v -= ls;
            }
        }
        out
    }

    /// Audio (16 kHz mono) -> (T, log posteriors T x ncls).
    pub fn posteriors(&self, audio: &[f32]) -> (usize, Vec<f32>) {
        let feat = self.fe.features(audio, self.range, self.scale);
        let t = feat.len() / NMEL;
        if t == 0 {
            return (0, vec![]);
        }
        (t, self.forward(&feat))
    }
}
