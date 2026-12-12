//! Forced aligner for read passages in the browser: log-mel front-end, dilated residual CNN phone classifier
//! (int8 weights), word-graph Viterbi with skips, repeats and garbage, per-phone confidence. No dependencies.
//! The raw C ABI (for WebAssembly, see `web/align.js`) is in `ffi`.
/// Crate version, recorded in every pipeline output line.
pub const VERSION: &str = env!("CARGO_PKG_VERSION");

pub mod cnn;
pub mod decode;
pub mod features;
pub mod ffi;

/// Parse a graph text: words separated by ';', variants by '|', phone class ids by ','.
pub fn parse_graph(s: &str) -> Result<decode::Words, String> {
    let mut words = vec![];
    for w in s.split(';') {
        let w = w.trim();
        if w.is_empty() {
            continue;
        }
        let mut vars = vec![];
        for v in w.split('|') {
            let ph: Result<Vec<u16>, _> = v.split(',').map(|x| x.trim().parse::<u16>()).collect();
            vars.push(ph.map_err(|e| format!("bad phone id in '{}': {}", v, e))?);
        }
        words.push(vars);
    }
    Ok(words)
}
