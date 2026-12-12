"""Unit tests of the human-label scorer on synthetic and MFA-versus-MFA inputs only (no real corpus audio, no aligner on real audio)."""

import os
import shutil
import subprocess
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
import synth  # noqa: E402  (also puts eval_human and crates/align/train on sys.path)
import common  # noqa: E402
import labels  # noqa: E402
import matching  # noqa: E402
import phones as PH  # noqa: E402
import stats  # noqa: E402
from labels import Ph, Utt, Word  # noqa: E402


def utt(uid="u", spk="s1", sex="F", f0=200.0, words=None):
    return Utt(uid, spk, words, sex=sex, f0=f0)


def chain(labs, t0=0.1, d=0.1, text="w"):
    """Touching phones of 100 ms each."""
    ps = [Ph(l, t0 + i * d, t0 + (i + 1) * d) for i, l in enumerate(labs)]
    return Word(text, ps)


def shifted(u, dt, spk=None):
    return Utt(
        u.id,
        spk or u.spk,
        [
            Word(w.text, [Ph(p.lab, p.t0 + dt, p.t1 + dt) for p in w.phones], w.scored)
            for w in u.words
        ],
        u.sex,
        u.f0,
    )


# ---------------------------------------------------------------- phones and TIMIT conversion


def test_merge_closures_and_drops():
    rows = [
        (0, 0.1, "h#"),
        (0.1, 0.15, "tcl"),
        (0.15, 0.2, "ch"),
        (0.2, 0.3, "ix"),
        (0.3, 0.32, "q"),
        (0.32, 0.4, "ax-h"),
        (0.4, 0.45, "kcl"),
        (0.45, 0.5, "ae"),
        (0.5, 0.52, "dx"),
        (0.52, 0.6, "pau"),
        (0.6, 0.7, "bcl"),
        (0.7, 0.8, "b"),
    ]
    out = labels.merge_closures(rows)
    assert out == [
        (0.1, 0.2, "ch"),
        (0.2, 0.3, "ih"),
        (0.32, 0.4, "ah"),
        (0.4, 0.45, "k"),
        (0.45, 0.5, "ae"),
        (0.5, 0.52, "dx"),
        (0.6, 0.8, "b"),
    ]


def test_unknown_timit_label_raises():
    with pytest.raises(KeyError):
        labels.merge_closures([(0, 1, "zz")])


def test_every_timit_label_maps_to_a_class_or_is_dropped():
    all61 = (
        "aa ae ah ao aw ax axr ax-h ay b bcl ch d dcl dh dx eh el em en eng epi er ey f g gcl h# hh hv ih ix iy jh k kcl l m n ng nx ow oy p pau pcl q r s sh "
        "t tcl th uh uw ux v w y z zh"
    ).split()
    assert len(all61) == 61
    for l in all61:
        rows = [(0, 0.1, l)]
        out = labels.merge_closures(rows)
        for _, _, m in out:
            assert m in common.CID or m == "dx", (l, m)


def test_timit_reader_roundtrip(tmp_path):
    items = synth.make_timit(str(tmp_path))
    spk, sent = items[0]
    u = labels.read_timit_utt(f"{tmp_path}/{spk}", sent, spk)
    assert u.sex == "F" and len(u.words) == 4
    assert [p.lab for p in u.words[0].phones] == ["sh", "iy"]
    assert [p.lab for p in u.words[1].phones] == [
        "hh",
        "ae",
        "d",
    ]  # hv -> hh, dcl+d merged
    assert labels.timit_utts(str(tmp_path)) == sorted(items)


def test_resolve_dx_uses_cmudict_slot(tmp_path):
    synth.write_cmudict(str(tmp_path / "cmu.dict"))
    cmu = common.load_cmudict(str(tmp_path / "cmu.dict"))
    w = Word(
        "water",
        [Ph("w", 0, 0.1), Ph("ao", 0.1, 0.2), Ph("dx", 0.2, 0.25), Ph("er", 0.25, 0.3)],
    )
    u = utt(words=[w])
    assert labels.resolve_dx(u, cmu) == 1
    assert [p.lab for p in w.phones] == [
        "w",
        "ao",
        "d",
        "er",
    ]  # the variant with d is the better match
    w2 = Word(
        "water",
        [Ph("w", 0, 0.1), Ph("ao", 0.1, 0.2), Ph("dx", 0.2, 0.25), Ph("er", 0.25, 0.3)],
    )
    assert labels.resolve_dx(utt(words=[Word("zzz", w2.phones)]), cmu) == 1
    assert w2.phones[2].lab == "d"  # out of vocabulary: d


# ---------------------------------------------------------------- matching


def test_match_basics():
    assert matching.match(list("abc"), list("abc")) == [(0, 0), (1, 1), (2, 2)]
    assert matching.match(list("abc"), list("axc")) == [(0, 0), (2, 2)]
    assert matching.match(list("abc"), list("ac")) == [(0, 0), (2, 1)]
    assert matching.match(list("ac"), list("abc")) == [(0, 0), (1, 2)]
    assert matching.edit_cost(list("kitten"), list("sitting")) == 3
    assert matching.match([], list("ab")) == [] and matching.match(list("ab"), []) == []


def test_dx_matches_t_or_d_only():
    assert matching.match(["dx"], ["t"]) == [(0, 0)]
    assert matching.match(["dx"], ["d"]) == [(0, 0)]
    assert matching.match(["dx"], ["s"]) == []
    assert matching.match(["t"], ["d"]) == []


def test_compare_identical_is_perfect():
    u = utt(words=[chain(["sh", "iy", "t"]), chain(["aa", "k"], t0=0.6)])
    r = matching.compare(u, u)
    assert (
        r.n_ref_int == 3 and len(r.bd) == 3 and max(e for _, e in r.bd) == 0
    )  # sh-iy, iy-t, aa-k
    assert (
        r.n_ref_edge == 4 and len(r.edges) == 4
    )  # t | aa gap: four edges (two words separated by a gap)
    assert all(v[1] for v in r.vow) and len(r.vow) == 2
    assert [c for c, _ in r.bd] == ["F-V", "V-S", "V-S"]


def test_constant_shift_gives_exact_errors():
    ref = utt(words=[chain(["sh", "iy", "t", "aa"])])
    hyp = shifted(ref, 0.015)
    r = matching.compare(ref, hyp)
    assert all(abs(e - 0.015) < 1e-9 for _, e in r.bd) and len(r.bd) == 3
    m = stats.metrics(stats.Agg([r]))
    assert (
        m["bd_le10"] == 0 and m["bd_le20"] == 1 and m["bd_med_ms"] == pytest.approx(15)
    )
    assert m["vow_mid_in"] == 1 and m["old_le20"] == 1
    far = matching.compare(ref, shifted(ref, 0.06))
    m = stats.metrics(stats.Agg([far]))
    assert m["bd_le40"] == 0
    assert (
        m["vow_mid_in"] == 1
        and m["vow_purity"] == pytest.approx(0.4 / 1.0 * 1.0, abs=0.01)
        or m["vow_purity"] < 1
    )


def test_vowel_midpoint_and_purity_exact():
    ref = utt(
        words=[Word("w", [Ph("s", 0, 0.1), Ph("iy", 0.1, 0.3), Ph("t", 0.3, 0.4)])]
    )
    hyp = utt(
        words=[Word("w", [Ph("s", 0, 0.1), Ph("iy", 0.1, 0.35), Ph("t", 0.35, 0.4)])]
    )  # vowel runs 50 ms into the t: midpoint .225 inside
    r = matching.compare(ref, hyp)
    assert r.vow == [("iy", True, pytest.approx(0.2), pytest.approx(0.25))]
    hyp2 = utt(
        words=[Word("w", [Ph("s", 0, 0.2), Ph("iy", 0.2, 0.6), Ph("t", 0.6, 0.7)])]
    )  # midpoint .4: outside
    assert matching.compare(ref, hyp2).vow[0][1] is False


def test_only_boundaries_with_both_neighbours_matched_are_scored():
    ref = utt(words=[chain(["s", "iy", "t", "aa"])])
    hyp = utt(
        words=[chain(["s", "ih", "t", "aa"])]
    )  # iy substituted: boundaries s-iy and iy-t are not scored
    r = matching.compare(ref, hyp)
    assert r.n_ref_int == 3 and len(r.bd) == 1 and r.bd[0][0] == "S-V"
    assert r.n_vow_ref == 2 and len(r.vow) == 1


def test_unscored_words_are_left_out():
    w1, w2 = chain(["s", "iy"]), chain(["t", "aa"], t0=0.3, text="x")
    w2.scored = False
    ref = utt(words=[w1, w2])
    r = matching.compare(ref, shifted(ref, 0.01))
    assert (
        r.n_ref_int == 1 and len(r.bd) == 1 and r.n_vow_ref == 1
    )  # the boundary iy-t crosses into an unscored word


def test_gap_makes_edges_not_boundaries():
    ref = utt(
        words=[
            Word("a", [Ph("s", 0, 0.1), Ph("iy", 0.1, 0.2)]),
            Word("b", [Ph("t", 0.3, 0.4), Ph("aa", 0.4, 0.5)]),
        ]
    )
    r = matching.compare(ref, shifted(ref, 0.005))
    assert (
        r.n_ref_int == 2 and len(r.bd) == 2 and r.n_ref_edge == 4 and len(r.edges) == 4
    )
    assert sorted(c for c, _ in r.edges) == ["V-gap", "V-gap", "gap-F", "gap-S"]


def test_hypothesis_missing_word_counts_against():
    ref = utt(words=[chain(["s", "iy"]), chain(["t", "aa"], t0=0.3, text="b")])
    hyp = utt(words=[chain(["s", "iy"]), Word("b", [])])
    r = matching.compare(ref, hyp)
    assert r.n_vow_ref == 2 and len(r.vow) == 1 and r.n_ref_int == 3 and len(r.bd) == 1


def test_word_count_mismatch_raises():
    with pytest.raises(ValueError):
        matching.compare(
            utt(words=[chain(["s"])]), utt(words=[chain(["s"]), chain(["t"])])
        )


def test_old_convention_double_counts():
    ref = utt(words=[chain(["s", "iy", "t"])])
    hyp = shifted(ref, 0.03)
    r = matching.compare(ref, hyp)
    assert len(r.old) == 6 and len(r.bd) == 2 and len(r.edges) == 2


# ---------------------------------------------------------------- MFA versus MFA (TextGrid path)


def test_textgrid_parse_and_mfa_vs_mfa(tmp_path):
    ref = utt(
        words=[
            chain(["sh", "iy"], text="she"),
            chain(["hh", "ae", "d"], t0=0.4, text="had"),
        ]
    )
    a, b = str(tmp_path / "a.TextGrid"), str(tmp_path / "b.TextGrid")
    synth.write_textgrid(a, ref)
    synth.write_textgrid(b, ref, shift=0.012)
    ua = labels.mfa_utt(a, "x", "s", ["she", "had"])
    ub = labels.mfa_utt(b, "x", "s", ["she", "had"])
    assert [p.lab for w in ua.words for p in w.phones] == [
        "sh",
        "iy",
        "hh",
        "ae",
        "d",
    ]  # stress digits and case removed
    assert abs(ub.words[0].phones[0].t0 - 0.112) < 1e-6
    r0 = matching.compare(ua, ua)
    assert max(e for _, e in r0.bd) == 0 and len(r0.bd) == 3
    r = matching.compare(ua, ub)
    assert all(abs(e - 0.012) < 1e-6 for _, e in r.bd)
    m = stats.metrics(stats.Agg([r]))
    assert m["bd_le10"] == 0 and m["bd_le20"] == 1 and m["vow_mid_in"] == 1
    assert labels.mfa_utt(a, "x", "s", ["she"]) is None  # word count differs


def test_mfa_spn_word_is_unscored(tmp_path):
    ref = utt(words=[chain(["sh", "iy"], text="she"), Word("zzz", [])])
    p = str(tmp_path / "c.TextGrid")
    ref2 = utt(
        words=[chain(["sh", "iy"], text="she"), chain(["spn"], t0=0.4, text="zzz")]
    )
    synth.write_textgrid(p, ref2)
    u = labels.mfa_utt(p, "x", "s", ["she", "zzz"])
    assert u.words[0].scored and not u.words[1].scored and u.words[1].phones == []
    del ref


# ---------------------------------------------------------------- bootstrap


def make_recs(n_spk=8, per=5, err=0.01, seed=0):
    rng = np.random.default_rng(seed)
    recs = []
    for s in range(n_spk):
        for k in range(per):
            u = utt(
                "u%d_%d" % (s, k), "s%d" % s, words=[chain(["s", "iy", "t", "aa", "k"])]
            )
            recs.append(
                matching.compare(u, shifted(u, abs(rng.normal(0, err * (1 + s)))))
            )
    return recs


def test_bootstrap_is_deterministic_and_brackets_the_point_estimate():
    recs = make_recs()
    spks = sorted({r.spk for r in recs})
    i1, i2 = stats.make_idx(spks, B=2000, tag="x"), stats.make_idx(
        spks, B=2000, tag="x"
    )
    assert (i1 == i2).all() and i1.shape == (2000, 8)
    assert not (stats.make_idx(spks, B=2000, tag="y") == i1).all()
    b = stats.boot(recs, spks, i1, ["bd_le20", "bd_med_ms", "vow_mid_in"])
    m = stats.metrics(stats.Agg(recs))
    lo, hi = stats.ci(b["bd_le20"])
    assert lo <= m["bd_le20"] <= hi and lo < hi
    lo, hi = stats.ci(b["bd_med_ms"])
    assert lo <= m["bd_med_ms"] <= hi


def test_bootstrap_of_a_constant_has_no_width():
    recs = make_recs(err=0.0)
    spks = sorted({r.spk for r in recs})
    b = stats.boot(
        recs, spks, stats.make_idx(spks, B=500), ["bd_le10", "vow_mid_in", "bd_med_ms"]
    )
    for k in b:
        assert stats.ci(b[k])[0] == stats.ci(b[k])[1]


def test_bootstrap_matches_direct_resampling():
    recs = make_recs(n_spk=5, per=3)
    spks = sorted({r.spk for r in recs})
    idx = stats.make_idx(spks, B=50, tag="d")
    got = stats.boot(recs, spks, idx, ["bd_le20", "bd_p90_ms"])
    by = stats.by_speaker(recs)
    for b in (0, 17, 49):
        pool = [r for j in idx[b] for r in by[spks[j]]]
        m = stats.metrics(stats.Agg(pool))
        assert got["bd_le20"][b] == pytest.approx(m["bd_le20"])
        assert got["bd_p90_ms"][b] == pytest.approx(m["bd_p90_ms"])


def test_paired_difference_of_identical_systems_is_zero():
    recs = make_recs()
    spks = sorted({r.spk for r in recs})
    idx = stats.make_idx(spks, B=300)
    a = stats.boot(recs, spks, idx, ["bd_le20"])["bd_le20"]
    b = stats.boot(recs, spks, idx, ["bd_le20"])["bd_le20"]
    assert np.all(a - b == 0)


def test_cluster_ci_is_wider_than_naive_for_correlated_speakers():
    recs = make_recs(n_spk=6, per=20, err=0.02, seed=3)
    spks = sorted({r.spk for r in recs})
    cl = stats.ci(
        stats.boot(recs, spks, stats.make_idx(spks, B=2000), ["bd_le20"])["bd_le20"]
    )
    one = [r for r in recs]
    # each record as its own cluster
    for i, r in enumerate(one):
        r.spk = "r%d" % i
    sp2 = sorted({r.spk for r in one})
    nv = stats.ci(
        stats.boot(one, sp2, stats.make_idx(sp2, B=2000), ["bd_le20"])["bd_le20"]
    )
    assert cl[1] - cl[0] > nv[1] - nv[0]


def test_groups_split_by_sex_and_f0_band():
    recs = make_recs(n_spk=4, per=2)
    for i, r in enumerate(recs):
        r.sex = "F" if i % 2 else "M"
        r.f0 = [100, 170, 250, 120][i % 4]
    g = {(k, n): len(rs) for k, n, rs in stats.groups(recs)}
    assert g[("sex", "F")] == 4 and g[("sex", "M")] == 4
    assert (
        g[("f0", "0-150 Hz")] == 4
        and g[("f0", "150-200 Hz")] == 2
        and g[("f0", "200+ Hz")] == 2
    )


# ---------------------------------------------------------------- locked corpora cannot enter training


def test_training_rejects_locked_paths():
    for bad in (
        "/x/corpora/timit/timit",
        "/data/Hillenbrand/x",
        "/a/h95-alldata/b",
        "eval_human/work",
        "/x/TIMIT.zip",
    ):
        with pytest.raises(AssertionError):
            common.assert_not_locked("/ok/path", bad)
    common.assert_not_locked("/data/LibriSpeech/train-clean-100", None, "x.parquet")


def test_training_scripts_call_the_assert():
    train = os.path.join(HERE, "..", "..", "crates", "align", "train")
    for f in ("train.py", "data.py", "prep_pools.py"):
        assert "assert_not_locked" in open(os.path.join(train, f)).read(), f


# ---------------------------------------------------------------- the whole pipeline on synthetic data

CLI = os.environ.get("ALIGN_CLI") or os.path.join(
    HERE, "..", "..", "crates", "align", "target", "release", "align_cli"
)
MODEL = os.path.join(HERE, "..", "..", "crates", "align", "models", "align.bin")


@pytest.mark.skipif(
    not os.path.exists(CLI),
    reason="align_cli not built (cargo build --release in crates/align)",
)
def test_pipeline_runs_end_to_end_on_synthetic_corpora(tmp_path):
    data, work, out = (
        str(tmp_path / "data"),
        str(tmp_path / "work"),
        str(tmp_path / "out"),
    )
    items = synth.make_timit(f"{data}/timit/timit")
    synth.make_hillenbrand(f"{data}/hillenbrand/x")
    synth.write_cmudict(str(tmp_path / "cmu.dict"))
    cmd = [sys.executable, os.path.join(HERE, "..", "run_eval.py")]
    common_args = [
        "--data",
        data,
        "--work",
        work,
        "--cmudict",
        str(tmp_path / "cmu.dict"),
    ]
    subprocess.run(cmd + ["prep"] + common_args + ["--no-phone"], check=True)
    assert os.path.exists(f"{work}/audio/timit/p8") and os.path.exists(
        f"{work}/hvd.dict"
    )
    # MFA stand-in: TextGrids made from the reference labels, a little perturbed (MFA-versus-human, synthetic)
    cmu = common.load_cmudict(str(tmp_path / "cmu.dict"))
    for spk, sent in items:
        u = labels.read_timit_utt(f"{data}/timit/timit/{spk}", sent, spk)
        labels.resolve_dx(u, cmu)  # MFA never emits a flap
        for c in ("clean", "p4", "p8"):
            os.makedirs(f"{work}/mfa_out/timit/{c}/{spk}", exist_ok=True)
            synth.write_textgrid(
                f"{work}/mfa_out/timit/{c}/{spk}/{spk}_{sent}.TextGrid", u, shift=0.01
            )
    for u, _ in labels.read_hillenbrand(f"{data}/hillenbrand/x"):
        v = Utt(
            u.id,
            u.spk,
            [
                Word(
                    u.words[0].text,
                    [
                        Ph("hh", 0.05, u.words[0].phones[0].t0),
                        u.words[0].phones[0],
                        Ph("d", u.words[0].phones[0].t1, u.words[0].phones[0].t1 + 0.1),
                    ],
                )
            ],
        )
        os.makedirs(f"{work}/mfa_out/hillenbrand/clean/{u.spk}", exist_ok=True)
        synth.write_textgrid(
            f"{work}/mfa_out/hillenbrand/clean/{u.spk}/{u.id}.TextGrid", v
        )
    subprocess.run(
        cmd + ["score"] + common_args + ["--model", MODEL, "--cli", CLI, "--out", out],
        check=True,
    )
    txt = open(f"{out}/results_printed.md").read()
    assert (
        "TIMIT: 4 utterances" in txt
        and "oracle_h" in txt
        and "oracle_m" in txt
        and "optimism of strict" in txt
    )
    assert "#### hillenbrand, condition clean" in txt
    import json

    res = json.load(open(f"{out}/results.json"))
    assert set(res["timit"]) == {"clean", "p4", "p8"}
    t = res["timit"]["clean"]["table"]
    assert (
        t["oracle_h|human"]["metrics"]["bd_cov"] > 0.9
    )  # the oracle string matches every reference phone
    assert t["mfa|human"]["metrics"]["bd_le20"] == 1.0  # TextGrid shifted by 10 ms only


def test_vowel_slot_counts_label_mismatch():
    ref = utt(
        words=[
            Word(
                "w",
                [
                    Ph("s", 0, 0.1),
                    Ph("ih", 0.1, 0.2),
                    Ph("t", 0.2, 0.3),
                    Ph("aa", 0.3, 0.5),
                ],
            )
        ]
    )
    hyp = utt(
        words=[
            Word(
                "w",
                [
                    Ph("s", 0, 0.1),
                    Ph("ah", 0.1, 0.2),
                    Ph("t", 0.2, 0.3),
                    Ph("aa", 0.3, 0.5),
                ],
            )
        ]
    )
    r = matching.compare(ref, hyp)
    assert len(r.vow) == 1 and r.n_vow_ref == 2  # label-matched: only aa
    assert len(r.slot) == 2  # slots: both vowels
    assert [x[0] for x in r.slot] == [False, True]  # label agreement within slots
    m = stats.metrics(stats.Agg([r]))
    assert (
        m["slot_cov"] == 1
        and m["slot_agree"] == 0.5
        and m["slot_mid_in"] == 1
        and m["vow_match"] == 0.5
    )


def test_slot_is_not_made_by_deletion():
    ref = utt(words=[chain(["s", "ih", "t"])])
    hyp = utt(
        words=[Word("w", [Ph("s", 0.1, 0.2), Ph("t", 0.2, 0.3)])]
    )  # hypothesis has no vowel
    assert matching.compare(ref, hyp).slot == []
