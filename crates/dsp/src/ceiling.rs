//! Per-speaker formant ceiling selection. The criterion is a trait so that it can be swapped: the default is
//! the spike's "fit" score (robust spread of the scale-model residuals). A redesign only has to implement
//! [`CeilingCriterion`].

use crate::formants::FormantTrack;
use crate::scale::median;

/// One vowel token tracked at one ceiling.
#[derive(Clone, Debug)]
pub struct TokenFit {
    /// Index into the norms table.
    pub vowel: usize,
    pub track: FormantTrack,
    /// Residuals log F - log mu (frames x 3, frame-major; NaN = missing).
    pub d: Vec<f64>,
}

/// All tokens of the speaker tracked at one ceiling.
#[derive(Clone, Debug)]
pub struct CeilingCandidate {
    pub ceiling: f64,
    pub tokens: Vec<TokenFit>,
}

/// Provenance of the frozen interval-inflation factor: `bench/m1v2_frozen_params.json` (sha256
/// 447f2ee22858f4c58b80a62337605de75a11da6556ea9dcf175f51b8e00eea5b), entry `infl["all|m0avg"]` = 1.95
/// (`infl["all|m0fit"]` = 1.95 as well), frozen by `bench/m1v2_freeze_params.py` in bench commit e713b62
/// (smallest k with 95% coverage in dev cross-validation).
pub const FROZEN_INFLATION: f64 = 1.95;

/// Lower score = better ceiling. Ties go to the lowest ceiling in the grid.
///
/// A criterion also says how the ceilings are combined: [`CeilingCriterion::weights`] gives one weight per
/// ceiling (default: all weight on the best score, an argmin), and `log s = sum_c w(c) log s(c)`.
pub trait CeilingCriterion {
    fn name(&self) -> &'static str;
    /// Score of one ceiling from the residuals (log F - log mu) of its tokens, one slice per token.
    fn score_residuals(&self, d: &[&[f64]]) -> f64;
    fn score(&self, cand: &CeilingCandidate) -> f64 {
        let d: Vec<&[f64]> = cand.tokens.iter().map(|t| t.d.as_slice()).collect();
        self.score_residuals(&d)
    }
    /// Weights over the ceilings (sum 1) from their scores and the number of tokens.
    fn weights(&self, scores: &[f64], _n_tokens: usize) -> Vec<f64> {
        let mut w = vec![0.0; scores.len()];
        let mut best = 0;
        for (i, s) in scores.iter().enumerate() {
            if *s < scores[best] {
                best = i;
            }
        }
        if !w.is_empty() {
            w[best] = 1.0;
        }
        w
    }
    /// Factor by which the bootstrap interval is widened about s in log space (frozen, method-specific).
    fn ci_inflation(&self) -> f64 {
        1.0
    }
}

/// The spike's default: 1.4826 MAD of the residuals + 0.5 x fraction of missing values; 9 if fewer than 10 values.
/// Picks the single best ceiling (the benchmark's `m0fit`).
pub struct FitCriterion;

fn fit_score(d: &[&[f64]]) -> f64 {
    let mut fin: Vec<f64> = Vec::new();
    let mut total = 0usize;
    for t in d {
        total += t.len();
        fin.extend(t.iter().cloned().filter(|v| v.is_finite()));
    }
    if fin.len() < 10 {
        return 9.0;
    }
    let frac = fin.len() as f64 / total as f64;
    let m = median(&mut fin.clone());
    let mut dev: Vec<f64> = fin.iter().map(|v| (v - m).abs()).collect();
    1.4826 * median(&mut dev) + 0.5 * (1.0 - frac)
}

impl CeilingCriterion for FitCriterion {
    fn name(&self) -> &'static str {
        "fit"
    }
    fn score_residuals(&self, d: &[&[f64]]) -> f64 {
        fit_score(d)
    }
    fn ci_inflation(&self) -> f64 {
        FROZEN_INFLATION
    }
}

/// The chosen method (benchmark `m0avg`, M1 v2): the same score sigma(c) as [`FitCriterion`], but the ceilings
/// are averaged with w(c) proportional to exp(-(N/2) log sigma(c)^2), N = number of tokens (no temperature).
/// The weights collapse (effective number of ceilings 1/sum w^2 is about 1.02 on dev), so this is nearly the
/// argmin with a smoothing for flat objectives.
pub struct AveragedFitCriterion;

impl CeilingCriterion for AveragedFitCriterion {
    fn name(&self) -> &'static str {
        "m0avg"
    }
    fn score_residuals(&self, d: &[&[f64]]) -> f64 {
        fit_score(d)
    }
    fn weights(&self, scores: &[f64], n_tokens: usize) -> Vec<f64> {
        let lw: Vec<f64> = scores
            .iter()
            .map(|s| -(n_tokens as f64 / 2.0) * (s * s).max(1e-300).ln())
            .collect();
        let m = lw.iter().cloned().fold(f64::NEG_INFINITY, f64::max);
        let w: Vec<f64> = lw.iter().map(|v| (v - m).exp()).collect();
        let t: f64 = w.iter().sum();
        w.into_iter().map(|v| v / t).collect()
    }
    fn ci_inflation(&self) -> f64 {
        FROZEN_INFLATION
    }
}

/// Returns (index of the chosen candidate, all scores).
pub fn select_ceiling(crit: &dyn CeilingCriterion, cands: &[CeilingCandidate]) -> (usize, Vec<f64>) {
    let scores: Vec<f64> = cands.iter().map(|c| crit.score(c)).collect();
    let mut best = 0;
    for (i, s) in scores.iter().enumerate() {
        if *s < scores[best] {
            best = i;
        }
    }
    (best, scores)
}
