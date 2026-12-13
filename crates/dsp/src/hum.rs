//! Mains hum: detection and line removal.
//!
//! **Detection.** Thomson's multitaper harmonic F-test (Thomson 1982, "Spectrum estimation and harmonic analysis",
//! Proc. IEEE 70, section XI; Percival and Walden 1993, section 10.11) on blocks of the recording that lie in pauses.
//! In a block of `N` samples with `K` Slepian (DPSS) tapers `w_k`, a sinusoid of complex amplitude `mu` at frequency `f` gives
//! `Y_k(f) = mu U_k + noise` with `U_k = sum_n w_k[n]`. The regression `mu = sum U_k Y_k / sum U_k^2` has the statistic
//! `F = (K - 1) |mu|^2 sum U_k^2 / sum |Y_k - mu U_k|^2`, F(2, 2K - 2) distributed when there is no line (the continuum is flat
//! across the `2W` band), so `P(F > x) = (1 + x / (K - 1))^-(K - 1)` exactly.
//!
//! The mains fundamental is searched in +-1 Hz around 50 Hz and around 60 Hz (the grid frequency is not exact), the four harmonics
//! `h f` are tested at the best frequency, and the p-values of all harmonics of all blocks of one family are combined by Fisher's
//! method (`-2 sum ln p` is chi-square with `2 m` degrees of freedom). The family with the smaller p-value wins, Bonferroni-corrected
//! for the two families, and a recording has hum when that is below `ALPHA`.
//!
//! **Removal.** Multitaper line removal (Mitra and Pesaran 1999, "Analysis of dynamic brain imaging data", Biophys. J. 76, appendix;
//! the method of Chronux `rmlinesc`): the significant lines of each pause block are estimated by the same regression and the
//! fitted sinusoids are subtracted, `2 Re(mu e^(i 2 pi h f t))`. The estimate of a block is extended in time into the speech next to it
//! (weight falling linearly to zero over `EXTRAP_S`) and blended with the neighbouring blocks, so that speech frames are cleaned too
//! although no line can be estimated while a voice is present.
//!
//! **Why this and not an adaptive notch** (Widrow et al. 1975, "Adaptive noise cancelling", Proc. IEEE 63): a notch is a filter, so it also
//! removes the voice harmonics that fall on the notch (100 and 120 Hz are common F0 harmonics of low voices; mains harmonics are at
//! 50, 100, 150, 200 or 60, 120, 180, 240 Hz), and an adaptive one needs seconds to converge and follows the voice. The line removal
//! subtracts only the stationary sinusoid that was measured in the pauses, takes the line frequency from the data, gives a p-value
//! (so the app can tell the user) and is cheap: the analysis runs at 1 kHz on pause blocks only, with `n_blocks * 33 * 4` evaluations
//! of `K x N` complex sums, and the subtraction is a phasor recurrence per block.

use crate::resample::resample_to;
use std::f64::consts::PI;

/// Rate at which the lines are analysed (Hz): the highest line is 4 x 60 Hz, far below its Nyquist frequency.
pub const FS_HUM: u32 = 1000;
/// Candidate mains fundamentals (Hz).
pub const MAINS_HZ: [f64; 2] = [50.0, 60.0];
/// Harmonics tested per family.
pub const HARMONICS: usize = 4;
/// Block length in samples at `FS_HUM` (0.5 s). With `NW = 3` the half bandwidth is `W = NW / T = 6 Hz`: the lines of one family are
/// 50 or 60 Hz apart and the 50 and 60 Hz families do not overlap (their harmonics are at least 10 Hz apart).
pub const BLOCK_N: usize = 500;
/// Time-bandwidth product and number of tapers: `K = 2 NW - 1` (Thomson 1982; Percival and Walden 1993, section 7.2).
pub const NW: f64 = 3.0;
pub const K: usize = 5;
/// False-alarm probability of the recording-level decision (the usual 1% of a finding shown to a user), spent on the two families.
pub const ALPHA: f64 = 0.01;
/// A line is subtracted in a block when its own F-test p-value is below this (the same 1%).
pub const ALPHA_LINE: f64 = 0.01;
/// Search range of the fundamental around the nominal one (Hz): grid frequency tolerance is far inside +-1 Hz.
const SEARCH_HZ: f64 = 1.0;
/// Frequency grid refinement: 11 points per stage (step / 5 each time), three stages: final step 0.008 Hz.
const STAGES: usize = 3;
/// How far a block's line estimate is extended into its neighbours (s). The final frequency step is 0.008 Hz, so the worst phase error
/// at the end of the extension is `2 pi * 0.008 / 2 * 2` = 0.05 rad and the block's own estimate noise sets the rest.
pub const EXTRAP_S: f64 = 2.0;
/// Pause blocks keep this distance from the pause edges (s): the aligner places boundaries to within 40 ms for about 90% of phones
/// (`crates/align/README.md`), and a block must not contain speech.
pub const EDGE_GUARD_S: f64 = 0.05;

// ---------------------------------------------------------------------------------------------------------------------
// Slepian tapers

fn sturm_count(d: &[f64], e: &[f64], x: f64) -> usize {
    // number of eigenvalues of the symmetric tridiagonal matrix below x
    let mut count = 0;
    let mut q = d[0] - x;
    if q < 0.0 {
        count += 1;
    }
    for i in 1..d.len() {
        let qq = if q == 0.0 { 1e-300 } else { q };
        q = d[i] - x - e[i - 1] * e[i - 1] / qq;
        if q < 0.0 {
            count += 1;
        }
    }
    count
}

/// Solve the tridiagonal system `(sub, diag, sup) y = b` by Gaussian elimination with partial pivoting (LAPACK `dgtsv`).
fn tridiag_solve(sub: &[f64], diag: &[f64], sup: &[f64], b: &mut [f64]) {
    let n = diag.len();
    let (mut dl, mut d, mut du) = (sub.to_vec(), diag.to_vec(), sup.to_vec());
    dl.push(0.0);
    du.push(0.0);
    let tiny = 1e-300;
    for i in 0..n - 1 {
        if d[i].abs() >= dl[i].abs() {
            if d[i] == 0.0 {
                d[i] = tiny;
            }
            let fact = dl[i] / d[i];
            d[i + 1] -= fact * du[i];
            b[i + 1] -= fact * b[i];
            dl[i] = 0.0;
        } else {
            let fact = d[i] / dl[i];
            d[i] = dl[i];
            let temp = d[i + 1];
            d[i + 1] = du[i] - fact * temp;
            if i + 1 < n - 1 {
                dl[i] = du[i + 1];
                du[i + 1] = -fact * dl[i];
            } else {
                dl[i] = 0.0;
            }
            du[i] = temp;
            let t = b[i];
            b[i] = b[i + 1];
            b[i + 1] = t - fact * b[i + 1];
        }
    }
    if d[n - 1] == 0.0 {
        d[n - 1] = tiny;
    }
    b[n - 1] /= d[n - 1];
    if n > 1 {
        b[n - 2] = (b[n - 2] - du[n - 2] * b[n - 1]) / d[n - 2];
    }
    for i in (0..n.saturating_sub(2)).rev() {
        b[i] = (b[i] - du[i] * b[i + 1] - dl[i] * b[i + 2]) / d[i];
    }
}

/// The first `k` discrete prolate spheroidal sequences of length `n` and time-bandwidth product `nw` (unit energy), by the
/// tridiagonal matrix that commutes with the concentration problem (Percival and Walden 1993, section 8.3): eigenvalues by Sturm
/// bisection, eigenvectors by inverse iteration.
pub fn dpss(n: usize, nw: f64, k: usize) -> Vec<Vec<f64>> {
    let w = nw / n as f64;
    let c = (2.0 * PI * w).cos();
    let d: Vec<f64> = (0..n)
        .map(|i| {
            let m = (n as f64 - 1.0) / 2.0 - i as f64;
            m * m * c
        })
        .collect();
    let e: Vec<f64> = (1..n).map(|i| i as f64 * (n - i) as f64 / 2.0).collect();
    let (mut glo, mut ghi) = (f64::INFINITY, f64::NEG_INFINITY);
    for i in 0..n {
        let r = if i > 0 { e[i - 1] } else { 0.0 } + if i + 1 < n { e[i] } else { 0.0 };
        glo = glo.min(d[i] - r);
        ghi = ghi.max(d[i] + r);
    }
    let mut out = Vec::with_capacity(k);
    for j in 0..k {
        let r = n - 1 - j; // the (j+1)-th largest is the r-th smallest (0-based)
        let (mut lo, mut hi) = (glo, ghi);
        for _ in 0..200 {
            let mid = 0.5 * (lo + hi);
            if sturm_count(&d, &e, mid) > r {
                hi = mid;
            } else {
                lo = mid;
            }
            if hi - lo <= 1e-14 * (1.0 + hi.abs()) {
                break;
            }
        }
        let lam = 0.5 * (lo + hi);
        let shift = lam + 1e-9 * (1.0 + lam.abs());
        let dd: Vec<f64> = d.iter().map(|v| v - shift).collect();
        // start vector: deterministic and not orthogonal to a smooth eigenvector
        let mut v: Vec<f64> = (0..n)
            .map(|i| ((i as f64 + 1.0) * (j as f64 + 1.0) * 0.37).sin() + 0.5)
            .collect();
        for _ in 0..4 {
            tridiag_solve(&e, &dd, &e, &mut v);
            let nrm = v.iter().map(|a| a * a).sum::<f64>().sqrt();
            for a in v.iter_mut() {
                *a /= nrm;
            }
        }
        // sign: even tapers positive sum, odd tapers rising in the first half
        let s: f64 = v.iter().sum();
        let flip = if j % 2 == 0 {
            s < 0.0
        } else {
            let slope: f64 = (0..n / 2).map(|i| (i as f64 - n as f64 / 4.0) * v[i]).sum();
            slope < 0.0
        };
        if flip {
            for a in v.iter_mut() {
                *a = -*a;
            }
        }
        out.push(v);
    }
    out
}

// ---------------------------------------------------------------------------------------------------------------------
// Harmonic F-test

struct Tapers {
    w: Vec<Vec<f64>>,
    u: Vec<f64>,
    uu: f64,
}

impl Tapers {
    fn new() -> Tapers {
        let w = dpss(BLOCK_N, NW, K);
        let u: Vec<f64> = w.iter().map(|t| t.iter().sum()).collect();
        let uu = u.iter().map(|a| a * a).sum();
        Tapers { w, u, uu }
    }
}

/// Regression of one block (already multiplied by each taper, `tw[k][n]`) at frequency `f` Hz, sampled at `FS_HUM`:
/// `(mu_re, mu_im, F)`.
fn line_fit(tw: &[Vec<f64>], tap: &Tapers, f: f64) -> (f64, f64, f64) {
    let om = 2.0 * PI * f / FS_HUM as f64;
    let (sn, cs) = om.sin_cos();
    let mut y = [(0.0f64, 0.0f64); K];
    for k in 0..K {
        let (mut re, mut im) = (0.0, 0.0);
        let (mut pr, mut pi) = (1.0f64, 0.0f64); // e^{-i om n}
        for &v in &tw[k] {
            re += v * pr;
            im += v * pi;
            let nr = pr * cs + pi * sn;
            let ni = pi * cs - pr * sn;
            pr = nr;
            pi = ni;
        }
        y[k] = (re, im);
    }
    let (mut mr, mut mi) = (0.0, 0.0);
    for k in 0..K {
        mr += tap.u[k] * y[k].0;
        mi += tap.u[k] * y[k].1;
    }
    mr /= tap.uu;
    mi /= tap.uu;
    let mut res = 0.0;
    for k in 0..K {
        let (a, b) = (y[k].0 - mr * tap.u[k], y[k].1 - mi * tap.u[k]);
        res += a * a + b * b;
    }
    let f_stat = if res > 1e-300 {
        (K as f64 - 1.0) * (mr * mr + mi * mi) * tap.uu / res
    } else {
        0.0
    };
    (mr, mi, f_stat)
}

/// P(F(2, 2K - 2) > x).
fn f_pvalue(f: f64) -> f64 {
    (1.0 + f / (K as f64 - 1.0)).powi(-(K as i32 - 1))
}

/// Survival function of a chi-square variable with `2 m` degrees of freedom, `P(X > x)`, in the log domain.
fn chi2_even_sf(x: f64, m: usize) -> f64 {
    if x <= 0.0 || m == 0 {
        return 1.0;
    }
    let h = x / 2.0;
    // sum_{j<m} h^j / j!  * e^-h
    let mut lt = -h; // ln of the j = 0 term
    let mut lmax = lt;
    let mut terms = vec![lt];
    for j in 1..m {
        lt += h.ln() - (j as f64).ln();
        terms.push(lt);
        lmax = lmax.max(lt);
    }
    let s: f64 = terms.iter().map(|t| (t - lmax).exp()).sum();
    (lmax + s.ln()).exp().min(1.0)
}

#[derive(Clone, Debug)]
pub struct BlockEst {
    /// Time of the block's first sample in the recording (s).
    pub start_s: f64,
    /// Fundamental (Hz) the harmonics were fitted at.
    pub f_hz: f64,
    /// The block is one of the non-overlapping set the combined test uses.
    pub indep: bool,
    /// Per harmonic h = 1..=HARMONICS: the complex amplitude (phase at the block's first sample) and its p-value.
    pub lines: [(f64, f64, f64); HARMONICS],
}

impl BlockEst {
    pub fn significant(&self, h: usize) -> bool {
        self.lines[h].2 < ALPHA_LINE
    }
}

fn fit_family(tw: &[Vec<f64>], tap: &Tapers, nominal: f64) -> BlockEst {
    let score = |fm: f64| -> f64 {
        (1..=HARMONICS)
            .map(|h| (1.0 + line_fit(tw, tap, h as f64 * fm).2 / (K as f64 - 1.0)).ln())
            .sum()
    };
    let mut centre = nominal;
    let mut step = SEARCH_HZ / 5.0;
    for _ in 0..STAGES {
        let mut best = (f64::NEG_INFINITY, centre);
        for i in -5..=5 {
            let fm = centre + i as f64 * step;
            let s = score(fm);
            if s > best.0 {
                best = (s, fm);
            }
        }
        centre = best.1;
        step /= 5.0;
    }
    // The p-values are taken at the nominal frequencies: a search over frequencies (4 times wider at the fourth harmonic) would take
    // several nearly independent looks at the continuum and make them too small. The grid frequency stays within a few tenths of a Hz
    // of nominal, well inside the half bandwidth W = 6 Hz, so the line is still seen there. The refined frequency is used for the
    // amplitude and phase that the removal subtracts.
    let mut lines = [(0.0, 0.0, 1.0); HARMONICS];
    for h in 0..HARMONICS {
        let (re, im, _) = line_fit(tw, tap, (h + 1) as f64 * centre);
        let (_, _, f) = line_fit(tw, tap, (h + 1) as f64 * nominal);
        lines[h] = (re, im, f_pvalue(f));
    }
    BlockEst {
        start_s: 0.0,
        f_hz: centre,
        indep: true,
        lines,
    }
}

#[derive(Clone, Debug)]
pub struct HumReport {
    /// 50 or 60 when mains hum was found.
    pub mains_hz: Option<f64>,
    /// Pause blocks the test ran on (0 = no pause long enough: the recording could not be checked).
    pub n_blocks: usize,
    /// Bonferroni-corrected p-value of the winning family (1 when no block).
    pub p_value: f64,
    /// Mean fitted fundamental over blocks with a significant line (Hz).
    pub freq_hz: f64,
    /// Power of the significant lines together, `sum 2 |mu|^2` averaged over blocks (dBFS rms), NaN if none.
    pub level_db: f64,
    /// Per harmonic, the mean over hit blocks of the line power `2 |mu|^2` in dBFS (rms of that line; NaN when the harmonic was never
    /// significant): the shape of the hum.
    pub line_db: [f64; HARMONICS],
    /// Blocks with at least one significant line.
    pub n_hit_blocks: usize,
    /// The block estimates of the winning family (used by `remove`).
    pub blocks: Vec<BlockEst>,
}

impl HumReport {
    /// No check done: no block tested, no hum.
    pub fn none() -> HumReport {
        HumReport {
            mains_hz: None,
            n_blocks: 0,
            p_value: 1.0,
            freq_hz: f64::NAN,
            level_db: f64::NAN,
            line_db: [f64::NAN; HARMONICS],
            n_hit_blocks: 0,
            blocks: vec![],
        }
    }

    pub fn found(&self) -> bool {
        self.mains_hz.is_some()
    }

    pub fn to_json(&self) -> String {
        use crate::json::num;
        format!(
            "{{\"found\":{},\"mains_hz\":{},\"n_blocks\":{},\"p_value\":{},\"freq_hz\":{},\"level_db\":{},\"line_db\":[{}],\"n_hit_blocks\":{}}}",
            self.found(),
            self.mains_hz.map_or("null".to_string(), num),
            self.n_blocks,
            num(self.p_value),
            num(self.freq_hz),
            num(self.level_db),
            self.line_db.iter().map(|v| num(*v)).collect::<Vec<_>>().join(","),
            self.n_hit_blocks
        )
    }
}

/// Sorted intervals with the ones that overlap or touch (within 1 ms) joined, so that consecutive silences count as one pause.
fn merge_touching(iv: &[(f64, f64)]) -> Vec<(f64, f64)> {
    let mut v: Vec<(f64, f64)> = iv.iter().cloned().filter(|(a, b)| b > a).collect();
    v.sort_by(|a, b| a.0.partial_cmp(&b.0).unwrap());
    let mut out: Vec<(f64, f64)> = vec![];
    for (a, b) in v {
        match out.last_mut() {
            Some(l) if a <= l.1 + 1e-3 => l.1 = l.1.max(b),
            _ => out.push((a, b)),
        }
    }
    out
}

/// One report for several recordings of one speaker (no blocks): the most common mains frequency among the recordings with hum,
/// the median of their levels, the smallest p-value, the block counts added up.
pub fn pool(reports: &[HumReport]) -> HumReport {
    let mut r = HumReport::none();
    r.n_blocks = reports.iter().map(|x| x.n_blocks).sum();
    r.n_hit_blocks = reports.iter().map(|x| x.n_hit_blocks).sum();
    r.p_value = reports.iter().filter(|x| x.n_blocks > 0).map(|x| x.p_value).fold(1.0, f64::min);
    let found: Vec<&HumReport> = reports.iter().filter(|x| x.found()).collect();
    if found.is_empty() {
        return r;
    }
    let n50 = found.iter().filter(|x| x.mains_hz == Some(50.0)).count();
    r.mains_hz = Some(if n50 * 2 > found.len() { 50.0 } else { 60.0 });
    let med = |mut v: Vec<f64>| -> f64 {
        v.retain(|x| x.is_finite());
        crate::scale::median(&mut v)
    };
    r.freq_hz = med(found.iter().map(|x| x.freq_hz).collect());
    r.level_db = med(found.iter().map(|x| x.level_db).collect());
    for h in 0..HARMONICS {
        r.line_db[h] = med(found.iter().map(|x| x.line_db[h]).collect());
    }
    r
}

/// Detect mains hum in the pauses (`pauses` = time intervals in seconds that contain no speech). Needs at least one block of
/// `BLOCK_N / FS_HUM` s inside a pause (after `EDGE_GUARD_S` at each end).
pub fn detect(x: &[f32], fs: u32, pauses: &[(f64, f64)]) -> HumReport {
    let none = HumReport::none();
    // Block starts at FS_HUM; blocks overlap by half, and only every other block (no overlap with the previous independent one) enters the
    // combined test, whose p-value assumes independent blocks. All blocks are used for the removal.
    let mut starts: Vec<(usize, bool)> = Vec::new();
    for (a, b) in merge_touching(pauses) {
        let (a, b) = (a + EDGE_GUARD_S, b - EDGE_GUARD_S);
        let mut i = (a * FS_HUM as f64).ceil().max(0.0) as usize;
        let end = (b * FS_HUM as f64).floor().max(0.0) as usize;
        let mut j = 0;
        while i + BLOCK_N <= end {
            starts.push((i, j % 2 == 0));
            i += BLOCK_N / 2;
            j += 1;
        }
    }
    if starts.is_empty() {
        return none;
    }
    let xd: Vec<f64> = if fs == FS_HUM {
        x.iter().map(|&v| v as f64).collect()
    } else {
        resample_to(&x.iter().map(|&v| v as f64).collect::<Vec<_>>(), fs, FS_HUM)
    };
    let tap = Tapers::new();
    let mut fams: [Vec<BlockEst>; 2] = [vec![], vec![]];
    let mut tw: Vec<Vec<f64>> = vec![vec![0.0; BLOCK_N]; K];
    let mut n_blocks = 0;
    for &(s, indep) in &starts {
        if s + BLOCK_N > xd.len() {
            continue;
        }
        let blk = &xd[s..s + BLOCK_N];
        let mean = blk.iter().sum::<f64>() / BLOCK_N as f64;
        let energy: f64 = blk.iter().map(|v| (v - mean) * (v - mean)).sum();
        if energy < 1e-16 * BLOCK_N as f64 {
            continue; // digital silence: no continuum to test against
        }
        for k in 0..K {
            for n in 0..BLOCK_N {
                tw[k][n] = tap.w[k][n] * (blk[n] - mean);
            }
        }
        n_blocks += 1;
        for (fi, &nom) in MAINS_HZ.iter().enumerate() {
            let mut est = fit_family(&tw, &tap, nom);
            est.start_s = s as f64 / FS_HUM as f64;
            est.indep = indep;
            fams[fi].push(est);
        }
    }
    if n_blocks == 0 {
        return none;
    }
    // Fisher combination of every harmonic p-value of every block of a family
    let fam_p: Vec<f64> = fams
        .iter()
        .map(|bl| {
            let ind: Vec<&BlockEst> = bl.iter().filter(|b| b.indep).collect();
            let sum_ln: f64 = ind
                .iter()
                .flat_map(|b| b.lines.iter())
                .map(|l| l.2.max(1e-300).ln())
                .sum();
            chi2_even_sf(-2.0 * sum_ln, ind.len() * HARMONICS)
        })
        .collect();
    let win = if fam_p[0] <= fam_p[1] { 0 } else { 1 };
    let p = (fam_p[win] * MAINS_HZ.len() as f64).min(1.0);
    let blocks = std::mem::take(&mut fams[win]);
    let hit: Vec<&BlockEst> = blocks.iter().filter(|b| (0..HARMONICS).any(|h| b.significant(h))).collect();
    let mut rep = HumReport {
        mains_hz: None,
        n_blocks,
        p_value: p,
        freq_hz: f64::NAN,
        level_db: f64::NAN,
        line_db: [f64::NAN; HARMONICS],
        n_hit_blocks: hit.len(),
        blocks: vec![],
    };
    if p < ALPHA && !hit.is_empty() {
        rep.mains_hz = Some(MAINS_HZ[win]);
        rep.freq_hz = hit.iter().map(|b| b.f_hz).sum::<f64>() / hit.len() as f64;
        let pw: f64 = hit
            .iter()
            .map(|b| {
                (0..HARMONICS)
                    .filter(|&h| b.significant(h))
                    .map(|h| 2.0 * (b.lines[h].0.powi(2) + b.lines[h].1.powi(2)))
                    .sum::<f64>()
            })
            .sum::<f64>()
            / hit.len() as f64;
        rep.level_db = 10.0 * pw.max(1e-30).log10();
        for h in 0..HARMONICS {
            let sig: Vec<f64> = hit
                .iter()
                .filter(|b| b.significant(h))
                .map(|b| 2.0 * (b.lines[h].0.powi(2) + b.lines[h].1.powi(2)))
                .collect();
            if !sig.is_empty() {
                // mean over the hit blocks (blocks where the harmonic is not significant count as zero power)
                rep.line_db[h] = 10.0 * (sig.iter().sum::<f64>() / hit.len() as f64).max(1e-30).log10();
            }
        }
        rep.blocks = blocks;
    }
    rep
}

/// The recording without the hum lines found by `detect` (a copy of `x` when none was found). `fs` is the rate of `x`.
pub fn remove(x: &[f32], fs: u32, rep: &HumReport) -> Vec<f32> {
    if !rep.found() {
        return x.to_vec();
    }
    let n = x.len();
    let mut acc = vec![0.0f64; n];
    let mut wsum = vec![0.0f64; n];
    let block_s = BLOCK_N as f64 / FS_HUM as f64;
    let fsf = fs as f64;
    for b in &rep.blocks {
        let sig: Vec<usize> = (0..HARMONICS).filter(|&h| b.significant(h)).collect();
        if sig.is_empty() {
            continue;
        }
        let (t0, t1) = (b.start_s, b.start_s + block_s);
        let lo = (((t0 - EXTRAP_S) * fsf).floor().max(0.0)) as usize;
        let hi = (((t1 + EXTRAP_S) * fsf).ceil().max(0.0) as usize).min(n);
        if lo >= hi {
            continue;
        }
        // phasors e^{i 2 pi h f (t - t0)} at sample `lo`, advanced by a rotation per sample
        let t_lo = lo as f64 / fsf;
        let mut ph: Vec<(f64, f64, f64, f64, f64, f64)> = sig
            .iter()
            .map(|&h| {
                let w = 2.0 * PI * (h + 1) as f64 * b.f_hz;
                let a = w * (t_lo - t0);
                let (re, im, _) = b.lines[h];
                // (cr, ci) = 2 mu, current phasor (pr, pi), rotation (rr, ri)
                (2.0 * re, 2.0 * im, a.cos(), a.sin(), (w / fsf).cos(), (w / fsf).sin())
            })
            .collect();
        for i in lo..hi {
            let t = i as f64 / fsf;
            let d = if t < t0 {
                t0 - t
            } else if t > t1 {
                t - t1
            } else {
                0.0
            };
            let wgt = (1.0 - d / EXTRAP_S).max(0.0);
            let mut v = 0.0;
            for p in ph.iter_mut() {
                v += p.0 * p.2 - p.1 * p.3; // Re(2 mu * phasor)
                let (nr, ni) = (p.2 * p.4 - p.3 * p.5, p.2 * p.5 + p.3 * p.4);
                p.2 = nr;
                p.3 = ni;
            }
            acc[i] += wgt * v;
            wsum[i] += wgt;
        }
    }
    x.iter()
        .enumerate()
        .map(|(i, &v)| (v as f64 - acc[i] / wsum[i].max(1.0)) as f32)
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Lcg(u64);
    impl Lcg {
        fn gauss(&mut self) -> f64 {
            let mut s = 0.0;
            for _ in 0..12 {
                self.0 = self
                    .0
                    .wrapping_mul(6364136223846793005)
                    .wrapping_add(1442695040888963407);
                s += (self.0 >> 11) as f64 / (1u64 << 53) as f64;
            }
            s - 6.0
        }
    }

    pub fn hum_signal(fs: u32, secs: f64, mains: f64, amps: [f64; 4], noise: f64, drift: f64) -> Vec<f32> {
        let mut g = Lcg(11);
        let n = (secs * fs as f64) as usize;
        (0..n)
            .map(|i| {
                let t = i as f64 / fs as f64;
                // slow frequency wander of +-drift Hz at 0.1 Hz: f(t) = mains + drift sin(2 pi 0.1 t), phase = 2 pi integral f
                let ph = 2.0 * PI * mains * t + drift * (1.0 - (2.0 * PI * 0.1 * t).cos()) / 0.1;
                let mut v = 0.0;
                for h in 0..4 {
                    v += amps[h] * ((h + 1) as f64 * ph + 0.7 * h as f64).sin();
                }
                (v + noise * g.gauss()) as f32
            })
            .collect()
    }

    #[test]
    fn dpss_are_orthonormal_and_concentrated() {
        let t = dpss(BLOCK_N, NW, K);
        for a in 0..K {
            for b in 0..K {
                let d: f64 = t[a].iter().zip(&t[b]).map(|(x, y)| x * y).sum();
                let want = if a == b { 1.0 } else { 0.0 };
                assert!((d - want).abs() < 1e-8, "<{a},{b}> = {d}");
            }
        }
        // Concentration: the fraction of the first taper's energy within |f| <= W is the eigenvalue, close to 1 for the
        // first K = 2 NW - 1 tapers. Measure it on a zero-padded DFT.
        let w = NW / BLOCK_N as f64;
        for (k, tk) in t.iter().enumerate() {
            let m = 4096;
            let (mut inband, mut total) = (0.0, 0.0);
            for j in 0..m / 2 {
                let f = j as f64 / m as f64;
                let (mut re, mut im) = (0.0, 0.0);
                for (n, v) in tk.iter().enumerate() {
                    re += v * (2.0 * PI * f * n as f64).cos();
                    im -= v * (2.0 * PI * f * n as f64).sin();
                }
                let p = re * re + im * im;
                total += p;
                if f <= w {
                    inband += p;
                }
            }
            assert!(inband / total > 0.94, "taper {k} concentration {}", inband / total);
        }
        assert!(t[0].iter().sum::<f64>() > 0.0);
    }

    #[test]
    fn f_test_pvalue_closed_form_matches_the_definition() {
        // P(F > x) for F(2, 8): integral check at a few points through the known form (1 + x/4)^-4
        assert!((f_pvalue(0.0) - 1.0).abs() < 1e-15);
        assert!((f_pvalue(4.0) - 0.0625).abs() < 1e-12);
        // chi-square with 2 dof: exp(-x/2)
        assert!((chi2_even_sf(3.0, 1) - (-1.5f64).exp()).abs() < 1e-12);
        assert!((chi2_even_sf(2.0 * 3.0, 3) - (-3.0f64).exp() * (1.0 + 3.0 + 4.5)).abs() < 1e-12);
    }

    #[test]
    fn finds_a_60_hz_family_in_silence_and_not_in_noise() {
        let fs = 16000;
        let hum = hum_signal(fs, 6.0, 60.0, [0.002, 0.003, 0.001, 0.0005], 0.0005, 0.0);
        let r = detect(&hum, fs, &[(0.0, 6.0)]);
        assert_eq!(r.mains_hz, Some(60.0), "{r:?}");
        assert!(r.p_value < 1e-6);
        assert!((r.freq_hz - 60.0).abs() < 0.05, "{}", r.freq_hz);
        let hum50 = hum_signal(fs, 6.0, 50.2, [0.002, 0.003, 0.001, 0.0005], 0.0005, 0.0);
        let r = detect(&hum50, fs, &[(0.0, 6.0)]);
        assert_eq!(r.mains_hz, Some(50.0));
        assert!((r.freq_hz - 50.2).abs() < 0.05, "{}", r.freq_hz);
        // noise only: the false-alarm rate of the decision is at most ALPHA by construction (the frequency search makes it slightly
        // optimistic); 200 noise recordings of 4 s, at most 2% may be flagged
        let mut false_alarms = 0;
        for seed in 0..200u64 {
            let mut g = Lcg(seed * 7919 + 13);
            for _ in 0..50 {
                g.gauss();
            }
            let x: Vec<f32> = (0..16000 * 4).map(|_| (0.001 * g.gauss()) as f32).collect();
            if detect(&x, fs, &[(0.0, 4.0)]).found() {
                false_alarms += 1;
            }
        }
        eprintln!("false alarms {false_alarms} of 200");
        assert!(false_alarms <= 4, "{false_alarms} of 200");
    }

    #[test]
    fn digital_silence_and_short_pauses_are_not_checked() {
        let fs = 16000;
        let z = vec![0.0f32; fs as usize * 3];
        let r = detect(&z, fs, &[(0.0, 3.0)]);
        assert_eq!(r.n_blocks, 0);
        assert!(!r.found());
        let hum = hum_signal(fs, 3.0, 60.0, [0.01, 0.0, 0.0, 0.0], 0.0, 0.0);
        assert_eq!(detect(&hum, fs, &[(0.0, 0.5)]).n_blocks, 0);
    }

    #[test]
    fn removal_takes_out_the_line_in_pauses_and_extends_into_speech() {
        let fs = 16000;
        let amps = [0.004, 0.006, 0.002, 0.001];
        let mut x = hum_signal(fs, 8.0, 60.0, amps, 0.0003, 0.03);
        // "speech" in 3..5 s: a 130 Hz harmonic tone, 100 times the hum
        for i in 3 * fs as usize..5 * fs as usize {
            let t = i as f64 / fs as f64;
            let v: f64 = (1..=8).map(|k| 0.1 * (2.0 * PI * 130.0 * k as f64 * t).sin() / k as f64).sum();
            x[i] += v as f32;
        }
        let pauses = [(0.0, 3.0), (5.0, 8.0)];
        let r = detect(&x, fs, &pauses);
        assert_eq!(r.mains_hz, Some(60.0));
        let y = remove(&x, fs, &r);
        let rms = |v: &[f32]| (v.iter().map(|a| (*a as f64).powi(2)).sum::<f64>() / v.len() as f64).sqrt();
        let a = |s: f64, e: f64, v: &[f32]| rms(&v[(s * fs as f64) as usize..(e * fs as f64) as usize]);
        // pause: from the hum+noise level to the noise level
        let before = a(0.5, 2.5, &x);
        let after = a(0.5, 2.5, &y);
        assert!(after < 0.3 * before, "pause {before} -> {after}");
        assert!((after - 0.0003).abs() < 0.0002, "residual should be the noise: {after}");
        // the voice is untouched to within the removed hum (speech 100 x hum): the difference is small
        let d: Vec<f32> = (3 * fs as usize..5 * fs as usize).map(|i| x[i] - y[i]).collect();
        assert!(rms(&d) < 0.009, "subtracted rms in speech {}", rms(&d));
    }

    #[test]
    fn nothing_found_nothing_changed() {
        let fs = 16000;
        let mut g = Lcg(5);
        let x: Vec<f32> = (0..fs as usize * 3).map(|_| (0.01 * g.gauss()) as f32).collect();
        let r = detect(&x, fs, &[(0.0, 3.0)]);
        let y = remove(&x, fs, &r);
        if !r.found() {
            assert_eq!(x, y);
        }
    }
}


