//! Small radix-2 FFT (no dependencies).

pub struct Fft {
    n: usize,
    cos: Vec<f64>,
    sin: Vec<f64>,
    rev: Vec<usize>,
}

impl Fft {
    pub fn new(n: usize) -> Fft {
        assert!(n.is_power_of_two());
        let bits = n.trailing_zeros();
        let rev = (0..n)
            .map(|i| {
                if bits == 0 {
                    0
                } else {
                    i.reverse_bits() >> (usize::BITS - bits)
                }
            })
            .collect();
        let cos = (0..n / 2)
            .map(|k| (2.0 * std::f64::consts::PI * k as f64 / n as f64).cos())
            .collect();
        let sin = (0..n / 2)
            .map(|k| -(2.0 * std::f64::consts::PI * k as f64 / n as f64).sin())
            .collect();
        Fft { n, cos, sin, rev }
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
        for i in 0..n {
            let j = self.rev[i];
            if j > i {
                re.swap(i, j);
                im.swap(i, j);
            }
        }
        let mut len = 2;
        while len <= n {
            let step = n / len;
            let h = len / 2;
            for s in (0..n).step_by(len) {
                for k in 0..h {
                    let (wr, wi) = (self.cos[k * step], self.sin[k * step]);
                    let (a, b) = (s + k, s + k + h);
                    let tr = re[b] * wr - im[b] * wi;
                    let ti = re[b] * wi + im[b] * wr;
                    re[b] = re[a] - tr;
                    im[b] = im[a] - ti;
                    re[a] += tr;
                    im[a] += ti;
                }
            }
            len <<= 1;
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
