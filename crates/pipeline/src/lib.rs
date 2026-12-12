//! Batch cue extraction with exactly the app's code: `vocalotl-align` (forced alignment) and `vocalotl-dsp`
//! (F0, scale, cue extractors). See README.md.
pub mod process;
pub mod text;
pub mod wav;

/// Pipeline crate version (the output records also carry the align and dsp versions and the git hash).
pub const VERSION: &str = env!("CARGO_PKG_VERSION");
pub const GIT_SHA: &str = env!("VOCALOTL_GIT_SHA");
/// Output schema: changes when a field is renamed, removed or redefined (new fields do not change it).
pub const SCHEMA: &str = "vocalotl-cues/1";
