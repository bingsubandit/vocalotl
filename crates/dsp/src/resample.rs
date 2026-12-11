//! Rational polyphase resampler that reproduces `scipy.signal.resample_poly` (Kaiser beta 5, 10 zero crossings).

fn gcd(a: u64, b: u64) -> u64 {
    if b == 0 {
        a
    } else {
        gcd(b, a % b)
    }
}

/// Modified Bessel function I0 (series).
fn i0(x: f64) -> f64 {
    let mut sum = 1.0;
    let mut term = 1.0;
    let q = x * x / 4.0;
    for k in 1..200 {
        term *= q / (k as f64 * k as f64);
        sum += term;
        if term < 1e-17 * sum {
            break;
        }
    }
    sum
}

/// `scipy.signal.firwin(n, 1/max_rate, window=('kaiser', 5.0))`, DC gain 1.
fn firwin_kaiser(n: usize, cutoff: f64, beta: f64) -> Vec<f64> {
    let alpha = 0.5 * (n as f64 - 1.0);
    let mut h = vec![0.0; n];
    let i0b = i0(beta);
    for (i, hv) in h.iter_mut().enumerate() {
        let m = i as f64 - alpha;
        let arg = std::f64::consts::PI * cutoff * m;
        let sinc = if arg == 0.0 { 1.0 } else { arg.sin() / arg };
        let r = if alpha == 0.0 { 0.0 } else { m / alpha };
        let win = i0(beta * (1.0 - r * r).max(0.0).sqrt()) / i0b;
        *hv = cutoff * sinc * win;
    }
    let s: f64 = h.iter().sum();
    for v in &mut h {
        *v /= s;
    }
    h
}

/// Resample `x` by `up/down` (zero-phase, zero padded edges, output length ceil(n*up/down)).
pub fn resample_poly(x: &[f64], up: usize, down: usize) -> Vec<f64> {
    if up == down {
        return x.to_vec();
    }
    let half = 10 * up.max(down);
    let mut h = firwin_kaiser(2 * half + 1, 1.0 / up.max(down) as f64, 5.0);
    for v in &mut h {
        *v *= up as f64;
    }
    let n = x.len();
    let n_out = (n * up).div_ceil(down);
    let mut y = vec![0.0; n_out];
    for (m, ym) in y.iter_mut().enumerate() {
        let center = m * down + half; // index in the upsampled, full convolution
        let k0 = center % up;
        let mut acc = 0.0;
        let mut k = k0;
        while k < h.len() {
            let j = center - k;
            let idx = j / up;
            if j > center {
                break;
            }
            if idx < n {
                acc += h[k] * x[idx];
            }
            k += up;
        }
        *ym = acc;
    }
    y
}

/// Resample from `fs_in` to `fs_out` (both integer Hz).
pub fn resample_to(x: &[f64], fs_in: u32, fs_out: u32) -> Vec<f64> {
    let g = gcd(fs_in as u64, fs_out as u64) as usize;
    resample_poly(x, fs_out as usize / g, fs_in as usize / g)
}
