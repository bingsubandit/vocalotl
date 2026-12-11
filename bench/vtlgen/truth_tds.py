"""Truth from the synthesis system itself (lead decision, 2026-12-11).

The transfer function of the TDS model that synthesises the audio is measured by driving
the scaled tube with Gaussian white pressure noise at the first pharynx section (closed
end of the tract, a pressure antinode of every mode) and recording the mouth flow
(tds_set_tube_and_run, one call = one 44.1 kHz time step).  H1 = Pxy / Pxx with Welch
averaging; peaks are picked with parabolic refinement.

Glottis: the API gives no glottis input to the TDS call; the model runs with the glottis
section at its closed-glottis area (1e-4 cm^2) and the usual options (piriform fossa on,
soft walls on, turbulence losses on, noise sources off).  So truth is the closed-glottis
resonance set of the same model.  Voicing (open phase) raises F1 slightly in the audio;
that effect is part of what an estimator sees, not of the truth.

Labelling of F1..F3: nearest measured peak to the oral chain-matrix prediction (truth.py)
for the same tube; a token is ambiguous (excluded) when a second peak lies within
AMBIG of the predicted formant, relative.
"""
import numpy as np
import scipy.signal as ss
import vocaltractlab_cython as v
import truth

SR = 44100
SRC_SECTION = 25
AMP = 1000.0
AMBIG = 0.10


def measure_h(tube, dur_s=4.0, seed=1, nperseg=8192, velum=0.0):
    v.tds_set_options(generate_noise_sources=False)
    v.tds_reset_motion()
    n = int(dur_s * SR)
    x = np.random.default_rng(seed).standard_normal(n) * AMP
    y = np.empty(n)
    tl, ta, tart = tube["tube_length"], tube["tube_area"], tube["tube_articulator"]
    inc, tts = tube["incisor_position"], tube["tongue_tip_side_elevation"]
    for i in range(n):
        y[i] = v.tds_set_tube_and_run(tl, ta, tart, inc, velum, tts, False, SRC_SECTION, x[i])["mouth_flow"]
    f, pxy = ss.csd(x, y, SR, nperseg=nperseg)
    _, pxx = ss.welch(x, SR, nperseg=nperseg)
    return f, np.abs(pxy / pxx)


def label(f, h, predicted, ambig=AMBIG, fmax=6000.0):
    """Returns (formants[3], ambiguous flags[3]); nan where no peak."""
    sel = f <= fmax
    pk = truth.peaks(f[sel], h[sel], n=60, fmin=100.0)
    out = np.full(len(predicted), np.nan)
    amb = np.zeros(len(predicted), bool)
    for j, p in enumerate(predicted):
        d = np.abs(pk - p) / p
        order = np.argsort(d)
        out[j] = pk[order[0]]
        amb[j] = len(order) > 1 and d[order[1]] < ambig
    return out, amb


def formants_tds(tube, **kw):
    f, h = measure_h(tube, **kw)
    pred = truth.formants(tube["tube_length"], tube["tube_area"], n=3)
    return label(f, h, pred)
