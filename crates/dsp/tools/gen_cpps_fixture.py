"""Praat CPPS (parselmouth) on the 15 s real clip of the parity fixtures, whole and in 3 s pieces, for tests/cpps_praat.rs.

    python3 tools/gen_cpps_fixture.py tests/fixtures/real_clip.f32 tests/fixtures/cpps_praat.json

Settings are Praat's documented defaults of `To PowerCepstrogram` (60 Hz, 0.002 s, 5000 Hz, 50 Hz) and `Get CPPS`
(subtract trend before smoothing, 0.02 s, 0.0005 s, 60-330 Hz, 0.05, parabolic, trend 0.001-0.05 s, exponential decay),
for the three fit methods.
"""

import json, sys
import numpy as np
import parselmouth
from parselmouth.praat import call

FITS = {"robust": "Robust", "slow": "Robust slow", "ls": "Least squares"}


def cpps(x, fs):
    s = parselmouth.Sound(x.astype(float), fs)
    pc = call(s, "To PowerCepstrogram", 60, 0.002, 5000, 50)
    return {
        k: call(
            pc,
            "Get CPPS",
            "yes",
            0.02,
            0.0005,
            60,
            330,
            0.05,
            "Parabolic",
            0.001,
            0.05,
            "Exponential decay",
            v,
        )
        for k, v in FITS.items()
    }


def main(src, dst, fs=16000, piece=3.0):
    x = np.fromfile(src, dtype="float32")
    out = {
        "praat": parselmouth.PRAAT_VERSION,
        "parselmouth": parselmouth.__version__,
        "fs": fs,
        "source": "LibriSpeech dev-clean clip of the parity fixtures (CC BY 4.0), see tests/fixtures/real.json",
        "whole": cpps(x, fs),
        "pieces": [],
    }
    n = int(piece * fs)
    for a in range(0, len(x) - n + 1, n):
        out["pieces"].append(
            {"start": a / fs, "end": (a + n) / fs, **cpps(x[a : a + n], fs)}
        )
    json.dump(out, open(dst, "w"), indent=1)
    print(json.dumps(out)[:400])


main(sys.argv[1], sys.argv[2])
