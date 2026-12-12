//! Transcript -> word graph for the aligner: CMUdict pronunciations of any English text.

use std::collections::HashMap;
use vocalotl_align::decode::Words;

/// Aligner phone classes (`crates/align/train/classes.json`): 'sil' plus the 39 ARPAbet phones.
pub const CLASSES: [&str; 40] = [
    "sil", "aa", "ae", "ah", "ao", "aw", "ay", "b", "ch", "d", "dh", "eh", "er", "ey", "f", "g", "hh", "ih", "iy",
    "jh", "k", "l", "m", "n", "ng", "ow", "oy", "p", "r", "s", "sh", "t", "th", "uh", "uw", "v", "w", "y", "z", "zh",
];
pub const CLASS_S: u16 = 29;

pub type Dict = HashMap<String, Vec<Vec<u16>>>;

/// Parse `cmudict.dict` (cmusphinx format: `word ph ph ...`, alternatives `word(2) ...`, `#` comments).
/// Stress digits are removed, duplicate variants dropped, order kept (as `train/common.py`).
pub fn load_cmudict(bytes: &[u8]) -> Dict {
    let text = String::from_utf8_lossy(bytes);
    let mut d: Dict = HashMap::new();
    for line in text.lines() {
        let line = line.split('#').next().unwrap_or("").trim();
        let mut it = line.split_whitespace();
        let Some(w) = it.next() else { continue };
        let w = match w.find('(') {
            Some(i) => &w[..i],
            None => w,
        }
        .to_lowercase();
        let ids: Option<Vec<u16>> = it
            .map(|p| {
                CLASSES
                    .iter()
                    .position(|c| *c == p.to_lowercase().trim_end_matches(|c: char| c.is_ascii_digit()))
                    .map(|i| i as u16)
            })
            .collect();
        if let Some(ids) = ids.filter(|v| !v.is_empty()) {
            let v = d.entry(w).or_default();
            if !v.contains(&ids) {
                v.push(ids);
            }
        }
    }
    d
}

/// Lower-case words of a text: letters with inner apostrophes, everything else is a separator
/// (the rule of `train/common.py::words_of`).
pub fn words_of(text: &str) -> Vec<String> {
    let mut out = vec![];
    let mut cur = String::new();
    let flush = |cur: &mut String, out: &mut Vec<String>| {
        let w = cur.trim_matches('\'').to_string();
        if !w.is_empty() {
            out.push(w);
        }
        cur.clear();
    };
    for c in text.chars().flat_map(|c| c.to_lowercase()) {
        if c.is_ascii_lowercase() || (c == '\'' && !cur.is_empty()) {
            cur.push(c);
        } else {
            flush(&mut cur, &mut out);
        }
    }
    flush(&mut cur, &mut out);
    out
}

pub struct Graph {
    /// Words of the graph (those found in the dictionary), in order.
    pub words: Vec<String>,
    pub graph: Words,
    /// Words of the transcript not in the dictionary (left out of the graph).
    pub oov: Vec<String>,
    pub n_words_text: usize,
}

pub fn build_graph(text: &str, dict: &Dict) -> Graph {
    let all = words_of(text);
    let n = all.len();
    let (mut words, mut graph, mut oov) = (vec![], vec![], vec![]);
    for w in all {
        match dict.get(&w) {
            Some(v) => {
                graph.push(v.clone());
                words.push(w);
            }
            None => oov.push(w),
        }
    }
    Graph {
        words,
        graph,
        oov,
        n_words_text: n,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn classes_match_aligner_file() {
        let j = include_str!("../../align/train/classes.json");
        let v: Vec<&str> = j
            .trim()
            .trim_matches(|c| c == '[' || c == ']')
            .split(',')
            .map(|s| s.trim().trim_matches('"'))
            .collect();
        assert_eq!(v, CLASSES.to_vec());
        assert_eq!(CLASSES[CLASS_S as usize], "s");
    }

    #[test]
    fn dict_and_words() {
        let d = load_cmudict(b"# c\nthe dh ah0\nthe(2) dh iy0\nsee s iy1\nsee s iy1\ndon't d ow1 n t\n");
        assert_eq!(d["the"].len(), 2);
        assert_eq!(d["see"].len(), 1);
        assert_eq!(
            words_of("The 'sea', DON'T go -- 42!"),
            vec!["the", "sea", "don't", "go"]
        );
        let g = build_graph("see the don't zzz", &d);
        assert_eq!(g.words, vec!["see", "the", "don't"]);
        assert_eq!(g.oov, vec!["zzz"]);
        assert_eq!(g.n_words_text, 4);
    }
}
