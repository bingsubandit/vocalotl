"""Design manifest: fully crossed tract length (6 bins over 13..19 cm) x F0 band (5), each tract reused in every F0 band.
Groups: dev (seed 7101001, 10 speakers per bin), test (seed 7109009, 20 per bin).  JD2 check not run: the only JD2 file found
(third-party repo, newer format) does not load in vocaltractlab-cython 0.0.17 (glottis model name, velum attributes).  Vowel split (scoring guard): DEV_SCORED = a i u E O (tuning objectives), TEST_SCORED = e o I U @.
Dev-seed speakers produce all vowels (norms and kappa_v are fitted on them); test seeds are scored once on TEST_SCORED.
    python3 make_manifest.py OUT.json"""
import hashlib, json, sys
import numpy as np

EDGES = [13, 14, 15, 16, 17, 18, 19]
GROUPS = [("dev", 7101001, 10, "JD3"), ("test", 7109009, 20, "JD3")]  # JD2 check dropped: no JD2 file loads in API 2.4.2
DEV_SCORED = ["a", "i", "u", "E", "O"]
TEST_SCORED = ["e", "o", "I", "U", "@"]


def build():
    spk = []
    for name, seed, per_bin, base in GROUPS:
        rng = np.random.default_rng(seed)
        for b in range(6):
            for j in range(per_bin):
                spk.append(dict(id=f"{name}{b}_{j:02d}", group=name, base=base, bin=b, seed=int(rng.integers(1, 10**8)),
                                length_cm=round(float(rng.uniform(EDGES[b], EDGES[b + 1])), 3)))
    return dict(speakers=spk, bands=[[100, 150], [150, 200], [200, 250], [250, 300], [300, 350]], tokens_per_vowel=4,
                dev_scored=DEV_SCORED, test_scored=TEST_SCORED, tract_length_bins_cm=EDGES)


if __name__ == "__main__":
    m = build()
    txt = json.dumps(m, sort_keys=True, separators=(",", ":"))
    json.dump(m, open(sys.argv[1], "w"), sort_keys=True, indent=1)
    print(len(m["speakers"]), "speakers; manifest sha256", hashlib.sha256(txt.encode()).hexdigest())
