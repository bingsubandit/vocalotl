"""freeze: fit on all dev speakers and write FROZEN.json (sha256 of config, code files, fitted parameters). verify_frozen checks it."""
import hashlib
import json
import os

from .data import Paths

CODE_FILES = ["__init__.py", "data.py", "features.py", "model.py", "metrics.py", "evaluate.py", "freeze.py", "run.py",
              "compare.py", "challenger.py", "external.py", "score_locked.py"]
DATA_FILES = ["saa_frozen_list.json"]  # committed inputs of the locked scoring, hashed beside the code (the SAA speaker list is frozen by the lead)
PARAMS_NAME = "frozen_params.json"
PARAMS_CHALLENGER_NAME = "frozen_params_challenger.json"  # the challenger head (ECAPA embedding, standardised, L2 logistic, penalty fixed)
PARAMS_VQ_NAME = "frozen_params_vq.json"  # the voice-quality ablation model (model.vq_config), scored beside the core
CONFIG_NAME = "config.json"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def current_hashes(paths):
    m3 = paths.m3
    return dict(
        config_sha256=sha256_file(os.path.join(m3, CONFIG_NAME)),
        code_sha256={n: sha256_file(os.path.join(m3, n)) for n in CODE_FILES if os.path.exists(os.path.join(m3, n))},
        params_sha256=sha256_file(os.path.join(m3, PARAMS_NAME)) if os.path.exists(os.path.join(m3, PARAMS_NAME)) else None,
        params_vq_sha256=sha256_file(os.path.join(m3, PARAMS_VQ_NAME)) if os.path.exists(os.path.join(m3, PARAMS_VQ_NAME)) else None,
        params_challenger_sha256=sha256_file(os.path.join(m3, PARAMS_CHALLENGER_NAME)) if os.path.exists(os.path.join(m3, PARAMS_CHALLENGER_NAME)) else None,
        data_sha256={n: sha256_file(os.path.join(m3, n)) for n in DATA_FILES if os.path.exists(os.path.join(m3, n))},
    )


def freeze(paths, model, version, inputs=None, model_vq=None, head=None):
    """Write the fitted parameters and FROZEN.json. `model` (and `model_vq`, the voice-quality ablation) come from model.fit_model on dev
    speakers only. `head` is the challenger head (challenger.fit_frozen), also fitted on all dev speakers. Without model_vq or head a stale
    frozen_params_vq.json or frozen_params_challenger.json is removed so that the hashes describe one consistent package."""
    with open(os.path.join(paths.m3, PARAMS_NAME), "w") as f:
        json.dump(model.to_dict(), f, sort_keys=True, indent=0)
    pv = os.path.join(paths.m3, PARAMS_VQ_NAME)
    if model_vq is not None:
        with open(pv, "w") as f:
            json.dump(model_vq.to_dict(), f, sort_keys=True, indent=0)
    elif os.path.exists(pv):
        os.remove(pv)
    pc = os.path.join(paths.m3, PARAMS_CHALLENGER_NAME)
    if head is not None:
        with open(pc, "w") as f:
            json.dump(head, f, sort_keys=True, indent=0)
    elif os.path.exists(pc):
        os.remove(pc)
    h = current_hashes(paths)
    h["model_sha256"] = h["params_sha256"]  # the model is its parameter file
    h["cue_table_version"] = version
    h["inputs"] = inputs or {}
    with open(paths.frozen, "w") as f:
        json.dump(h, f, sort_keys=True, indent=1)
    return h


def frozen_sha256(paths):
    """sha256 of FROZEN.json itself (logged in every locked report)."""
    return sha256_file(paths.frozen)


def verify_frozen(paths):
    """List of mismatches between FROZEN.json and the files now on disk (empty = matches)."""
    try:
        with open(paths.frozen) as f:
            fr = json.load(f)
    except (OSError, ValueError) as e:
        return ["FROZEN.json unreadable: %s" % e]
    cur = current_hashes(paths)
    bad = []
    if cur["params_sha256"] is None:
        bad.append("%s missing" % PARAMS_NAME)
    for k in ("config_sha256", "params_sha256", "params_vq_sha256", "params_challenger_sha256", "code_sha256", "data_sha256"):
        if fr.get(k) != cur[k]:
            bad.append("%s differs" % k)
    if fr.get("model_sha256") != cur["params_sha256"]:
        bad.append("model_sha256 differs")
    return bad
