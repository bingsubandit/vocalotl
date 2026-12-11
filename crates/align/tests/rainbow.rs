use vocalotl_align::{decode::*, parse_graph};

const C: usize = 40;

fn lp_for(seq: &[(usize, usize)]) -> (Vec<f32>, usize) {
    let t: usize = seq.iter().map(|s| s.1).sum();
    let mut lp = vec![-7.0f32; t * C];
    let mut i = 0;
    for &(c, n) in seq {
        for _ in 0..n {
            lp[i * C + c] = -0.05;
            i += 1;
        }
    }
    (lp, t)
}

/// Speaks the passage with the given variant per word (0 = first), 7 frames per phone, 12 frames of silence between words.
fn speak(words: &Words, which: &[usize], from: usize, to: usize) -> (Vec<(usize, usize)>, Vec<(usize, usize)>) {
    let mut seq = vec![(0usize, 20usize)];
    let mut spans = vec![];
    let mut t = 20;
    for i in from..to {
        let v = &words[i][which[i].min(words[i].len() - 1)];
        let t0 = t;
        for &p in v {
            seq.push((p as usize, 7));
            t += 7;
        }
        spans.push((t0, t));
        seq.push((0, 12));
        t += 12;
    }
    (seq, spans)
}

fn graph() -> Words {
    let txt = std::fs::read_to_string(format!("{}/data/rainbow.graph", env!("CARGO_MANIFEST_DIR"))).unwrap();
    parse_graph(&txt).unwrap()
}

#[test]
fn rainbow_passage_read_with_second_variants_is_found_word_for_word() {
    let w = graph();
    assert_eq!(w.len(), 98);
    let which: Vec<usize> = (0..w.len()).map(|i| i % 2).collect();
    let (seq, spans) = speak(&w, &which, 0, w.len());
    let (lp, t) = lp_for(&seq);
    let p = Params::robust(0.0, 4);
    let g = compile(&w, p.d);
    let a = align(&g, &p, &lp, t, C, &vec![0.0; C]);
    assert_eq!(a.visits.len(), w.len());
    for (i, v) in a.visits.iter().enumerate() {
        assert_eq!(v.word as usize, i);
        // the chosen variant must be the spoken one, unless an alternative has the same phones
        assert_eq!(w[i][v.var as usize], w[i][which[i].min(w[i].len() - 1)]);
        assert!((v.start as i32 - spans[i].0 as i32).abs() <= 1 && (v.end as i32 - spans[i].1 as i32).abs() <= 1, "word {} {:?} vs {:?}", i, (v.start, v.end), spans[i]);
        assert!(v.conf_mean > 0.9);
    }
    // decode memory: a minute of passage-sized graph
    assert!(g.working_bytes(6000, default_block(6000)) < 3_000_000);
}

#[test]
fn rainbow_passage_with_a_skipped_sentence_and_a_restart() {
    let w = graph();
    let which = vec![0usize; w.len()];
    // words 0..11 spoken, then words 25..98 (the rest of sentence 2 and everything else skipped over), then the last 5 words again
    let (mut s1, sp1) = speak(&w, &which, 0, 11);
    let (s2, sp2) = speak(&w, &which, 25, 98);
    let (s3, sp3) = speak(&w, &which, 93, 98);
    let off2: usize = s1.iter().map(|x| x.1).sum();
    s1.extend(&s2[1..]);
    let off3: usize = s1.iter().map(|x| x.1).sum();
    s1.extend(&s3[1..]);
    let (lp, t) = lp_for(&s1);
    let p = Params::robust(0.0, 4);
    let g = compile(&w, p.d);
    let a = align(&g, &p, &lp, t, C, &vec![0.0; C]);
    let seen: Vec<u32> = a.visits.iter().map(|v| v.word).collect();
    let mut want: Vec<u32> = (0..11).collect();
    want.extend(25..98);
    want.extend(93..98);
    assert_eq!(seen, want);
    // word 30 sits after the skip: timing must be right (offsets: first segment's own leading silence is shared)
    let k = 11 + (30 - 25);
    let e = sp2[30 - 25].0 + off2 - 20;
    assert!((a.visits[k].start as i32 - e as i32).abs() <= 1, "{} vs {}", a.visits[k].start, e);
    let _ = (sp1, sp3, off3);
}

