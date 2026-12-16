"""Tests for the M3 core code. Run: python3 -I bench/m3/test_m3.py   (or pytest bench/m3). Synthetic data only; no repository table is read."""
import json
import math
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from m3 import data, evaluate, features, freeze, metrics, model  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "config.json")))
# The recovery tests need a design with corpus offsets; the selected config (round 2) has none, so they pin the offset structure here.
CFG["corpus_effect_cues"] = ["f0_sd", "ln_speak", "vdisp"]
CFG["eps_prior_mean"] = dict(CFG["eps_prior_mean"], vctk=0.01, commonvoice=0.01)


# ---------- synthetic tree ----------
def speaker_row(corpus, sid, sex, f0=5.0, frames=5000, scale=1.0, ci=(0.95, 1.05), age="twenties"):
    cues = {"f0g_median_st_re100": f0, "f0g_p90_st_re100": f0 + 5, "f0g_sd_st": 3.5, "f0g_median_hz": 100 * 2 ** (f0 / 12),
            "f0g_uncensored_frames": frames, "f0g_hum_frac": 0.0, "scale": scale, "scale_ci95": list(ci), "f2_norm_median": 0.0,
            "s_peak_hz_median": 5000.0, "s_cog_hz_median": 5500.0, "s_peak_edge_frac": 0.1, "vowel_dispersion": 0.37}
    return {"corpus": corpus, "speaker": sid, "status": "ok", "cues": cues, "quality": {"snr_db": 20.0},
            "meta": {"sex": sex, "age": age, "accents": "United States English"}}


def make_tree(root, with_frozen_dir=True):
    """Tiny repo tree: dev folds 0-1, one locked 'test' speaker per corpus, one excluded speaker."""
    for d in ("data/cues", "data/splits", "data/validation", "bench/m3"):
        os.makedirs(os.path.join(root, d), exist_ok=True)
    spk = {"librispeech": [], "commonvoice": []}
    rows = {"librispeech": [], "vctk": [], "commonvoice": []}
    plan = [("librispeech", "10", "F", "0"), ("librispeech", "11", "M", "1"), ("librispeech", "12", "F", "test"),
            ("librispeech", "13", "M", "excluded"), ("vctk", "p1", "F", "0"), ("vctk", "p2", "M", "test"),
            ("commonvoice", "aa", "F", "1"), ("commonvoice", "bb", "M", "test"), ("commonvoice", "cc", "M", "0")]
    for c, sid, sex, fold in plan:
        rows[c].append(speaker_row(c, sid, sex))
        (spk["commonvoice"] if c == "commonvoice" else spk["librispeech"]).append(
            {"corpus": c, "speaker": sid, "label": sex, "fold": int(fold) if fold.isdigit() else fold})
    for c, r in rows.items():
        with open(os.path.join(root, "data/cues/%s.speakers.vT.jsonl" % c), "w") as f:
            for x in r:
                f.write(json.dumps(x) + "\n")
    json.dump({"speakers": spk["librispeech"]}, open(os.path.join(root, "data/splits/m3_speakers.json"), "w"))
    json.dump({"speakers": spk["commonvoice"]}, open(os.path.join(root, "data/splits/m3_speakers_commonvoice.json"), "w"))
    json.dump({"cue_blanks": {"librispeech/10": {"cues": ["s_peak_hz_median", "s_cog_hz_median", "s_peak_edge_frac"], "reason": "t"}}},
              open(os.path.join(root, "data/validation/exclusions.json"), "w"))
    json.dump({"cues": ["s_cog_hz_median", "s_peak_hz_median"], "speakers": ["commonvoice/aa"]},
              open(os.path.join(root, "data/validation/band_limited_commonvoice.json"), "w"))
    for fn in os.listdir(HERE):
        if fn.endswith(".py") or fn == "config.json":
            shutil.copy(os.path.join(HERE, fn), os.path.join(root, "bench/m3", fn))
    return data.Paths(repo=root, m3_dir=os.path.join(root, "bench/m3"))


class Env:
    """Set or clear M3_LOCKED_OK for a block."""

    def __init__(self, val):
        self.val = val

    def __enter__(self):
        self.old = os.environ.get("M3_LOCKED_OK")
        if self.val is None:
            os.environ.pop("M3_LOCKED_OK", None)
        else:
            os.environ["M3_LOCKED_OK"] = self.val

    def __exit__(self, *a):
        if self.old is None:
            os.environ.pop("M3_LOCKED_OK", None)
        else:
            os.environ["M3_LOCKED_OK"] = self.old


def synthetic_df(n_per=1500, seed=1, miss=0.1):
    """Two classes, three corpora; true means/covariances and corpus offsets known (see test_fit_recovers)."""
    rng = np.random.default_rng(seed)
    cues = CFG["cues"]
    d = len(cues)
    mu = {"F": np.array([12, 16, 3.4, 0.08, 0.07, 8.7, 0.38]), "M": np.array([3, 8, 3.6, -0.08, -0.08, 8.5, 0.36])}
    sd = np.array([2.5, 2.5, 0.8, 0.06, 0.06, 0.25, 0.03])
    A = rng.standard_normal((d, d)) * 0.25 + np.eye(d)
    R = A @ A.T
    R = R / np.sqrt(np.outer(np.diag(R), np.diag(R)))
    cov = R * np.outer(sd, sd)
    eff = np.array([c in CFG["corpus_effect_cues"] for c in cues])
    off = {"A": np.array([0, 0, 0.5, 0, 0, 0.1, 0.02]), "B": np.array([0, 0, -0.5, 0, 0, -0.1, -0.02]), "C": np.zeros(d)}
    rows = []
    for c in off:
        for lab, name in ((1, "F"), (0, "M")):
            x = rng.multivariate_normal(mu[name] + off[c], cov, n_per)
            v = np.full(n_per, 0.03**2)
            j = cues.index("ln_s")
            x[:, j] += rng.standard_normal(n_per) * np.sqrt(v)
            df = pd.DataFrame(x, columns=cues)
            df["v_ln_s"] = v
            df["corpus"], df["label"], df["fold"] = c, lab, "0"
            rows.append(df)
    df = pd.concat(rows, ignore_index=True)
    df["label_name"] = np.where(df["label"] == 1, "F", "M")
    mask = rng.random(len(df)) < miss
    df.loc[mask, "ln_speak"] = np.nan
    df.loc[rng.random(len(df)) < miss, "vdisp"] = np.nan
    return df, mu, off, cov


# ---------- guard ----------
def test_guard_dev_only_and_locked_refusals():
    root = tempfile.mkdtemp()
    try:
        p = make_tree(root)
        with Env(None):
            rows = data.load_rows("vT", paths=p)
            ids = sorted((r["corpus"], r["speaker"]) for r in rows)
            assert ids == [("commonvoice", "aa"), ("commonvoice", "cc"), ("librispeech", "10"), ("librispeech", "11"), ("vctk", "p1")], ids
            assert all(r["_fold"] in "01234" for r in rows)  # no test, no excluded
            # locked flag alone: refused
            for env in (None, "0", "yes"):
                with Env(env):
                    try:
                        data.load_rows("vT", locked=True, paths=p)
                        raise AssertionError("locked read allowed with M3_LOCKED_OK=%r" % env)
                    except data.LockedDataError:
                        pass
        # env var alone (no locked flag): still dev only
        with Env("1"):
            rows = data.load_rows("vT", paths=p)
            assert all(r["_fold"] != "test" for r in rows)
            # both given but no FROZEN.json: refused
            try:
                data.load_rows("vT", locked=True, paths=p)
                raise AssertionError("locked read allowed without FROZEN.json")
            except data.LockedDataError as e:
                assert "FROZEN.json" in str(e)
    finally:
        shutil.rmtree(root)


def test_guard_frozen_match_and_mismatch():
    root = tempfile.mkdtemp()
    try:
        p = make_tree(root)
        cfg = json.load(open(os.path.join(p.m3, "config.json")))
        cfg["bootstrap_fits"] = 2
        df, *_ = synthetic_df(n_per=150)
        m = model.fit_model(df, cfg, intervals=True)
        json.dump(cfg, open(os.path.join(p.m3, "config.json"), "w"), indent=1)
        freeze.freeze(p, m, "vT")
        assert freeze.verify_frozen(p) == []
        with Env("1"):
            rows = data.load_rows("vT", locked=True, paths=p)
            assert sorted(r["speaker"] for r in rows) == ["12", "bb", "p2"]
            assert all(r["_fold"] == "test" for r in rows)
            # change the config: refused
            c2 = dict(cfg, ridge=0.5)
            json.dump(c2, open(os.path.join(p.m3, "config.json"), "w"))
            for _ in range(1):
                try:
                    data.load_rows("vT", locked=True, paths=p)
                    raise AssertionError("allowed with changed config")
                except data.LockedDataError as e:
                    assert "config_sha256" in str(e)
            json.dump(cfg, open(os.path.join(p.m3, "config.json"), "w"), indent=1)
            assert freeze.verify_frozen(p) == []
            # change a code file: refused
            with open(os.path.join(p.m3, "metrics.py"), "a") as f:
                f.write("\n# edit\n")
            try:
                data.load_rows("vT", locked=True, paths=p)
                raise AssertionError("allowed with changed code")
            except data.LockedDataError as e:
                assert "code_sha256" in str(e)
            shutil.copy(os.path.join(HERE, "metrics.py"), os.path.join(p.m3, "metrics.py"))
            # change the fitted parameters: refused
            with open(os.path.join(p.m3, freeze.PARAMS_NAME), "a") as f:
                f.write(" ")
            try:
                data.load_rows("vT", locked=True, paths=p)
                raise AssertionError("allowed with changed parameters")
            except data.LockedDataError as e:
                assert "params_sha256" in str(e)
    finally:
        shutil.rmtree(root)


def test_cli_rejects_locked_for_dev_commands():
    sys.path.insert(0, HERE)
    import run

    try:
        run.main(["dev", "--version", "vT", "--locked"])
        raise AssertionError("dev accepted --locked")
    except SystemExit as e:
        assert e.code == 2


def test_cli_score_locked_refused_without_authorisation():
    root = tempfile.mkdtemp()
    try:
        p = make_tree(root)
        sys.path.insert(0, HERE)
        import run

        with Env("1"):  # env var alone, flag alone and no FROZEN.json: all refused
            try:
                run.main(["score-locked", "--version", "vT", "--locked"], paths=p)
                raise AssertionError("score-locked ran without FROZEN.json")
            except data.LockedDataError:
                pass
        with Env(None):
            try:
                run.main(["score-locked", "--version", "vT"], paths=p)  # no --locked: dev rows would be scored; needs frozen params
                raise AssertionError("score-locked ran")
            except (FileNotFoundError, data.LockedDataError):
                pass
    finally:
        shutil.rmtree(root)


# ---------- features ----------
def test_features_tiny_table():
    root = tempfile.mkdtemp()
    try:
        p = make_tree(root)
        rows = data.load_rows("vT", paths=p)
        # a speaker with too little voicing, and one with a degenerate CI
        extra = speaker_row("vctk", "p9", "M", frames=199, scale=1.2, ci=(1.0, 1.0))
        extra["_fold"], extra["_blanks"] = "2", set()
        rows.append(extra)
        df = features.build_features(rows, CFG).set_index("speaker")
        assert df.loc["10", "label"] == 1 and df.loc["11", "label"] == 0
        assert math.isclose(df.loc["10", "ln_s"], 0.0, abs_tol=1e-12)  # scale 1
        want = ((math.log(1.05) - math.log(0.95)) / (2 * 1.959963984540054)) ** 2
        assert math.isclose(df.loc["10", "v_ln_s"], want, rel_tol=1e-9)
        # /s/ blank rules: exclusions cue_blanks (librispeech/10) and the Common Voice band-limited list (commonvoice/aa)
        assert math.isnan(df.loc["10", "ln_speak"]) and math.isnan(df.loc["aa", "ln_speak"])
        assert math.isclose(df.loc["11", "ln_speak"], math.log(5000.0))
        # F0 needs 2 s of uncensored voicing = 200 frames of 10 ms
        assert math.isnan(df.loc["p9", "f0_med"]) and math.isnan(df.loc["p9", "f0_sd"])
        assert df.loc["p9", "f0_band"] == "missing"
        assert not math.isnan(df.loc["p9", "ln_s"])
        assert df.loc["p9", "v_ln_s"] == 0.0  # zero-width CI is a zero variance; ln s itself is kept
        assert df.loc["11", "age_band"] == "twenties" and df.loc["11", "snr_band"] == "15-25 dB"
        assert df.loc["11", "f0_band"] == "<145 Hz"  # fixture median 100 * 2^(5/12) = 133.5 Hz
        # variance of an unusable CI falls back to the corpus median (decision D5)
        r2 = speaker_row("vctk", "p8", "F", ci=(0, 1))
        r2["_fold"], r2["_blanks"] = "2", set()
        d2 = features.build_features(rows + [r2], CFG).set_index("speaker")
        assert d2.loc["p8", "v_ln_s"] == d2[(d2.corpus == "vctk") & (d2.index != "p8")]["v_ln_s"].median()
    finally:
        shutil.rmtree(root)


# ---------- model ----------
def test_fit_recovers_known_parameters():
    df, mu, off, cov = synthetic_df()
    cfg = dict(CFG)
    m = model.fit_em(df, cfg, {c: 0.0 for c in "ABC"})
    est = m.mu * m.scale + m.center
    sd = np.sqrt(np.diag(cov))
    for k, name in enumerate(("F", "M")):
        # offsets sum to zero over corpora in the fit; the synthetic ones also do (A + B + C = 0)
        err = np.abs(est[k] - mu[name]) / sd
        assert err.max() < 0.08, (name, err)
    ci = m.corpora.index
    for c in "AB":
        e = m.delta[ci(c)] * m.scale
        sdv = np.sqrt(np.diag(cov))
        assert np.all(np.abs(e - off[c]) / sdv < 0.1), (c, e, off[c])
    # offsets only on the corpus-effect cues
    assert np.all(m.delta[:, ~m.effect_mask] == 0)
    # covariance recovered (deconvolved from the ln s measurement noise), in correlation terms
    S = m.sigma[0] * np.outer(m.scale, m.scale)
    assert np.abs(S - cov).max() / np.abs(cov).max() < 0.1
    # posterior agrees with the true one on a draw of new speakers
    from scipy.stats import multivariate_normal as mvn

    new, *_ = synthetic_df(n_per=200, seed=7, miss=0.0)
    new["v_ln_s"] = 0.03**2
    p = model.p_female_true(m, new)
    cue_cols = CFG["cues"]
    X = new[cue_cols].to_numpy()
    offs = np.vstack([off[c] for c in new["corpus"]])
    cn = cov.copy()
    cn[3, 3] += 0.03**2
    lf = mvn.logpdf(X - offs, mu["F"], cn)
    lm = mvn.logpdf(X - offs, mu["M"], cn)
    pt = 1 / (1 + np.exp(lm - lf))
    assert np.abs(p - pt).mean() < 0.01, np.abs(p - pt).mean()
    # held-out discrimination is high on this synthetic problem
    assert metrics.auc(new["label"], p) > 0.97


def test_missing_cues_marginalised_and_unknown_corpus():
    df, *_ = synthetic_df(n_per=400)
    m = model.fit_em(df, dict(CFG), {c: 0.0 for c in "ABC"})
    x = df.iloc[[0, 700]].copy()
    full = model.p_female_true(m, x)
    x2 = x.copy()
    x2[CFG["cues"]] = np.nan  # nothing observed: the prior, 0.5
    assert np.allclose(model.p_female_true(m, x2), 0.5)
    x3 = x.copy()
    x3["corpus"] = "NEW"  # unknown corpus: offsets 0 and tau2 added; still a valid probability
    q = model.p_female_true(m, x3)
    assert np.all((q >= 0) & (q <= 1)) and np.all(np.isfinite(q))
    assert full.shape == q.shape


def test_label_flip_caps_probability():
    p = model.to_label_prob(np.array([1.0, 0.0, 0.5]), 0.01)
    assert np.allclose(p, [0.99, 0.01, 0.5])


def test_predict_outputs_and_interval():
    df, *_ = synthetic_df(n_per=300)
    cfg = dict(CFG, bootstrap_fits=6, measurement_draws=2)
    m = model.fit_model(df, cfg)
    pr = m.predict(df)
    for c in ("p_true", "p_label", "lo95", "hi95", "lo90", "hi90", "ll_F", "ll_M", "ll_all", "typ_F", "typ_M", "typ_all", "less_certain"):
        assert c in pr
    assert (pr["lo95"] <= pr["p_label"] + 1e-12).all() and (pr["hi95"] >= pr["p_label"] - 1e-12).all()
    assert (pr["lo95"] <= pr["lo90"] + 1e-9).all() and (pr["hi95"] >= pr["hi90"] - 1e-9).all()
    # a voice far from both classes is "less certain", a typical one is not
    far = df.iloc[[0]].copy()
    far[["f0_med", "f0_p90", "f0_sd"]] = [-20, 40, 12]
    assert bool(m.predict(far, intervals=False)["less_certain"].iloc[0])
    assert 0.0 <= pr["less_certain"].mean() < 0.1


# ---------- metrics ----------
def test_metrics_known_inputs():
    y = np.array([1, 1, 0, 0])
    p = np.array([0.9, 0.6, 0.4, 0.1])
    assert metrics.auc(y, p) == 1.0
    assert metrics.auc(y, np.array([0.5] * 4)) == 0.5
    assert metrics.auc(np.array([1, 1]), np.array([0.2, 0.3])) != metrics.auc(np.array([1, 1]), np.array([0.2, 0.3]))  # nan
    ll = (-math.log(0.9) - math.log(0.6)) / 2 / 2 + (-math.log(0.6) - math.log(0.9)) / 2 / 2
    assert math.isclose(metrics.log_loss_cb(y, p), ll)
    # class balance: 3 M with p=0.1 and one F with p=0.5 -> average of the class means, not the pooled mean
    y2, p2 = np.array([1, 0, 0, 0]), np.array([0.5, 0.1, 0.1, 0.1])
    assert math.isclose(metrics.log_loss_cb(y2, p2), (-math.log(0.5) - math.log(0.9)) / 2)
    assert math.isclose(metrics.brier(y, p), np.mean([0.01, 0.16, 0.16, 0.01]))
    assert math.isclose(metrics.brier_cb(y2, p2), (0.25 + 0.01) / 2)
    # ECE: all predictions 0.8 in one bin, observed rate 0.5 -> 0.3
    assert math.isclose(metrics.ece(np.array([1, 0, 1, 0]), np.full(4, 0.8)), 0.3)
    # perfect calibration in two bins
    yy = np.array([1] * 8 + [0] * 2 + [1] * 2 + [0] * 8)
    pp = np.array([0.8] * 10 + [0.2] * 10)
    assert math.isclose(metrics.ece(yy, pp), 0.0, abs_tol=1e-12)
    # coverage: bin 8 observed 0.8 inside [0.7, 0.9]; bin 2 observed 0.2 outside [0.3, 0.5]
    lo = np.array([0.7] * 10 + [0.3] * 10)
    hi = np.array([0.9] * 10 + [0.5] * 10)
    assert metrics.coverage(yy, pp, lo, hi) == 0.5
    rel = metrics.reliability(yy, pp)
    assert [r["n"] for r in rel] == [10, 10] and math.isclose(rel[1]["obs"], 0.8)
    rng = np.random.default_rng(0)
    lo_, hi_ = metrics.bootstrap_ci(yy, pp, metrics.brier, 200, rng)
    assert lo_ <= metrics.brier(yy, pp) <= hi_


def test_weighted_calibration_and_balance():
    corpus = np.array(["a"] * 4 + ["b"] * 2)
    y = np.array([1, 0, 0, 0, 1, 0])
    w = metrics.balance_weights(corpus, y)
    # corpus a: 1 F and 3 M -> F weight 2, M weight 2/3 (total 4); corpus b: 1 and 1 -> weight 1 each
    assert np.allclose(w, [2, 2 / 3, 2 / 3, 2 / 3, 1, 1])
    assert math.isclose(w[y == 1].sum(), w[y == 0].sum())
    # weighted reliability: one bin, p = 0.8 for all, weighted observed rate = 3 / 6
    p = np.full(6, 0.8)
    rel = metrics.reliability(y, p, w=w)
    assert len(rel) == 1 and math.isclose(rel[0]["obs"], 0.5) and math.isclose(rel[0]["n"], 6.0)
    assert math.isclose(metrics.ece(y, p, w=w), 0.3)
    assert math.isclose(metrics.ece(y, p), abs(0.8 - 2 / 6))
    assert math.isclose(metrics.brier_w(y, p, np.ones(6)), metrics.brier(y, p))


def test_interval_inflation_and_prior_shift():
    p = np.array([0.5, 0.9])
    lo, hi = np.array([0.4, 0.85]), np.array([0.6, 0.95])
    a, b = evaluate.inflate(p, lo, hi, 1.0)
    assert np.allclose(a, lo) and np.allclose(b, hi)
    a2, b2 = evaluate.inflate(p, lo, hi, 2.0)
    assert (a2 < lo).all() and (b2 > hi).all()
    # symmetric on the logit scale around p: k doubles the logit half-width
    assert math.isclose(evaluate._L(b2[0]) - evaluate._L(p[0]), 2 * (evaluate._L(hi[0]) - evaluate._L(p[0])))
    # prior shift: equal likelihoods give the corpus base rate (eps = 0 corpus value is not used: eps_default 0.01 mixes it)
    import pandas as pd

    df = pd.DataFrame({"corpus": ["x"] * 4, "label": [1, 0, 0, 0]})
    pr = pd.DataFrame({"ll_F": np.zeros(4), "ll_M": np.zeros(4)}, index=df.index)
    cfg = dict(CFG, eps_prior_mean={"x": 0.0})
    p2, base = evaluate.prior_shifted(pr, df, cfg)
    assert np.allclose(p2, 0.25) and base["x"] == 0.25
    # a perfectly calibrated, wide enough interval covers; a point interval does not
    y = np.array([1, 0] * 50)
    pp = np.full(100, 0.4)
    chk = evaluate.interval_check(y, pp, np.full(100, 0.4), np.full(100, 0.4), 0.95)
    assert chk["bin rate"][0][1] == 0.0  # coverage 0 at k=1: the 0.4 point interval misses the bin rate 0.5


def test_em_converges_on_pooled_and_is_deterministic():
    df, *_ = synthetic_df(n_per=200)
    a = model.fit_em(df, dict(CFG), {})
    b = model.fit_em(df, dict(CFG), {})
    assert np.array_equal(a.mu, b.mu) and a.n_iter < CFG["em_max_iter"]
    pooled = model.fit_em(df, dict(CFG), {}, classes="pooled")
    assert pooled.mu.shape[0] == 1


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("ok   ", name)
            except Exception as e:  # noqa: BLE001
                fails += 1
                import traceback

                print("FAIL ", name)
                traceback.print_exc()
    print("%d failed" % fails)
    sys.exit(1 if fails else 0)
