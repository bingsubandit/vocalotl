//! Speaker scale from the ceiling-averaged estimator (benchmark `bench/m1v2.py`: `m0avg`, `m0fit`, `pool`,
//! `token_bootstrap_ci`), with the frozen interval inflation.
//!
//! log s = sum_c w(c) log s(c), where s(c) is the Huber pool of the residuals at ceiling c and the weights come
//! from the [`CeilingCriterion`] (an argmin for `FitCriterion`, the model average for `AveragedFitCriterion`).
//! The bootstrap resamples tokens with replacement and refits the whole estimator (weights included) on each
//! draw; the percentile interval is taken in log space and widened about s by the frozen factor.

use crate::ceiling::CeilingCriterion;
use crate::scale::{huber, percentile, Rng};

/// Ceilings with a weight below this do not change log s by more than 1e-12 x the spread of log s(c); they are
/// not pooled (speed in the bootstrap).
const NEGLIGIBLE_WEIGHT: f64 = 1e-12;

/// Residuals of every ceiling: `d[c][t]` = residuals of token t at ceiling c.
pub type Residuals<'a> = Vec<Vec<&'a [f64]>>;

#[derive(Clone, Debug)]
pub struct Estimate {
    pub log_s: f64,
    /// Criterion scores per ceiling.
    pub scores: Vec<f64>,
    /// Raw ceiling weights (before dropping ceilings without a finite pool), sum 1.
    pub weights: Vec<f64>,
    /// Index of the ceiling with the largest weight (the chosen ceiling; first on ties).
    pub best: usize,
    /// Effective number of ceilings 1 / sum w^2.
    pub n_eff: f64,
}

fn pool(d: &[&[f64]]) -> f64 {
    let mut all: Vec<f64> = Vec::with_capacity(d.iter().map(|t| t.len()).sum());
    for t in d {
        all.extend_from_slice(t);
    }
    huber(&all)
}

fn argmax(w: &[f64]) -> usize {
    let mut b = 0;
    for (i, v) in w.iter().enumerate() {
        if *v > w[b] {
            b = i;
        }
    }
    b
}

pub fn estimate(crit: &dyn CeilingCriterion, d: &Residuals) -> Estimate {
    let n_tokens = d.first().map_or(0, |c| c.len());
    let scores: Vec<f64> = d.iter().map(|c| crit.score_residuals(c)).collect();
    let weights = crit.weights(&scores, n_tokens);
    let n_eff = 1.0 / weights.iter().map(|w| w * w).sum::<f64>();
    let best = argmax(&weights);
    let mut s = vec![f64::NAN; d.len()];
    for c in 0..d.len() {
        if weights[c] >= NEGLIGIBLE_WEIGHT {
            s[c] = pool(&d[c]);
        }
    }
    if !s.iter().any(|v| v.is_finite()) {
        for c in 0..d.len() {
            if weights[c] < NEGLIGIBLE_WEIGHT {
                s[c] = pool(&d[c]);
            }
        }
    }
    let (mut sw, mut swx) = (0.0, 0.0);
    for c in 0..d.len() {
        if s[c].is_finite() {
            sw += weights[c];
            swx += weights[c] * s[c];
        }
    }
    let log_s = if sw > 0.0 { swx / sw } else { f64::NAN };
    Estimate {
        log_s,
        scores,
        weights,
        best,
        n_eff,
    }
}

/// Token indices of `n_draws` bootstrap resamples of `n_tokens` tokens (SplitMix64; the benchmark used numpy).
pub fn bootstrap_draws(n_tokens: usize, n_draws: usize, seed: u64) -> Vec<Vec<usize>> {
    let mut rng = Rng(seed);
    (0..n_draws)
        .map(|_| (0..n_tokens).map(|_| rng.below(n_tokens)).collect())
        .collect()
}

/// 95% percentile interval of log s over the given resamples (NaN, NaN with 10 or fewer finite draws).
pub fn bootstrap_log_ci(crit: &dyn CeilingCriterion, d: &Residuals, draws: &[Vec<usize>]) -> (f64, f64) {
    let mut v = Vec::with_capacity(draws.len());
    for idx in draws {
        let sub: Residuals = d.iter().map(|c| idx.iter().map(|&i| c[i]).collect()).collect();
        let e = estimate(crit, &sub);
        if e.log_s.is_finite() {
            v.push(e.log_s);
        }
    }
    if v.len() > 10 {
        (percentile(&mut v, 2.5), percentile(&mut v, 97.5))
    } else {
        (f64::NAN, f64::NAN)
    }
}

/// Widen a log-space interval about log s by `k`: [s - k (s - lo), s + k (hi - s)].
pub fn inflate(log_s: f64, lo: f64, hi: f64, k: f64) -> (f64, f64) {
    (log_s - k * (log_s - lo), log_s + k * (hi - log_s))
}

#[derive(Clone, Debug)]
pub struct ScaleResult {
    pub estimate: Estimate,
    /// Speaker scale s = exp(log s) (1 = the norm speaker).
    pub s: f64,
    /// Raw bootstrap interval of s (NaN when no bootstrap).
    pub ci_raw: (f64, f64),
    /// Interval inflated by `inflation` (the default `scale_ci95`).
    pub ci: (f64, f64),
    pub inflation: f64,
    pub n_tokens: usize,
    pub n_values: usize,
}

/// Estimate and interval; `draws` are the resamples (see [`bootstrap_draws`]); none = no interval.
pub fn scale_with_ci(crit: &dyn CeilingCriterion, d: &Residuals, draws: &[Vec<usize>]) -> ScaleResult {
    let est = estimate(crit, d);
    let k = crit.ci_inflation();
    let (lo, hi) = if draws.is_empty() {
        (f64::NAN, f64::NAN)
    } else {
        bootstrap_log_ci(crit, d, draws)
    };
    let (ilo, ihi) = inflate(est.log_s, lo, hi, k);
    let n_values = d.get(est.best).map_or(0, |c| {
        c.iter().map(|t| t.iter().filter(|v| v.is_finite()).count()).sum()
    });
    ScaleResult {
        s: est.log_s.exp(),
        ci_raw: (lo.exp(), hi.exp()),
        ci: (ilo.exp(), ihi.exp()),
        inflation: k,
        n_tokens: d.first().map_or(0, |c| c.len()),
        n_values,
        estimate: est,
    }
}
