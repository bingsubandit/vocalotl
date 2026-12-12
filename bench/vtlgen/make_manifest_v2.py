"""Design manifest v2 for the fresh synthetic test: same design as make_manifest.py (6 tract-length bins over 13..19 cm x 5 F0 bands, JD3,
20 speakers per bin = 120), seed 7129009, no dev group.  All ten vowels are scored (no vowel-specific parameters are tuned in M1 v2).
make_manifest.py and manifest.json are frozen and untouched.   python3 make_manifest_v2.py OUT.json"""

import hashlib, json, sys
import numpy as np
import make_manifest as MM

SEED = 7129009
VOWELS = ["a", "e", "i", "o", "u", "E", "I", "O", "U", "@"]


def build():
    MM.GROUPS = [("test", SEED, 20, "JD3")]
    m = MM.build()
    m["dev_scored"] = []
    m["test_scored"] = VOWELS
    return m


if __name__ == "__main__":
    m = build()
    txt = json.dumps(m, sort_keys=True, separators=(",", ":"))
    json.dump(m, open(sys.argv[1], "w"), sort_keys=True, indent=1)
    print(
        len(m["speakers"]),
        "speakers; manifest sha256",
        hashlib.sha256(txt.encode()).hexdigest(),
    )
