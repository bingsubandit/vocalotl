"""Per-10ms-frame cost (single thread, Python/NumPy or Praat C) at one ceiling, order as dev-chosen."""
import time, numpy as np, synth, estimators as E
x, f0 = synth.synth_token(synth.ref_formants("a"), 200, np.random.default_rng(0), dur=2.0)
tok = dict(x=x, f0=f0)
nfr = len(E.frame_times(2.0))
for name, m, par in [("burg (Praat C)", "burg", {}), ("lp order10", "lp", dict(order=10)),
                     ("swlp M16 o10", "swlp", dict(order=10, M=16)), ("ame DQ.2 o12", "ame", dict(order=12, DQ=0.2)),
                     ("dap o10", "dap", dict(order=10))]:
    E.run(tok, m, 5000, **par); t = time.perf_counter()
    for _ in range(3): E.run(tok, m, 5000, **par)
    print(f"{name:16s} {(time.perf_counter()-t)/3/nfr*1e6:7.0f} us/frame (python, incl. resample)")
F = np.abs(np.random.default_rng(0).normal(1000, 50, (nfr, 3))); bw = np.full(nfr, .05)
t = time.perf_counter(); E.kalman_smooth(F, bw); print(f"kalman smoother   {(time.perf_counter()-t)/nfr*1e6:7.0f} us/frame")
