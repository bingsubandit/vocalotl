"""Truth gate (docs/research/ceiling-and-benchmark.md section 2/5.2).

Chain-matrix F1..F3 of the JD3 oral tube (velum closed, k = 1) against
vocaltractlab_cython.tract_state_to_transfer_function.  Pass = every F1..F3 of every
vowel within 1%.  Exit code 1 on failure.  The gate threshold must not be loosened.

    python3 gate.py            # literal gate: VTL default options
    python3 gate.py --oral     # information only: VTL with sinuses and piriform fossa off
"""
import sys
import numpy as np
import vocaltractlab_cython as v
import truth

N = 16384
FR = np.arange(N) * 44100.0 / N
VOWELS = ["a", "e", "i", "o", "u", "E", "I", "O", "U", "@"]
TOL = 0.01


def vtl_formants(ts, **kw):
    m = v.tract_state_to_transfer_function(ts, n_spectrum_samples=N, **kw)["magnitude_spectrum"]
    return truth.peaks(FR[: N // 2], m[: N // 2], n=3)


def main():
    kw = dict(paranasal_sinuses=False, piriform_fossa=False) if "--oral" in sys.argv else {}
    worst = 0.0
    print("vowel   VTL F1-F3 (Hz)            chain F1-F3 (Hz)          rel. error %")
    for vow in VOWELS:
        ts = v.get_shape(vow, "tract")
        t = v.tract_state_to_tube_state(ts)
        ref = vtl_formants(ts, **kw)
        mine = truth.formants(t["tube_length"], t["tube_area"], n=3)
        err = np.abs(mine / ref - 1)
        worst = max(worst, err.max())
        print(f"{vow:5s}  {np.round(ref)}  {np.round(mine)}  {np.round(100 * err, 1)}")
    print(f"worst relative error {100 * worst:.1f}% (gate {100 * TOL:.0f}%)")
    print("GATE PASS" if worst <= TOL else "GATE FAIL")
    return 0 if worst <= TOL else 1


if __name__ == "__main__":
    sys.exit(main())
