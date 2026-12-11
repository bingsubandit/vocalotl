//! Log-mel front-end (mirrored exactly by train/feats.py).
//! 16 kHz, 25 ms periodic Hann (400 samples), hop 10 ms, no centring (frame t covers [160 t, 160 t + 400)),
//! 512-point FFT, power spectrum, 40 HTK mel bands 60-7600 Hz (triangular, unnormalised), natural log of (power + 1e-6).
//! Then (as Whisper does) the dynamic range is limited: values are clamped to at least `range` nats below the
//! 99.9th percentile of all values of the recording, so dead bands (band-limited phones, codec holes) become constant.
//! Finally each band's mean over the recording is removed (gain and channel invariance) and the result is divided by one
//! global `scale` that was fitted on the training features (a single number stored in the model file).
//! Frame t is centred at 10 ms * t + 12.5 ms.
use std::f32::consts::PI;

pub const NMEL: usize = 40;
pub const NFFT: usize = 512;
pub const WIN: usize = 400;
pub const HOP: usize = 160;
const PCTL: f64 = 0.999;

pub struct FrontEnd {
    fb: Vec<f32>,
    hann: Vec<f32>,
    twid: Vec<(f32, f32)>,
}

pub fn n_frames(n_samples: usize) -> usize {
    if n_samples < WIN {
        0
    } else {
        1 + (n_samples - WIN) / HOP
    }
}

fn mel_fb() -> Vec<f32> {
    let mel = |f: f64| 2595.0 * (1.0 + f / 700.0).log10();
    let inv = |m: f64| 700.0 * (10f64.powf(m / 2595.0) - 1.0);
    let (lo, hi) = (mel(60.0), mel(7600.0));
    let pts: Vec<f64> = (0..NMEL + 2).map(|i| inv(lo + (hi - lo) * i as f64 / (NMEL + 1) as f64)).collect();
    let nb = NFFT / 2 + 1;
    let mut fb = vec![0f32; NMEL * nb];
    for i in 0..NMEL {
        let (l, c, r) = (pts[i], pts[i + 1], pts[i + 2]);
        for j in 0..nb {
            let f = j as f64 * 16000.0 / NFFT as f64;
            let v = ((f - l) / (c - l)).min((r - f) / (r - c)).max(0.0);
            fb[i * nb + j] = v as f32;
        }
    }
    fb
}

fn fft(re: &mut [f32], im: &mut [f32], tw: &[(f32, f32)]) {
    let n = re.len();
    let mut j = 0;
    for i in 1..n {
        let mut bit = n >> 1;
        while j & bit != 0 {
            j ^= bit;
            bit >>= 1;
        }
        j ^= bit;
        if i < j {
            re.swap(i, j);
            im.swap(i, j);
        }
    }
    let mut len = 2;
    while len <= n {
        let step = n / len;
        for s in (0..n).step_by(len) {
            for k in 0..len / 2 {
                let (c, sn) = tw[k * step];
                let (a, b) = (s + k, s + k + len / 2);
                let (tr, ti) = (re[b] * c - im[b] * sn, re[b] * sn + im[b] * c);
                re[b] = re[a] - tr;
                im[b] = im[a] - ti;
                re[a] += tr;
                im[a] += ti;
            }
        }
        len <<= 1;
    }
}

impl Default for FrontEnd {
    fn default() -> Self {
        Self::new()
    }
}

impl FrontEnd {
    pub fn new() -> Self {
        let hann = (0..WIN).map(|i| 0.5 - 0.5 * (2.0 * PI * i as f32 / WIN as f32).cos()).collect();
        let twid = (0..NFFT / 2)
            .map(|i| {
                let a = -2.0 * PI * i as f32 / NFFT as f32;
                (a.cos(), a.sin())
            })
            .collect();
        FrontEnd { fb: mel_fb(), hann, twid }
    }

    /// Raw log-mel (T x NMEL), no normalisation.
    pub fn raw_logmel(&self, x: &[f32]) -> Vec<f32> {
        let t = n_frames(x.len());
        let nb = NFFT / 2 + 1;
        let mut feat = vec![0f32; t * NMEL];
        let (mut re, mut im) = (vec![0f32; NFFT], vec![0f32; NFFT]);
        for ti in 0..t {
            re.iter_mut().for_each(|v| *v = 0.0);
            im.iter_mut().for_each(|v| *v = 0.0);
            for i in 0..WIN {
                re[i] = x[ti * HOP + i] * self.hann[i];
            }
            fft(&mut re, &mut im, &self.twid);
            for b in 0..NMEL {
                let f = &self.fb[b * nb..(b + 1) * nb];
                let mut s = 0f32;
                for j in 0..nb {
                    s += f[j] * (re[j] * re[j] + im[j] * im[j]);
                }
                feat[ti * NMEL + b] = (s + 1e-6).ln();
            }
        }
        feat
    }

    /// Normalised features (T x NMEL): range clamp, per-band mean removal, global scale.
    pub fn features(&self, x: &[f32], range: f32, scale: f32) -> Vec<f32> {
        let mut feat = self.raw_logmel(x);
        let t = feat.len() / NMEL;
        if t == 0 {
            return feat;
        }
        let mut sorted = feat.clone();
        let k = ((sorted.len() - 1) as f64 * PCTL).floor() as usize;
        let (_, kth, _) = sorted.select_nth_unstable_by(k, |a, b| a.partial_cmp(b).unwrap());
        let floor = *kth - range;
        for v in feat.iter_mut() {
            if *v < floor {
                *v = floor;
            }
        }
        for b in 0..NMEL {
            let mut mu = 0f64;
            for ti in 0..t {
                mu += feat[ti * NMEL + b] as f64;
            }
            mu /= t as f64;
            for ti in 0..t {
                feat[ti * NMEL + b] = (feat[ti * NMEL + b] - mu as f32) / scale;
            }
        }
        feat
    }
}
