"""Design manifest v3 for the fresh synthetic test of the M3b round.  Drawn 2026-12-12, before any M3b computation; nothing was generated from it.
Same design as v2 (6 tract-length bins over 13..19 cm x 5 F0 bands, JD3, 20 speakers per bin = 120, 4 tokens per vowel per utterance, all ten vowels scored)
with a NEW SEED 7131017, plus a stress arm on the same 120 speakers (same tracts, new utterances):
  clean : gen_v3.utterance defaults (= gen.utterance), gen.channel (room, noise SNR 15..40 dB, 16 kHz)
  stress: phone channel (8 kHz, 300..3400 Hz band-pass, mu-law 8 bit, noise SNR 10..20 dB), strong breathiness (glottis quality 0.85..1.0),
          velum open on every token (0.2..0.4 cm2), 2 tokens per vowel per utterance.
    python3 make_manifest_v3.py OUT.json"""

import hashlib, json, sys
import numpy as np
import make_manifest as MM

SEED = 7131017
VOWELS = ["a", "e", "i", "o", "u", "E", "I", "O", "U", "@"]
ARMS = dict(
    clean=dict(
        tokens_per_vowel=4,
        q_range=[0.0, 1.0],
        velum_prob=0.3,
        velum_range=[0.1, 0.4],
        channel="room",
        seed_offset=0,
    ),
    stress=dict(
        tokens_per_vowel=2,
        q_range=[0.85, 1.0],
        velum_prob=1.0,
        velum_range=[0.2, 0.4],
        channel="phone",
        seed_offset=500000000,
    ),
)


def build():
    MM.GROUPS = [("test", SEED, 20, "JD3")]
    m = MM.build()
    m["dev_scored"] = []
    m["test_scored"] = VOWELS
    m["arms"] = ARMS
    m["seed"] = SEED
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
