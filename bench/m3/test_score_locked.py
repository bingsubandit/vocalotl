"""Tests for the locked and external scoring (external.py, score_locked.py, the challenger freeze). Synthetic rows only: no cue, label or embedding
of any real locked or external set is read. Run: python3 -I bench/m3/test_score_locked.py (or pytest bench/m3)."""
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import numpy as np  # noqa: E402

from m3 import challenger, data, external, freeze, score_locked  # noqa: E402
from m3.test_m3 import HERE, Env, speaker_row  # noqa: E402

sys.path.insert(0, HERE)
import atexit  # noqa: E402

RNG_SEED = 7


# ---------- synthetic world ----------
def _row(corpus, sid, truth, rng, scale_method=2, kind="speaker", **extra):
    f0 = (11.0 if truth == "F" else 3.0) + rng.normal(0, 2.5)
    scale = (1.12 if truth == "F" else 0.9) * np.exp(rng.normal(0, 0.04))
    r = speaker_row(corpus, sid, truth, f0=float(f0), scale=float(scale))
    r["cues"]["f2_norm_median"] = (0.07 if truth == "F" else -0.08) + rng.normal(0, 0.05)
    r["cues"]["s_peak_hz_median"] = float(np.exp(8.7 + (0.2 if truth == "F" else 0) + rng.normal(0, 0.2)))
    r["cues"]["vowel_dispersion"] = 0.37 + rng.normal(0, 0.03)
    r["dsp"] = {"weight": {"h1h2_star_db": float(rng.normal(3, 2)), "cpps_praat_vowels_db": float(rng.normal(12, 2))}}
    r["kind"] = kind
    r["version"] = {"scale_method": scale_method}
    r["meta"].update(extra)
    return r


def _emb(sex, rng):
    v = rng.normal(size=192)
    v[0] += 3.0 if sex == "F" else -3.0
    return v


def _dump(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def make_world(root):
    """Repo tree with dev and locked synthetic tables (v T), embeddings, EARS, SAA and PTMV synthetic files. Returns (paths, dirs)."""
    rng = np.random.default_rng(RNG_SEED)
    for d in ("data/cues", "data/splits", "data/validation", "bench/m3", "ext", "emb"):
        os.makedirs(os.path.join(root, d), exist_ok=True)
    spk = {"ls": [], "cv": []}
    rows = {"librispeech": [], "vctk": [], "commonvoice": []}
    emb = {"librispeech": [], "vctk": [], "commonvoice": []}
    plan = {"librispeech": (80, 30), "vctk": (20, 4), "commonvoice": (60, 20)}
    for c, (n_dev, n_test) in plan.items():
        for i in range(n_dev + n_test):
            sex = "F" if i % 2 == 0 else "M"
            sid = "%s%03d" % (c[:2], i)
            fold = str(i % 5) if i < n_dev else "test"
            r = _row(c, sid, sex, rng, kind="speaker")
            if c == "librispeech":
                r["libritts_p_sum"] = (7 if sex == "F" else -7) + int(rng.integers(-2, 3))
            rows[c].append(r)
            emb[c].append({"corpus": c, "speaker": sid, "n_utts": 20, "embedding": [float(x) for x in _emb(sex, rng)]})
            spk["cv" if c == "commonvoice" else "ls"].append({"corpus": c, "speaker": sid, "label": sex, "fold": int(fold) if fold.isdigit() else fold})
    for c, r in rows.items():
        _dump(os.path.join(root, "data/cues/%s.speakers.vT.jsonl" % c), r)
        _dump(os.path.join(root, "emb/%s.embeddings.vT.jsonl" % c), emb[c])
    json.dump({"speakers": spk["ls"]}, open(os.path.join(root, "data/splits/m3_speakers.json"), "w"))
    json.dump({"speakers": spk["cv"]}, open(os.path.join(root, "data/splits/m3_speakers_commonvoice.json"), "w"))
    for fn in os.listdir(HERE):
        if fn.endswith(".py") or fn == "config.json":
            shutil.copy(os.path.join(HERE, fn), os.path.join(root, "bench/m3", fn))
    cfg = json.load(open(os.path.join(root, "bench/m3/config.json")))
    cfg["bootstrap_fits"] = 3
    cfg["group_bootstrap"] = 20
    json.dump(cfg, open(os.path.join(root, "bench/m3/config.json"), "w"), indent=1)
    # EARS: 24 speakers (+2 not F/M); one extraction per style (speaker line pooled over that style + 2 per-file lines), plus all-styles pooled
    ears = {st: [] for st in ("regular", "highpitch", "lowpitch", "all")}
    ears_emb = []
    ages = ["18-25", "26-35", "36-45", "46-55", "56-65"]
    shifts = {"regular": 0.0, "highpitch": 4.0, "lowpitch": -4.0}
    for i in range(26):
        sex = "F" if i % 2 == 0 else "M"
        other = i >= 24
        sid = "p%03d" % (i + 1)
        meta = dict(sex="O" if other else sex, report="no" if other else "yes", gender_ears="prefer not to answer" if other else "x", age=ages[i % 5])
        for st in ("regular", "highpitch", "lowpitch"):
            sp = _row("ears", sid, sex, rng, kind="speaker", **meta)
            sp["cues"]["f0g_median_st_re100"] += shifts[st]
            ears[st].append(sp)
            for part in ("01", "02"):
                u = _row("ears", sid, sex, rng, kind="utterance", **dict(meta, style=st, part=part))
                u["cues"]["f0g_median_st_re100"] += shifts[st]
                u["utt"] = "rainbow_%s_%s" % (part, st)
                ears[st].append(u)
                ears["all"].append(u)
        ears["all"].append(_row("ears", sid, sex, rng, kind="speaker", **meta))
        ears_emb.append({"corpus": "ears", "speaker": sid, "n_utts": 8, "embedding": [float(x) for x in _emb(sex, rng)]})
    for st, rows_ in ears.items():
        _dump(os.path.join(root, "ext/ears_%s/cues-ears-%s-0.jsonl" % (st, st)), rows_)
    _dump(os.path.join(root, "ext/ears_emb/emb-ears-0.jsonl"), ears_emb)
    # SAA: 40 listed speakers (+3 unlisted lines), sex F/M, half English
    lst, saa, saa_emb = {}, [], []
    for i in range(40):
        sex = "F" if i % 2 == 0 else "M"
        sid = "%016x" % (0xabc000 + i)
        lst[sid] = {"age_band": "18-29", "l1": "english" if i % 2 == 0 or i % 3 == 0 else ("spanish" if i % 5 else "arabic"), "sex": sex}
        lst[sid]["l1_english"] = "yes" if lst[sid]["l1"] == "english" else "no"
        saa.append(_row("saa", sid, sex, rng, kind="speaker", sex=sex))
        saa_emb.append({"corpus": "saa", "speaker": sid, "n_utts": 1, "embedding": [float(x) for x in _emb(sex, rng)]})
    for j in range(3):
        saa.append(_row("saa", "ff%014x" % j, "F", rng, kind="speaker", sex="F"))
    json.dump({"speakers": lst, "id": "t", "rule": "t"}, open(os.path.join(root, "bench/m3/saa_frozen_list.json"), "w"))
    _dump(os.path.join(root, "ext/saa/cues-saa-0.jsonl"), saa)
    _dump(os.path.join(root, "ext/saa_emb/emb-saa-0.jsonl"), saa_emb)
    # PTMV: 6 non-binary, 4 other (so "other" is under 5)
    ptmv = [_row("ptmv", "pt%014x" % i, "F", rng, kind="speaker", sex="?", group="nonbinary" if i < 6 else "other") for i in range(10)]
    _dump(os.path.join(root, "ext/ptmv/ptmv_all_0of1-m2.jsonl"), ptmv)
    p = data.Paths(repo=root, m3_dir=os.path.join(root, "bench/m3"))
    p.embeddings = os.path.join(root, "emb")
    return p


def freeze_world(p):
    import run

    import contextlib
    import io

    with Env(None), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        run.main(["freeze", "--version", "vT", "--emb-dir", p.embeddings, "--workers", "1"], paths=p)


def score_args(root, tests="1,2,3,6", out=None):
    return ["score-locked", "--version", "vT", "--locked", "--emb-dir", os.path.join(root, "emb"), "--tests", tests,
            "--ears-cues", os.path.join(root, "ext/ears_regular"), "--ears-cues-highpitch", os.path.join(root, "ext/ears_highpitch"),
            "--ears-cues-lowpitch", os.path.join(root, "ext/ears_lowpitch"), "--ears-cues-all", os.path.join(root, "ext/ears_all"), "--ears-emb", os.path.join(root, "ext/ears_emb"),
            "--saa-cues", os.path.join(root, "ext/saa"), "--saa-emb", os.path.join(root, "ext/saa_emb"),
            "--ptmv-cues", os.path.join(root, "ext/ptmv"), "--ptmv-out", out or os.path.join(tempfile.gettempdir(), "m3_ptmv_out_test")]


_WORLD = {}


def world():
    """One frozen synthetic world per test run (fitting takes a few seconds)."""
    if not _WORLD:
        root = tempfile.mkdtemp()
        p = make_world(root)
        freeze_world(p)
        _WORLD.update(root=root, p=p)
        atexit.register(shutil.rmtree, root, True)
    return _WORLD["root"], _WORLD["p"]


def fresh_copy():
    """A copy of the frozen world with no reports (so that score-once state is per test)."""
    root, _ = world()
    r2 = tempfile.mkdtemp()
    shutil.rmtree(r2)
    shutil.copytree(root, r2)
    p = data.Paths(repo=r2, m3_dir=os.path.join(r2, "bench/m3"))
    p.embeddings = os.path.join(r2, "emb")
    return r2, p


# ---------- tests ----------
def test_freeze_hashes_the_challenger_head_and_new_code():
    root, p = world()
    fr = json.load(open(p.frozen))
    assert fr["params_challenger_sha256"] == freeze.sha256_file(os.path.join(p.m3, freeze.PARAMS_CHALLENGER_NAME))
    for f in ("challenger.py", "external.py", "score_locked.py", "compare.py"):
        assert f in fr["code_sha256"], f
    assert "saa_frozen_list.json" in fr["data_sha256"]
    head = json.load(open(os.path.join(p.m3, freeze.PARAMS_CHALLENGER_NAME)))
    assert head["penalty"] == 0.01 and head["embedding_dim"] == 192 and head["n"] == 80 + 20 + 60
    assert freeze.verify_frozen(p) == []


def test_every_frozen_file_closes_the_locked_path():
    r, p = fresh_copy()
    try:
        with Env("1"):
            assert freeze.verify_frozen(p) == []
            for name in ("challenger.py", "external.py", "score_locked.py", "compare.py", freeze.PARAMS_CHALLENGER_NAME, "saa_frozen_list.json", freeze.PARAMS_VQ_NAME):
                path = os.path.join(p.m3, name)
                old = open(path, "rb").read()
                with open(path, "ab") as f:
                    f.write(b" ")
                try:
                    data.check_locked_allowed(p, True)
                    raise AssertionError("allowed with %s changed" % name)
                except data.LockedDataError:
                    pass
                open(path, "wb").write(old)
            data.check_locked_allowed(p, True)
    finally:
        shutil.rmtree(r)


def test_external_loaders_refuse_without_the_full_guard():
    r, p = fresh_copy()
    try:
        calls = [lambda **k: external.load_ears(os.path.join(r, "ext/ears_regular"), p, **k), lambda **k: external.load_saa(os.path.join(r, "ext/saa"), p, **k),
                 lambda **k: external.load_ptmv(os.path.join(r, "ext/ptmv"), p, **k), lambda **k: external.load_embeddings(os.path.join(r, "ext/saa_emb"), [], "saa", p, **k)]
        for fn in calls:
            with Env("1"):
                try:
                    fn(locked=False)  # no dev mode exists for external sets, even with the environment variable
                    raise AssertionError("external read allowed with locked=False")
                except data.LockedDataError as e:
                    assert "locked=True" in str(e)
            for env in (None, "0"):
                with Env(env):
                    try:
                        fn(locked=True)
                        raise AssertionError("external read allowed with M3_LOCKED_OK=%r" % env)
                    except data.LockedDataError as e:
                        assert "M3_LOCKED_OK" in str(e)
            os.rename(p.frozen, p.frozen + ".x")
            with Env("1"):
                try:
                    fn(locked=True)
                    raise AssertionError("external read allowed without FROZEN.json")
                except data.LockedDataError:
                    pass
            os.rename(p.frozen + ".x", p.frozen)
            with Env("1"):
                fn(locked=True)  # fully authorised: reads
    finally:
        shutil.rmtree(r)


def test_challenger_scoring_is_guarded():
    r, p = fresh_copy()
    try:
        X = np.random.default_rng(0).normal(size=(3, 192))
        for env, locked in ((None, True), ("1", False)):
            with Env(env):
                try:
                    challenger.score_frozen(p, X, locked)
                    raise AssertionError("challenger scored without authorisation")
                except data.LockedDataError:
                    pass
        with Env("1"):
            q = challenger.score_frozen(p, X, True)
            assert q.shape == (3,) and np.all((q > 0) & (q < 1))
            with open(os.path.join(p.m3, freeze.PARAMS_CHALLENGER_NAME), "a") as f:
                f.write(" ")
            try:
                challenger.score_frozen(p, X, True)
                raise AssertionError("scored with a changed head")
            except data.LockedDataError as e:
                assert "params_challenger_sha256" in str(e)
    finally:
        shutil.rmtree(r)


def test_frozen_head_uses_dev_rows_only():
    import pandas as pd

    df = pd.DataFrame({"fold": ["0", "test"], "label": [1, 0]})
    try:
        challenger.fit_frozen(df, np.zeros((2, 192)))
        raise AssertionError("fitted on a locked row")
    except ValueError:
        pass


def test_scale_method_1_cues_are_refused():
    r, p = fresh_copy()
    try:
        bad = os.path.join(r, "ext/saa_m1")
        rows = [json.loads(l) for l in open(os.path.join(r, "ext/saa/cues-saa-0.jsonl"))]
        for x in rows:
            x["version"]["scale_method"] = 1
        _dump(os.path.join(bad, "c.jsonl"), rows)
        with Env("1"):
            try:
                external.load_saa(bad, p, True)
                raise AssertionError("method 1 accepted")
            except external.ExternalDataError as e:
                assert "scale method" in str(e)
    finally:
        shutil.rmtree(r)


def test_ears_loader_counts_age_merge_and_styles():
    r, p = fresh_copy()
    try:
        with Env("1"):
            E = external.load_ears(os.path.join(r, "ext/ears_regular"), p, True, style="regular")
            c = E["counts"]
            assert c["scored"] == 24 and c["not_scored"] == 2 and c["speaker_failed"] == 0
            assert len(E["speakers"]) == 24 and "utts" not in E
            assert c["styles_present"] == ["regular"] and c["utt_files"] == 26 * 2
            assert all(x["meta"]["sex"] in "FM" for x in E["speakers"])
            # the other styles share the primary view's age map
            H = external.load_ears(os.path.join(r, "ext/ears_highpitch"), p, True, style="highpitch", age_map=E["age_map"])
            assert [x["meta"]["age"] for x in H["speakers"]] == [x["meta"]["age"] for x in E["speakers"]]
            # all-styles pooled lines: no style asserted, all three present in the per-file lines
            A = external.load_ears(os.path.join(r, "ext/ears_all"), p, True)
            assert A["counts"]["styles_present"] == ["highpitch", "lowpitch", "regular"] and A["counts"]["scored"] == 24
            # a folder of another style cannot pass for the one asked for
            for folder, st in (("ext/ears_highpitch", "regular"), ("ext/ears_all", "regular"), ("ext/ears_regular", "lowpitch")):
                try:
                    external.load_ears(os.path.join(r, folder), p, True, style=st)
                    raise AssertionError("%s accepted as %s" % (folder, st))
                except external.ExternalDataError as e:
                    assert "another style" in str(e)
            try:
                external.load_ears(os.path.join(r, "ext/ears_regular"), p, True, style="shouting")
                raise AssertionError("unknown style accepted")
            except external.ExternalDataError:
                pass
    finally:
        shutil.rmtree(r)


def test_ears_age_merge_rule_on_the_published_counts():
    # men per band 14/10/10/4/5/0 (docs/research/m3-external-sets.md): 66-75 (0) goes into 56-65, then 46-55 (4) into the older band
    ages, sexes = [], []
    for band, n in zip(("18-25", "26-35", "36-45", "46-55", "56-65", "66-75"), (14, 10, 10, 4, 5, 0)):
        ages += [band] * n
        sexes += ["M"] * n
    for band, n in zip(("18-25", "26-35", "36-45", "46-55", "56-65", "66-75"), (14, 13, 7, 14, 10, 2)):
        ages += [band] * n
        sexes += ["F"] * n
    m = external.ears_age_map(ages, sexes)
    assert m == {"18-25": "18-25", "26-35": "26-35", "36-45": "36-45", "46-55": "46-75", "56-65": "46-75", "66-75": "46-75"}, m
    # every band already has 5 or more men: nothing merges
    m2 = external.ears_age_map(["18-25"] * 5 + ["26-35"] * 5, ["M"] * 10)  # the empty older bands merge together; the two full bands stay
    assert m2["18-25"] == "18-25" and m2["26-35"] != "18-35"


def test_saa_loader_uses_only_the_frozen_list_and_checks_sex():
    r, p = fresh_copy()
    try:
        with Env("1"):
            S = external.load_saa(os.path.join(r, "ext/saa"), p, True)
            assert S["counts"]["scored"] == 40 and S["counts"]["not_in_list"] == 3 and S["counts"]["list_without_cue_line"] == 0
            df = external.build_frame(S["speakers"], json.load(open(os.path.join(p.m3, "config.json"))))
            assert set(df["l1_family"]) <= {"english", "romance", "semitic", "other"} and df["english_l1"].sum() > 0
            # a cue line that disagrees with the frozen list on sex is an error, not a silent relabel
            rows = [json.loads(l) for l in open(os.path.join(r, "ext/saa/cues-saa-0.jsonl"))]
            rows[0]["meta"]["sex"] = "M" if rows[0]["meta"]["sex"] == "F" else "F"
            _dump(os.path.join(r, "ext/saa_bad/c.jsonl"), rows)
            try:
                external.load_saa(os.path.join(r, "ext/saa_bad"), p, True)
                raise AssertionError("sex disagreement accepted")
            except external.ExternalDataError as e:
                assert "sex" in str(e)
    finally:
        shutil.rmtree(r)


def test_saa_l1_family_mapping():
    assert external.l1_family("English") == "english"
    assert external.l1_family("spanish") == "romance" and external.l1_family("farsi") == "iranian" and external.l1_family("zzz") == "other"
    lst = json.load(open(os.path.join(HERE, "saa_frozen_list.json")))["speakers"]
    langs = {v["l1"] for v in lst.values()}
    assert sum(external.l1_family(x) == "other" for x in langs) < len(langs) * 0.35  # most strings of the real list are mapped
    seen = {}
    for fam, ls in external.SAA_FAMILIES.items():
        for l in ls:
            assert seen.setdefault(l, fam) == fam, "%s is in two families" % l


def test_score_once_refusal_and_order():
    r, p = fresh_copy()
    try:
        import run

        out = tempfile.mkdtemp()
        with Env("1"):
            # order: test 2 alone first is refused (test 1 has no report)
            try:
                run.main(score_args(r, "2", out), paths=p)
                raise AssertionError("test 2 ran before test 1")
            except score_locked.OrderError:
                pass
            assert not os.path.exists(p.locked_results) or not os.listdir(p.locked_results)
            run.main(score_args(r, "1", out), paths=p)
            t1 = os.path.join(p.locked_results, "test1_locked_fold.txt")
            text = open(t1).read()
            first = text
            try:
                run.main(score_args(r, "1", out), paths=p)
                raise AssertionError("test 1 overwritten")
            except score_locked.ScoreOnceError:
                pass
            assert open(t1).read() == first
            # a second run that lists test 1 together with test 2 is refused up front and writes nothing
            try:
                run.main(score_args(r, "1,2", out), paths=p)
                raise AssertionError("re-ran test 1")
            except score_locked.ScoreOnceError:
                pass
            assert not os.path.exists(os.path.join(p.locked_results, "test2_ears.txt"))
            # direct exclusive write also refuses
            try:
                score_locked.write_once(t1, "x")
                raise AssertionError
            except score_locked.ScoreOnceError:
                pass
        shutil.rmtree(out)
    finally:
        shutil.rmtree(r)


def test_test4_stub_refuses():
    for fn in (lambda: score_locked.score_test4(), lambda: score_locked.parse_tests("1,4")):
        try:
            fn()
            raise AssertionError("test 4 ran")
        except score_locked.Test4Refused:
            pass
    assert score_locked.parse_tests("6,2,1") == ("1", "2", "6")


def test_score_locked_refused_without_locked_flag_or_authorisation():
    r, p = fresh_copy()
    try:
        import run

        args = score_args(r, "1")
        with Env("1"):
            try:
                run.main([a for a in args if a != "--locked"], paths=p)
                raise AssertionError("ran without --locked")
            except data.LockedDataError:
                pass
        with Env(None):
            try:
                run.main(args, paths=p)
                raise AssertionError("ran without M3_LOCKED_OK")
            except data.LockedDataError:
                pass
        assert not os.path.exists(p.locked_results)
    finally:
        shutil.rmtree(r)


def test_full_run_reports_aggregates_only_and_logs_frozen_sha():
    r, p = fresh_copy()
    out = tempfile.mkdtemp()
    try:
        import run

        with Env("1"):
            run.main(score_args(r, out=out), paths=p)
        sha = freeze.sha256_file(p.frozen)
        names = sorted(os.listdir(p.locked_results))
        assert names == ["test1_locked_fold.txt", "test2_ears.txt", "test3_saa.txt", "test6_ptmv.done.json"], names
        ids = set()
        for d in ("librispeech", "vctk", "commonvoice"):
            ids |= {json.loads(l)["speaker"] for l in open(os.path.join(r, "data/cues/%s.speakers.vT.jsonl" % d))}
        ids |= {json.loads(l)["speaker"] for l in open(os.path.join(r, "ext/saa/cues-saa-0.jsonl"))}
        ids |= {json.loads(l)["speaker"] for l in open(os.path.join(r, "ext/ptmv/ptmv_all_0of1-m2.jsonl"))}
        ids |= {"p%03d" % i for i in range(1, 27)}
        for n in names[:3]:
            t = open(os.path.join(p.locked_results, n)).read()
            assert "FROZEN.json sha256 " + sha in t, n
            assert "summary: " in t
            for i in ids:  # no speaker id anywhere
                assert i not in t, (n, i)
        t1 = open(os.path.join(p.locked_results, "test1_locked_fold.txt")).read()
        assert "count only" in t1 and "Sensitivity fits" in t1 and "section 8 rule" in t1 and "LibriTTS-P graded" in t1 and "M3c" in t1
        t2 = open(os.path.join(p.locked_results, "test2_ears.txt")).read()
        assert "plan 106 rule" in t2 and "ECE bar" in t2 and "highpitch minus regular" in t2 and "lowpitch minus regular" in t2
        assert "regular style pooled per speaker [primary]" in t2 and "SENSITIVITY (not the primary view): all seven styles pooled" in t2
        assert "[secondary]" not in t2 and "View: pooled" not in t2 and "cues-highpitch/" in t2 and "emb-regular/" in t2
        s2 = json.loads([l for l in t2.splitlines() if l.startswith("summary: ")][0][len("summary: "):])
        assert s2["view"] == "regular_pooled" and set(s2["style_delta_median"]) == {"highpitch", "lowpitch"} and "sensitivity_all_styles" in s2
        assert "Speakers not F or M, not reported (fewer than 5): 2" in t2
        t3 = open(os.path.join(p.locked_results, "test3_saa.txt")).read()
        assert "English-L1 speakers" in t3 and "L1 family" in t3
        # PTMV: report outside the checkout, marker without numbers, groups under 5 not reported, nothing per speaker
        marker = json.load(open(os.path.join(p.locked_results, "test6_ptmv.done.json")))
        assert set(marker) == {"frozen_sha256", "report_written_outside_checkout", "test"} and marker["frozen_sha256"] == sha
        t6 = open(os.path.join(out, "test6_ptmv.txt")).read()
        assert "FROZEN.json sha256 " + sha in t6 and "not reported (fewer than 5)" in t6 and "n= 6" in t6
        for i in ids:
            assert i not in t6
        # a second run of any test is refused
        with Env("1"):
            try:
                run.main(score_args(r, out=out), paths=p)
                raise AssertionError("second run allowed")
            except score_locked.ScoreOnceError:
                pass
    finally:
        shutil.rmtree(r)
        shutil.rmtree(out)


def test_ptmv_output_must_be_outside_the_checkout():
    r, p = fresh_copy()
    try:
        import run

        with Env("1"):
            try:
                run.main(score_args(r, "1,2,3,6", os.path.join(r, "results_here")), paths=p)
                raise AssertionError("PTMV output inside the checkout accepted")
            except ValueError as e:
                assert "outside the checkout" in str(e)
        assert not os.path.exists(p.locked_results)  # refused before any test ran
    finally:
        shutil.rmtree(r)


def test_vq_rule_and_ece_flag_logic():
    base = dict(d_ll=-0.02, d_ll_ci=(-0.04, -0.005), d_ece=0.0, d_ece_ci=(-0.01, 0.005), B=10)
    assert score_locked.vq_rule(base)["adopted"] is True
    assert score_locked.vq_rule(dict(base, d_ll_ci=(-0.04, 0.001)))["adopted"] is False  # CI crosses 0
    assert score_locked.vq_rule(dict(base, d_ece_ci=(-0.01, 0.02)))["adopted"] is False  # hurts calibration
    assert score_locked.ECE_BAR_EARS == 0.10


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("ok   ", name)
            except Exception:  # noqa: BLE001
                fails += 1
                import traceback

                print("FAIL ", name)
                traceback.print_exc()
    shutil.rmtree(_WORLD.get("root", "/nonexistent"), ignore_errors=True)
    print("%d failed" % fails)
    sys.exit(1 if fails else 0)
