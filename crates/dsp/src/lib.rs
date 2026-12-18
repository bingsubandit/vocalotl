//! vocalotl measurement core: F0, formants, speaker scale, weight measures. Dependency-free, compiles to WASM.
//!
//! Pipeline (see `analysis::analyze`): pYIN F0 over the recording; per vowel interval, formants at a grid of
//! ceilings (resample to 2 x ceiling, pre-emphasis 50 Hz, 25 ms frames, 10 ms hop, middle 70% of the token);
//! a swappable [`ceiling::CeilingCriterion`] picks the ceiling; the Huber-pooled scale model gives `s` with a
//! bootstrap CI over tokens; H1-H2 and CPPS per token.

#![allow(clippy::needless_range_loop)]

/// Crate version, recorded in every pipeline output line.
pub const VERSION: &str = env!("CARGO_PKG_VERSION");

pub mod analysis;
pub mod ceiling;
pub mod checks;
pub mod cpps;
pub mod cues;
pub mod estimate;
pub mod f0;
pub mod ffi;
pub mod fft;
pub mod formants;
pub mod harmonics;
pub mod hstw;
pub mod hum;
pub mod json;
pub mod live;
pub mod lpc;
pub mod m3b;
pub mod norms;
pub mod resample;
pub mod scale;
pub mod tokens;
pub mod weight;
