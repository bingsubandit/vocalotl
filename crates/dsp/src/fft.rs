//! Small radix-2 FFT (no dependencies).
//!
//! The butterflies are the textbook decimation-in-time ones with one twiddle table, written so that each stage runs over contiguous,
//! non-aliasing slices (the compiler vectorises it). Every output is computed with exactly the same floating-point operations in the same
//! order as the plain triple loop, so results do not depend on the layout or on the target features (Rust never fuses multiply-adds).

pub struct Fft {
    n: usize,
    /// Pairs `(i, j)`, `i < j`, of the bit-reversal permutation.
    swaps: Vec<(u32, u32)>,
    /// Stage `s` (half-length `h = 1 << s`): the twiddles `cos[k * n / 2h]`, `sin[k * n / 2h]`, `k < h`, contiguous.
    stages: Vec<(Vec<f64>, Vec<f64>)>,
}

impl Fft {
    pub fn new(n: usize) -> Fft {
        assert!(n.is_power_of_two());
        let bits = n.trailing_zeros();
        let swaps = (0..n)
            .filter_map(|i| {
                let j = if bits == 0 { 0 } else { i.reverse_bits() >> (usize::BITS - bits) };
                (j > i).then_some((i as u32, j as u32))
            })
            .collect();
        let cos: Vec<f64> = (0..n / 2)
            .map(|k| (2.0 * std::f64::consts::PI * k as f64 / n as f64).cos())
            .collect();
        let sin: Vec<f64> = (0..n / 2)
            .map(|k| -(2.0 * std::f64::consts::PI * k as f64 / n as f64).sin())
            .collect();
        let mut stages = Vec::new();
        let mut h = 1;
        while 2 * h <= n {
            let step = n / (2 * h);
            stages.push(((0..h).map(|k| cos[k * step]).collect(), (0..h).map(|k| sin[k * step]).collect()));
            h *= 2;
        }
        Fft { n, swaps, stages }
    }

    pub fn len(&self) -> usize {
        self.n
    }

    pub fn is_empty(&self) -> bool {
        self.n == 0
    }

    /// In-place forward transform (e^{-i...}).
    pub fn forward(&self, re: &mut [f64], im: &mut [f64]) {
        let n = self.n;
        let (re, im) = (&mut re[..n], &mut im[..n]);
        for &(i, j) in &self.swaps {
            re.swap(i as usize, j as usize);
            im.swap(i as usize, j as usize);
        }
        for (s, (twr, twi)) in self.stages.iter().enumerate() {
            let h = 1usize << s;
            if h == 1 {
                let (wr, wi) = (twr[0], twi[0]);
                for (r, i) in re.chunks_exact_mut(2).zip(im.chunks_exact_mut(2)) {
                    let tr = r[1] * wr - i[1] * wi;
                    let ti = r[1] * wi + i[1] * wr;
                    r[1] = r[0] - tr;
                    i[1] = i[0] - ti;
                    r[0] += tr;
                    i[0] += ti;
                }
                continue;
            }
            let (twr, twi) = (&twr[..h], &twi[..h]);
            for (r, i) in re.chunks_exact_mut(2 * h).zip(im.chunks_exact_mut(2 * h)) {
                let (ar, br) = r.split_at_mut(h);
                let (ai, bi) = i.split_at_mut(h);
                let (ar, br, ai, bi) = (&mut ar[..h], &mut br[..h], &mut ai[..h], &mut bi[..h]);
                for k in 0..h {
                    let (wr, wi) = (twr[k], twi[k]);
                    let tr = br[k] * wr - bi[k] * wi;
                    let ti = br[k] * wi + bi[k] * wr;
                    br[k] = ar[k] - tr;
                    bi[k] = ai[k] - ti;
                    ar[k] += tr;
                    ai[k] += ti;
                }
            }
        }
    }

    /// Power spectrum |X_k|^2, k = 0..=n/2, of a real signal zero-padded to n.
    pub fn power(&self, x: &[f64], out: &mut Vec<f64>) {
        let mut re = vec![0.0; self.n];
        let mut im = vec![0.0; self.n];
        let m = x.len().min(self.n);
        re[..m].copy_from_slice(&x[..m]);
        self.forward(&mut re, &mut im);
        out.clear();
        out.extend((0..=self.n / 2).map(|k| re[k] * re[k] + im[k] * im[k]));
    }
}
