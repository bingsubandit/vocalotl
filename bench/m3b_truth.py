"""Truth of the synthetic dev speakers for the M3b round: s_true = median over formants and vowels of log(F_true / F_ref) (the M1 v2 primary
reference, `m1v2_truth.s_ref`), centred on the mean over the dev speakers.  Input: the truth_*.pkl files of bench-gen run 48908362881
(artifacts bench-truth-N).   python3 m3b_truth.py TRUTH_DIR OUT.json"""

import glob, json, pickle, sys
import numpy as np

VOWELS = ["a", "e", "i", "o", "u", "E", "I", "O", "U", "@"]
recs = {}
for f in sorted(glob.glob(sys.argv[1] + "/truth_*.pkl")):
    for r in pickle.load(open(f, "rb")):
        recs[r["spec"]["id"]] = r
GROUP = sys.argv[3] if len(sys.argv) > 3 else "dev"
dev = {k: r for k, r in recs.items() if r["spec"]["group"] == GROUP}
val = {}
for k, r in dev.items():
    x = []
    for w in VOWELS:
        F, amb = np.array(r["truth"][w]["F"]), np.array(r["truth"][w]["amb"])
        x += list(np.log(F[~amb] / np.array(r["ref"][w])[~amb]))
    val[k] = float(np.median(x))
c = float(np.mean(list(val.values())))
out = {k: v - c for k, v in sorted(val.items())}
out["_length_cm"] = None
out = {k: v for k, v in out.items() if not k.startswith("_")}
json.dump(out, open(sys.argv[2], "w"), indent=0, sort_keys=True)
print(len(out), "dev speakers, mean", c, "sd", float(np.std(list(out.values()))))
