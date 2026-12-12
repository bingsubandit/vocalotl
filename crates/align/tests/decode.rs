use vocalotl_align::decode::*;

const C: usize = 7;

/// Synthetic posteriors are far cleaner than real ones, so the penalties are set explicitly (the shipped defaults were tuned on real audio).
fn robust(alpha: f32, d: usize) -> Params {
    Params { skip_pen: 8.0, rep_pen: 8.0, garb_pen: 2.0, garb_enter: 4.0, ..Params::robust(alpha, d) }
} // class 0 silence, 1..=6 phones

/// Posteriors for a script of (class, frames): true class -0.1, others -6.
fn lp_from(script: &[(usize, usize)]) -> (Vec<f32>, usize) {
    let t: usize = script.iter().map(|s| s.1).sum();
    let mut lp = vec![-6.0f32; t * C];
    let mut i = 0;
    for &(c, n) in script {
        for _ in 0..n {
            lp[i * C + c] = -0.1;
            i += 1;
        }
    }
    (lp, t)
}

fn run(words: &Words, p: &Params, script: &[(usize, usize)], block: usize) -> (Alignment, Vec<u32>) {
    let (lp, t) = lp_from(script);
    let g = compile(words, p.d);
    let em = emissions(&lp, t, C, &vec![0.0; C], p.alpha);
    let path = g.decode(p, &em, t, C, block);
    (segments(&g, &path, &lp, C), path)
}

fn w(v: &[&[u16]]) -> Vec<Vec<u16>> {
    v.iter().map(|x| x.to_vec()).collect()
}

fn visit_words(a: &Alignment) -> Vec<u32> {
    a.visits.iter().map(|v| v.word).collect()
}

#[test]
fn strict_alignment_finds_boundaries() {
    let words: Words = vec![w(&[&[1, 2]]), w(&[&[3]]), w(&[&[4, 5]])];
    let script = [(0, 5), (1, 10), (2, 8), (0, 6), (3, 12), (4, 9), (5, 7), (0, 4)];
    let (a, _) = run(&words, &Params::strict(0.0, 3), &script, 7);
    let ph: Vec<_> = a.segs.iter().filter(|s| s.kind == 2).collect();
    assert_eq!(ph.len(), 5);
    let want = [(5, 15), (15, 23), (29, 41), (41, 50), (50, 57)];
    for (s, w) in ph.iter().zip(want) {
        assert_eq!((s.start, s.end), w);
        assert!(s.conf_post > 0.85);
    }
    assert_eq!(visit_words(&a), vec![0, 1, 2]);
}

#[test]
fn skipped_word_is_skipped_and_neighbours_stay_aligned() {
    let words: Words = vec![w(&[&[1]]), w(&[&[2]]), w(&[&[3]]), w(&[&[4]])];
    let script = [(0, 5), (1, 10), (0, 3), (2, 10), (0, 3), (4, 10), (0, 5)];
    let (a, _) = run(&words, &robust(0.0, 3), &script, 5);
    assert_eq!(visit_words(&a), vec![0, 1, 3]);
    let v = &a.visits[2];
    assert_eq!((v.start, v.end), (31, 41));
    // strict forced alignment must drag word 3 onto the wrong audio (no word 2 audio exists)
    let (b, _) = run(&words, &Params::strict(0.0, 3), &script, 5);
    assert_eq!(visit_words(&b), vec![0, 1, 2, 3]);
}

#[test]
fn repeated_phrase_is_a_second_visit() {
    let words: Words = vec![w(&[&[1]]), w(&[&[2]]), w(&[&[3]]), w(&[&[4]])];
    let script = [(1, 10), (2, 10), (3, 10), (2, 10), (3, 10), (4, 10)];
    let (a, _) = run(&words, &robust(0.0, 3), &script, 9);
    assert_eq!(visit_words(&a), vec![0, 1, 2, 1, 2, 3]);
    assert_eq!(a.visits[5].start, 50);
}

#[test]
fn unscripted_speech_becomes_garbage() {
    let words: Words = vec![w(&[&[1]]), w(&[&[2]])];
    let script = [(1, 10), (6, 25), (2, 10)];
    let (a, _) = run(&words, &robust(0.0, 3), &script, 8);
    assert_eq!(visit_words(&a), vec![0, 1]);
    assert_eq!(a.visits[1].start, 35);
    let gar: u32 = a.segs.iter().filter(|s| s.kind == 1).map(|s| s.end - s.start).sum();
    assert!(gar >= 20, "garbage frames {}", gar);
}

#[test]
fn misread_word_replaced_by_garbage() {
    let words: Words = vec![w(&[&[1]]), w(&[&[2]]), w(&[&[3]])];
    let script = [(1, 10), (6, 12), (3, 10)]; // word 1 misread as something unknown
    let (a, _) = run(&words, &robust(0.0, 3), &script, 8);
    assert_eq!(visit_words(&a), vec![0, 2]);
    assert_eq!((a.visits[1].start, a.visits[1].end), (22, 32));
}

#[test]
fn pronunciation_variant_chosen_by_audio() {
    let words: Words = vec![w(&[&[1], &[2, 3]]), w(&[&[4]])];
    let script = [(2, 8), (3, 8), (4, 8)];
    let (a, _) = run(&words, &Params::strict(0.0, 3), &script, 8);
    assert_eq!(a.visits[0].var, 1);
    assert_eq!(a.visits[0].n_phones, 2);
}

#[test]
fn checkpointed_traceback_equals_full_table() {
    let words: Words = vec![w(&[&[1, 2], &[1]]), w(&[&[3]]), w(&[&[4, 5]]), w(&[&[6]])];
    let script = [(0, 5), (1, 9), (2, 11), (3, 7), (0, 4), (4, 6), (6, 14), (5, 8), (6, 9), (0, 3)];
    let p = robust(0.0, 3);
    let (lp, t) = lp_from(&script);
    let g = compile(&words, p.d);
    let em = emissions(&lp, t, C, &vec![0.0; C], 0.0);
    let full = g.decode(&p, &em, t, C, t);
    for block in [1usize, 2, 7, 16, 64] {
        assert_eq!(g.decode(&p, &em, t, C, block), full, "block {}", block);
    }
}

#[test]
fn memory_is_small_for_a_minute_of_passage() {
    // about 330 words x 3.3 phones x d=4 states
    let g = compile(&vec![w(&[&[1, 2, 3, 4]]); 330], 4);
    let t = 6000;
    let b = g.working_bytes(t, default_block(t));
    assert!(b < 8_000_000, "{} bytes", b);
}
