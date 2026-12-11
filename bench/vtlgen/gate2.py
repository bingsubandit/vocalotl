"""Gates A and B for the TDS-measured truth (bench/README.md).

A: JD3 k=1, F1..F3 of the TDS-measured transfer function vs VTL tract_state_to_transfer_function
   (default options), same labelling rule on both (nearest peak to the oral chain-matrix prediction), all 10 vowels, 1%.
B: repeat measurement with two noise seeds differs by < 0.3% per formant.
Exit code 1 if either fails.
"""
import sys
import numpy as np
import vocaltractlab_cython as v
import truth, truth_tds

N = 16384
FR = np.arange(N) * 44100.0 / N
VOWELS = ["a", "e", "i", "o", "u", "E", "I", "O", "U", "@"]
DUR = float(sys.argv[1]) if len(sys.argv) > 1 else 6.0

worstA = worstB = 0.0
for vow in VOWELS:
    ts = v.get_shape(vow, "tract")
    t = v.tract_state_to_tube_state(ts)
    pred = truth.formants(t["tube_length"], t["tube_area"], n=3)
    m = v.tract_state_to_transfer_function(ts, n_spectrum_samples=N)["magnitude_spectrum"]
    ref, ramb = truth_tds.label(FR[: N // 2], m[: N // 2], pred)
    f1, h1 = truth_tds.measure_h(t, dur_s=DUR, seed=1)
    f2, h2 = truth_tds.measure_h(t, dur_s=DUR, seed=2)
    a, aamb = truth_tds.label(f1, h1, pred)
    b, _ = truth_tds.label(f2, h2, pred)
    ea, eb = np.abs(a / ref - 1), np.abs(a / b - 1)
    worstA, worstB = max(worstA, np.nanmax(ea)), max(worstB, np.nanmax(eb))
    print(f"{vow:3s} VTL {np.round(ref)} TDS {np.round(a)} errA% {np.round(100*ea,2)} errB% {np.round(100*eb,2)} amb {aamb.astype(int)}{ramb.astype(int)}", flush=True)
print(f"gate A worst {100*worstA:.2f}% (1%), gate B worst {100*worstB:.2f}% (0.3%)")
ok = worstA <= 0.01 and worstB <= 0.003
print("GATES PASS" if ok else "GATES FAIL")
sys.exit(0 if ok else 1)
