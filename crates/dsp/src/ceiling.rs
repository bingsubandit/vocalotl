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

/// Lower score = better ceiling. Ties go to the lowest ceiling in the grid.
pub trait CeilingCriterion {
    fn name(&self) -> &'static str;
    fn score(&self, cand: &CeilingCandidate) -> f64;
}

/// The spike's default: 1.4826 MAD of the residuals + 0.5 x fraction of missing values; 9 if fewer than 10 values.
pub struct FitCriterion;

impl CeilingCriterion for FitCriterion {
    fn name(&self) -> &'static str {
        "fit"
    }
    fn score(&self, cand: &CeilingCandidate) -> f64 {
        let mut fin: Vec<f64> = Vec::new();
        let mut total = 0usize;
        for t in &cand.tokens {
            total += t.d.len();
            fin.extend(t.d.iter().cloned().filter(|v| v.is_finite()));
        }
        if fin.len() < 10 {
            return 9.0;
        }
        let frac = fin.len() as f64 / total as f64;
        let m = median(&mut fin.clone());
        let mut dev: Vec<f64> = fin.iter().map(|v| (v - m).abs()).collect();
        1.4826 * median(&mut dev) + 0.5 * (1.0 - frac)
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
