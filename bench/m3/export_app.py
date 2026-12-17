"""Export the frozen CORE model to the app's model file (docs/plan.md M3c). Aggregates only.

Run: python3 -I bench/m3/export_app.py            (writes bench/m3/m3_model.json and app/public/data/m3_model.json)

Decisions:
- The app ships the frozen core model (frozen_params.json, 7 cues), NOT the voice-quality package (lead decision, DECISIONS.md A5): H1*-H2* and
  CPPS fail repeatability in the registered M1b comparison and carry no device term. frozen_params_vq.json stays frozen for a later version.
- The app is a new device, so the corpus is unknown: delta = 0 and the variance tau2 is added on the corpus-effect cues, exactly as
  model._delta_extra does for a corpus not in the fit (leave-one-corpus-out and external scoring). tau2 is exported (effect cues only).
- Missing cues are marginalised exactly (the observed sub-vector of the Gaussian), as model.class_stats does.
- eps: p_true = P(true class = F | cues) is what the app shows. There is no label to flip for a user's own recording, so eps does not enter it;
  p_label = (1 - eps) p_true + eps (1 - p_true) is the quantity checked against corpus labels. eps for a new corpus is cfg eps_default
  (model.Model.eps_for); exported for provenance only.
- Not exported: bootstrap refits (no interval is shown), the pooled density (not used by the less-certain rule), per-corpus offsets
  (unknown corpus uses zero), any per-speaker value.
This file is not in freeze.CODE_FILES and changes no frozen file.
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
CANON = os.path.join(HERE, "m3_model.json")
PUBLIC = os.path.join(ROOT, "app", "public", "data", "m3_model.json")
BANDS = [0.10, 0.35, 0.65, 0.90]  # Amendment 2 item 7
MIN_CORE_CUES = 3  # app-level guard (not a model rule): fewer observed core cues than this gives a retake reason; owner decision


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def build():
    cfg = json.load(open(os.path.join(HERE, "config.json")))
    frozen = json.load(open(os.path.join(HERE, "FROZEN.json")))
    vq_path = os.path.join(HERE, "frozen_params.json")
    vq_sha = sha(vq_path)
    if vq_sha != frozen["params_sha256"]:
        raise SystemExit("frozen_params.json does not match FROZEN.json")
    d = json.load(open(vq_path))
    fit = d["fit"]
    assert len(fit["pi"][0]) == 1, "app scorer implements one Gaussian per class"
    cues = fit["cues"]
    core = list(cfg["cues"])
    assert cues == core
    effect = fit["effect_mask"]
    return {
        "version": 1,
        "model": "m3-core",
        "provenance": {
            "frozen_json_sha256": sha(os.path.join(HERE, "FROZEN.json")),
            "params_sha256": vq_sha,
            "config_sha256": frozen["config_sha256"],
            "cue_table_version": frozen["cue_table_version"],
            "registration": "bench/PREREGISTRATION_M3_DRAFT.md Amendment 2; core model shipped by lead decision (DECISIONS.md A5); the voice-quality package stays frozen, not shipped",
        },
        "cues": cues,
        "core_cues": core,
        "ln_s_index": cues.index("ln_s"),
        "standardisation": {"center": fit["center"], "scale": fit["scale"]},
        # class 0 = F, class 1 = M (model.F, model.M); standardised units
        "classes": {"order": ["F", "M"], "mu": [m for m in fit["mu"]], "sigma": [s for s in fit["sigma"]]},
        # new device: corpus offset 0, extra variance tau2 on the corpus-effect cues (standardised units)
        "new_device_extra_var": [t * (1.0 if e else 0.0) for t, e in zip(fit["tau2"], effect)],
        "prior_female": 0.5,
        "typicality": {"thresholds": {"F": d["thr"][0], "M": d["thr"][1]}, "rule": "less certain = typ_F < thr_F and typ_M < thr_M; typ = chi-square tail of the Mahalanobis distance on the observed dims"},
        "eps": {"new_corpus": cfg["eps_default"], "reported": "p_true", "note": "p_true is shown; eps would only convert to the probability of a corpus label"},
        "bands": {"cut_points": BANDS, "rule": "band i: p in [cut[i-1], cut[i]); 5 bands, 0 lowest"},
        "f0_min_voiced_s": cfg["min_uncensored_voiced_s"],
        "min_core_cues": MIN_CORE_CUES,
    }


def main():
    out = build()
    text = json.dumps(out, indent=1) + "\n"
    for p in (CANON, PUBLIC):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(text)
    print("wrote", CANON, "and", PUBLIC, len(text), "bytes")


if __name__ == "__main__":
    sys.exit(main())
