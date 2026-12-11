"""Gates A and B for the TDS-measured truth (bench/README.md).  Not to be loosened.

Per tube (10 JD3 vowels x k in {0.8, 1, 1.2}, k scales all section lengths):
 Truth = periodic random-phase multisine (6 periods of 65536 samples, last 5 averaged); seeds change the phases.
 B: multisine seeds 1 and 2: F1..F3 agree within 0.3%.
 A: (i) band-limited pulse trains at 120 and 250 Hz through the same TDS path: |Y/X| at the harmonics equals the
    multisine |H| within 0.5 dB median and 1 dB p95 over 0..4.5 kHz (pooled over the two F0);
    (ii) an independent method, Gaussian-noise H1 (24 s, nperseg 16384), gives F1..F3 within 1% of the multisine ones.
Diagnostic only: TDS vs VTL tract_state_to_transfer_function at k = 1.
    python3 gate2.py [out.json]      exit 1 if a gate fails
"""
import json, sys
import numpy as np
from multiprocessing import Pool
import vocaltractlab_cython as v
import truth, truth_tds

VOWELS = ["a", "e", "i", "o", "u", "E", "I", "O", "U", "@"]
KS = [0.8, 1.0, 1.2]
N = 16384
FR = np.arange(N) * 44100.0 / N


def one(args):
    vow, k = args
    ts = v.get_shape(vow, "tract")
    t = dict(v.tract_state_to_tube_state(ts))
    t["tube_length"] = t["tube_length"] * k
    pred = truth.formants(t["tube_length"], t["tube_area"], n=3)
    f1, h1, s1 = truth_tds.multisine_h(t, seed=1)
    f2, h2, s2 = truth_tds.multisine_h(t, seed=2)
    a, amb = truth_tds.label(f1[s1], h1[s1], pred)
    b, _ = truth_tds.label(f2[s2], h2[s2], pred)
    fn, hn = truth_tds.measure_h(t, dur_s=24, seed=1, nperseg=16384)
    c, _ = truth_tds.label(fn, hn, pred)
    errs = np.concatenate([truth_tds.pulse_check(t, f1, h1, f0) for f0 in (120.0, 250.0)])
    out = dict(vowel=vow, k=k, F=a.tolist(), seedB=(100 * np.abs(a / b - 1)).tolist(),
               noiseA=(100 * np.abs(a / c - 1)).tolist(), pulse_db=errs.tolist(), amb=amb.tolist())
    if k == 1.0:
        m = v.tract_state_to_transfer_function(ts, n_spectrum_samples=N)["magnitude_spectrum"]
        ref, _ = truth_tds.label(FR[: N // 2], m[: N // 2], pred)
        out["diag_vs_vtl_tf_pct"] = (100 * np.abs(a / ref - 1)).tolist()
    return out


if __name__ == "__main__":
    with Pool(4) as p:
        res = p.map(one, [(w, k) for k in KS for w in VOWELS])
    pulse = np.abs(np.concatenate([r["pulse_db"] for r in res]))
    wB = max(max(r["seedB"]) for r in res)
    wC = max(max(r["noiseA"]) for r in res)
    med, p95 = np.median(pulse), np.percentile(pulse, 95)
    for r in res:
        print(r["vowel"], r["k"], np.round(r["F"]), "B%", np.round(r["seedB"], 2), "noise%", np.round(r["noiseA"], 2),
              "pulse dB med/p95", np.round(np.median(np.abs(r["pulse_db"])), 2), np.round(np.percentile(np.abs(r["pulse_db"]), 95), 2),
              "amb", r["amb"], "diag", np.round(r.get("diag_vs_vtl_tf_pct", []), 1))
    print(f"B worst {wB:.3f}% (0.3)  A noise-vs-multisine worst {wC:.3f}% (1)  A pulse median {med:.3f} dB (0.5) p95 {p95:.3f} dB (1)")
    ok = wB < 0.3 and wC < 1 and med <= 0.5 and p95 <= 1
    print("GATES PASS" if ok else "GATES FAIL")
    if len(sys.argv) > 1:
        json.dump(res, open(sys.argv[1], "w"))
    sys.exit(0 if ok else 1)
