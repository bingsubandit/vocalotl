"""Tests for the round-2 dev tuning code: mixture density, speaker weights, corpus-effect structure, new cues, age weights, graded check,
paired bootstrap, voice-quality package. Synthetic data only. Run: python3 -I bench/m3/test_round2.py (or pytest bench/m3)."""
import copy
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import test_m3 as T  # noqa: E402
from m3 import compare, data, evaluate, features, freeze, metrics as mt, model, tune  # noqa: E402

CFG = copy.deepcopy(T.CFG)
CFG["cues"] = ["f0_med", "f0_p90", "f0_sd", "ln_s", "f2n", "ln_speak", "vdisp"]
CFG["corpus_effect_cues"] = ["f0_sd", "ln_speak", "vdisp"]
CFG["components"] = 1


def bimodal_df(n=1200, seed=3):
    """Class F is a two-bump mixture along the first cue; class M one Gaussian. One corpus, two cues used by the model."""
    rng = np.random.default_rng(seed)
    cues = CFG["cues"]
    d = len(cues)
    rows = []
    for lab, name in ((1, "F"), (0, "M")):
        if lab == 1:
            a = rng.standard_normal((n, d)) * 0.5
            a[: n // 2, 0] += 4.0
            a[n // 2:, 0] -= 4.0
        else:
            a = rng.standard_normal((n, d)) * 0.5
        df = pd.DataFrame(a, columns=cues)
        df["v_ln_s"] = 0.0
        df["corpus"], df["label"], df["fold"] = "A", lab, "0"
        rows.append(df)
    df = pd.concat(rows, ignore_index=True)
    df["label_name"] = np.where(df.label == 1, "F", "M")
    return df


def test_mixture_beats_single_on_bimodal_class_and_is_deterministic():
    df = bimodal_df()
    c1 = dict(CFG, components=1)
    c2 = dict(CFG, components=2)
    f1 = model.fit_em(df, c1, {})
    f2 = model.fit_em(df, c2, {})
    f2b = model.fit_em(df, c2, {})
    assert f2.loglik > f1.loglik + 100
    assert np.array_equal(f2.mu, f2b.mu)  # fixed seed
    assert f2.mu.shape[0] == 4 and f2.pi.shape == (2, 2)
    np.testing.assert_allclose(f2.pi.sum(1), 1.0)
    assert abs(f2.pi[0, 0] - 0.5) < 0.08  # the two bumps of class F are about equally heavy
    # the mixture's class means (weighted) match the single fit's
    K, J = f2.pi.shape
    cm = np.einsum("kj,kjd->kd", f2.pi, f2.mu.reshape(K, J, -1))
    np.testing.assert_allclose(cm, f1.mu, atol=0.15)


def test_mixture_predict_missing_cues_and_roundtrip():
    df = bimodal_df(n=300)
    df.loc[df.index[::5], "f2n"] = np.nan
    c2 = dict(CFG, components=2, bootstrap_fits=3)
    m = model.fit_model(df, c2, intervals=True)
    pr = m.predict(df)
    assert np.isfinite(pr[["p_label", "ll_F", "ll_M", "typ_F", "typ_M", "typ_all"]].to_numpy()).all()
    assert mt.auc(df.label, pr.p_label) > 0.99
    m2 = model.Model.from_dict(c2, json.loads(json.dumps(m.to_dict())))
    np.testing.assert_allclose(m2.predict(df, intervals=False).p_label, m.predict(df, intervals=False).p_label)


def test_uniform_weights_do_not_change_fit_and_heavy_weights_pull():
    df, *_ = T.synthetic_df(n_per=200)
    a = model.fit_em(df, CFG, {})
    b = model.fit_em(df.assign(w=3.0), CFG, {})
    np.testing.assert_allclose(a.mu, b.mu, atol=1e-4)
    np.testing.assert_allclose(a.sigma, b.sigma, atol=1e-4)
    # upweight the high-f0 half of class F: the F mean of f0_med moves up
    hi = (df.label == 1) & (df.f0_med > df[df.label == 1].f0_med.median())
    c = model.fit_em(df.assign(w=np.where(hi, 5.0, 1.0)), CFG, {})
    assert c.mu[0, 0] > a.mu[0, 0] + 0.05


def test_no_corpus_offsets_option():
    df, *_ = T.synthetic_df(n_per=150)
    cfg = dict(CFG, corpus_effect_cues=[])
    f = model.fit_em(df, cfg, {})
    assert np.all(f.delta == 0) and np.all(f.tau2 == 0)
    # an unseen corpus is then scored exactly like a known one
    new = df[df.corpus == "A"].assign(corpus="Z")
    p_known = model.class_loglik(f, df[df.corpus == "A"])[0]
    p_new = model.class_loglik(f, new)[0]
    np.testing.assert_allclose(p_known, p_new)
    # with offsets the two differ (the unseen corpus gets tau2 and no offset)
    g = model.fit_em(df, CFG, {})
    assert not np.allclose(model.class_loglik(g, df[df.corpus == "A"])[0], model.class_loglik(g, new)[0])


def test_hull_and_voice_quality_features():
    r = T.speaker_row("librispeech", "10", "F")
    r["cues"]["vowel_hull_area"] = 0.5
    r["dsp"] = {"weight": {"h1h2_star_db": 3.25, "cpps_praat_vowels_db": 11.5}}
    r["libritts_p_sum"] = 7
    r["_fold"], r["_hum_r4"] = "0", True
    r2 = T.speaker_row("librispeech", "11", "M")
    r2["_fold"] = "1"
    df = features.build_features([r, r2], CFG)
    assert df.vhull[0] == 0.5 and abs(df.ln_hull[0] - np.log(0.5)) < 1e-12
    assert df.h1h2[0] == 3.25 and df.cpps[0] == 11.5 and df.ltp_sum[0] == 7 and df.hum_r4[0] is True
    assert np.isnan(df.vhull[1]) and np.isnan(df.h1h2[1]) and np.isnan(df.cpps[1]) and np.isnan(df.ltp_sum[1])


def test_vq_config_and_cue_swap_helpers():
    cfg = dict(CFG, voice_quality={"extra_cues": ["h1h2", "cpps"], "effect_cues": ["cpps"]})
    v = model.vq_config(cfg)
    assert v["cues"] == CFG["cues"] + ["h1h2", "cpps"]
    assert v["corpus_effect_cues"] == CFG["corpus_effect_cues"] + ["cpps"]
    assert cfg["cues"] == CFG["cues"]  # the core config is untouched
    assert tune.swap(["a", "vdisp"], "vdisp", "vhull") == ["a", "vhull"]
    base = tune.pre_round_cfg(T.CFG)
    assert base["components"] == 1 and base["eps_prior_mean"]["vctk"] == 0.01 and "vdisp" in base["cues"]


def test_choose_prefers_simpler_within_tolerance():
    class O:
        def __init__(self, ll, rank):
            self.m, self.rank = {"ll": ll}, rank

    a, b, c = O(0.1240, 0), O(0.1225, 1), O(0.1180, 2)
    assert tune.choose([a, b]) is a  # 0.0015 better: tie, simpler wins
    assert tune.choose([a, b, c]) is c  # 0.006 better than a
    assert tune.choose([O(0.13, 0), O(0.12, 1), O(0.1195, 2)]) is not None
    assert tune.choose([O(0.13, 0), O(0.12, 1), O(0.1195, 2)]).rank == 1  # rank 1 and 2 both within tol of the best; rank 0 is not


def test_age_weights():
    rows = []
    rng = np.random.default_rng(0)
    bands = ["teens"] * 100 + ["twenties"] * 300 + ["thirties"] * 50 + ["fourties"] * 40 + ["seventies"] * 8 + ["sixties"] * 20 + ["unknown"] * 10
    for lab in (0, 1):
        for b in bands:
            rows.append(dict(corpus="commonvoice", label=lab, age_band=b))
    for lab in (0, 1):
        rows += [dict(corpus="librispeech", label=lab, age_band="unknown")] * 50
    df = pd.DataFrame(rows)
    w, info = features.age_weights(df)
    cv = df[(df.corpus == "commonvoice") & (df.label == 1)]
    wc = pd.Series(w[cv.index], index=cv.index)
    strat = cv.age_band.map(features.age_stratum)
    tot = wc.groupby(strat).sum()
    assert np.allclose(tot.values, tot.values[0])  # equal total weight per stratum (teens, 20s, 30s, 40s, 60+)
    assert set(tot.index) == {"teens", "twenties", "thirties", "fourties", "sixty_plus"}  # sixty_plus = 28 >= 20 pooled
    assert np.isclose(tot.sum(), (strat.notna()).sum())  # weight of the stratified part is kept
    assert (w[df.corpus == "librispeech"] == 1).all() and (wc[cv.age_band == "unknown"] == 1).all()
    assert info["kish_n"] < len(df) and "librispeech" not in info["strata"]


def test_graded_check():
    n = 400
    rng = np.random.default_rng(1)
    lab = np.repeat([1, 0], n // 2)
    s = np.where(lab == 1, 7, -7) + rng.integers(-1, 2, n)
    score = s + rng.normal(0, 0.5, n)
    df = pd.DataFrame(dict(label=lab, label_name=np.where(lab == 1, "F", "M"), ltp_sum=s.astype(float)))
    pr = pd.DataFrame(dict(ll_F=score, ll_M=np.zeros(n)))
    res = {r["group"]: r for r in evaluate.graded_check(df, pr, B=100)}
    assert res["all annotated"]["rho"] > 0.9 and res["label F"]["rho"] > 0.5 and res["label F"]["n"] == n // 2
    assert res["all annotated"]["lo"] <= res["all annotated"]["rho"] <= res["all annotated"]["hi"]
    df["ltp_sum"] = np.nan
    assert evaluate.graded_check(df, pr, B=10)[0]["n"] == 0
    # constant sums within a label: no correlation defined
    df["ltp_sum"] = np.where(lab == 1, 7.0, -7.0)
    r2 = {r["group"]: r for r in evaluate.graded_check(df, pr, B=10)}
    assert np.isnan(r2["label F"]["rho"]) and r2["label F"]["n_levels"] == 1


def _frame(n=600, seed=2):
    rng = np.random.default_rng(seed)
    y = rng.integers(0, 2, n)
    z = np.where(y == 1, 2.0, -2.0) + rng.normal(0, 1.2, n)
    p_a = 1 / (1 + np.exp(-z))
    df = pd.DataFrame(dict(label=y, label_name=np.where(y == 1, "F", "M"), corpus=np.where(np.arange(n) % 3 == 0, "x", "y"),
                           age_band="twenties", accent="unknown", f0_band=np.where(np.arange(n) % 2 == 0, "<145 Hz", ">=165 Hz"), snr_band="15-25 dB"))
    return df, y, p_a, z


def test_paired_bootstrap_point_estimates_and_rule():
    df, y, p_a, z = _frame()
    res = compare.paired_bootstrap(df, p_a, p_a, B=200, seed=1)
    assert res["d_ll"] == 0 and res["d_ll_ci"] == (0.0, 0.0) and res["d_ece_ci"] == (0.0, 0.0)
    assert all(g["ci"] == (0.0, 0.0) for g in res["groups"])
    r = compare.ship_rule(res)
    assert not r["ll_below_zero"] and not r["ships"]  # CI [0,0] is not below 0
    # sharper predictions everywhere: delta ll < 0, CI below 0; matches the metric functions
    p_b = 1 / (1 + np.exp(-1.6 * z))
    res = compare.paired_bootstrap(df, p_a, p_b, B=300, seed=1)
    assert abs(res["d_ll"] - (mt.log_loss_cb(y, p_b) - mt.log_loss_cb(y, p_a))) < 1e-12
    assert abs(res["d_ece"] - (mt.ece(y, p_b) - mt.ece(y, p_a))) < 1e-12
    assert res["d_ll_ci"][0] <= res["d_ll"] <= res["d_ll_ci"][1]
    g = {(x["title"], x["group"]): x for x in res["groups"]}
    sel = (df.corpus == "x").to_numpy()
    assert abs(g[("corpus", "x")]["d_ll"] - (mt.log_loss_cb(y[sel], p_b[sel]) - mt.log_loss_cb(y[sel], p_a[sel]))) < 1e-12
    assert g[("corpus", "x")]["n"] == sel.sum()
    # bootstrap is seeded
    assert res == compare.paired_bootstrap(df, p_a, p_b, B=300, seed=1)


def test_paired_bootstrap_rule_blocks_on_group_and_on_ece():
    df, y, p_a, z = _frame(n=900)
    p_b = 1 / (1 + np.exp(-1.6 * z))
    xs = (df.corpus == "x").to_numpy()
    p_b = np.where(xs, 1 / (1 + np.exp(-0.2 * z)), p_b)  # much worse inside corpus x only
    res = compare.paired_bootstrap(df, p_a, p_b, B=300, seed=2)
    r = compare.ship_rule(res)
    assert ("corpus", "x") in r["groups_above_zero"] and not r["ships"]
    # a calibration-ruined but sharper model: delta ece upper bound above 0.01
    rng = np.random.default_rng(5)
    zc = rng.normal(0, 1.5, len(df))
    df = df.assign(label=(rng.random(len(df)) < 1 / (1 + np.exp(-zc))).astype(int))
    p_a, p_c = 1 / (1 + np.exp(-zc)), 1 / (1 + np.exp(-3.0 * zc))  # a is calibrated; c is overconfident
    res = compare.paired_bootstrap(df, p_a, p_c, B=300, seed=2, groups=False)
    assert res["d_ece_ci"][1] > 0.01 and not compare.ship_rule(res)["ece_ok"]
    lines = compare.format_result(res)
    assert any("would ship" in x for x in lines)


def test_weighted_metrics():
    y = np.array([1, 1, 0, 0, 0])
    p = np.array([0.9, 0.6, 0.2, 0.1, 0.4])
    assert abs(mt.log_loss_cb(y, p) - mt.log_loss_cb(y, p, np.ones(5))) < 1e-15
    w = np.array([1, 3, 1, 1, 1.0])
    ll1 = -np.log([0.9, 0.6])
    assert abs(mt.log_loss_cb(y, p, w) - 0.5 * (np.average(ll1, weights=[1, 3]) + (-np.log(1 - p[2:])).mean())) < 1e-12


def test_freeze_package_scores_core_and_voice_quality_and_guards_vq_file():
    root = tempfile.mkdtemp()
    try:
        p = T.make_tree(root)
        cfg = json.load(open(os.path.join(p.m3, "config.json")))
        cfg["bootstrap_fits"] = 2
        cfg["voice_quality"] = {"extra_cues": ["h1h2", "cpps"], "effect_cues": []}
        df, *_ = T.synthetic_df(n_per=150)
        df["h1h2"] = np.random.default_rng(0).normal(size=len(df))
        df["cpps"] = np.random.default_rng(1).normal(size=len(df))
        m = model.fit_model(df, cfg, intervals=False)
        mv = model.fit_model(df, model.vq_config(cfg), intervals=False)
        assert mv.fit.mu.shape[1] == m.fit.mu.shape[1] + 2
        json.dump(cfg, open(os.path.join(p.m3, "config.json"), "w"), indent=1)
        h = freeze.freeze(p, m, "vT", model_vq=mv)
        assert h["params_vq_sha256"] and freeze.verify_frozen(p) == []
        assert os.path.exists(os.path.join(p.m3, freeze.PARAMS_VQ_NAME))
        with open(os.path.join(p.m3, freeze.PARAMS_VQ_NAME), "a") as f:
            f.write(" ")
        assert any("params_vq_sha256" in x for x in freeze.verify_frozen(p))
        # freezing without the ablation removes a stale file and hashes consistently
        freeze.freeze(p, m, "vT")
        assert not os.path.exists(os.path.join(p.m3, freeze.PARAMS_VQ_NAME)) and freeze.verify_frozen(p) == []
        # the dev paths never read the locked fold
        rows = data.load_rows("vT", paths=p)
        assert all(r["_fold"] in data.DEV_FOLDS for r in rows)
    finally:
        shutil.rmtree(root)


def test_locked_librispeech_blank_list_applies_like_the_dev_list():
    """F4: exclusions_test_librispeech.json blanks the /s/ cues of the listed locked-fold speaker. Synthetic tree; the locked rows are
    never loaded (read_masks and build_features only)."""
    root = tempfile.mkdtemp()
    try:
        p = T.make_tree(root)
        json.dump({"cue_blanks": {"librispeech/12": {"cues": ["s_peak_hz_median", "s_cog_hz_median", "s_peak_edge_frac"], "reason": "t"}}},
                  open(os.path.join(p.validation, "exclusions_test_librispeech.json"), "w"))
        masks = data.read_masks(p)
        assert masks["librispeech/12"] == {"s_peak_hz_median", "s_cog_hz_median", "s_peak_edge_frac"}
        assert masks["librispeech/10"]  # the dev list still applies
        r = T.speaker_row("librispeech", "12", "F")
        r["_fold"], r["_blanks"] = "x", masks["librispeech/12"]
        r2 = T.speaker_row("librispeech", "99", "M")
        r2["_fold"], r2["_blanks"] = "x", masks.get("librispeech/99", set())
        df = features.build_features([r, r2], CFG)
        assert np.isnan(df.ln_speak[0]) and np.isfinite(df.ln_speak[1])
    finally:
        shutil.rmtree(root)


def test_write_selection_keeps_layout():
    root = tempfile.mkdtemp()
    try:
        p = T.make_tree(root)
        sel = {"components": 1, "spread": "vhull", "corpus_effect_cues": [], "eps_prior_mean": {"librispeech": 0.0002327, "vctk": 0.002, "commonvoice": 0.02},
               "voice_quality": {"extra_cues": ["h1h2", "cpps"], "effect_cues": [], "adopted": False}}
        cfg = tune.write_selection(p, sel)
        txt = open(os.path.join(p.m3, "config.json")).read()
        assert json.loads(txt) == cfg and "vhull" in cfg["cues"] and "vdisp" not in cfg["cues"] and cfg["eps_prior_mean"]["commonvoice"] == 0.02
        assert txt.count("\n") == len(cfg) + 2  # one line per key plus the braces
        assert cfg["seed"] == T.CFG["seed"]
    finally:
        shutil.rmtree(root)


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
    print("%d failed" % fails)
    sys.exit(1 if fails else 0)
