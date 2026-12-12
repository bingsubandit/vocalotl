"""Generator additions for M3b (the frozen `gen.py` is untouched).

`utterance` is `gen.utterance` with three new keyword arguments whose defaults reproduce it exactly (same random draws in the same order):
q_range (glottis quality, 0 pressed .. 1 breathy), velum_prob and velum_range (share of tokens with an open velum and its opening, cm2).
`channel_phone` is the stress channel: room response as in `gen.channel`, white noise at SNR 10..20 dB (measured on the 16 kHz signal), then a
narrow-band telephone path: 8 kHz, 300..3400 Hz band-pass (Butterworth 4th order, zero phase), G.711 mu-law (8 bit) companding, back to 16 kHz.
Arms (see `make_manifest_v3.py`): "clean" = gen.utterance + gen.channel; "stress" = utterance(q_range=(0.85, 1.0), velum_prob=1.0,
velum_range=(0.2, 0.4)) + channel_phone."""

import numpy as np
import scipy.signal as ss
import vocaltractlab_cython as v
from gen import *  # noqa: F401,F403  (constants, draw_speaker, tube helpers)
from gen import (
    SR,
    SR_OUT,
    FRAME,
    KEY,
    V_SEG,
    C_SEG,
    TRANS,
    VOWELS,
    CONS,
    CTX,
    PMIN,
    PMAX,
    vowel_params,
    tube,
    glottis_shape,
)  # noqa: F401


def utterance(
    spk,
    band,
    seed,
    tokens_per_vowel=4,
    q_range=(0.0, 1.0),
    velum_prob=0.3,
    velum_range=(0.1, 0.4),
):
    rng = np.random.default_rng(seed)
    order = rng.permutation(np.repeat(np.arange(len(VOWELS)), tokens_per_vowel))
    ntok = len(order)
    # target timeline: C0 V1 C1 V2 ... (targets = parameter vectors), boundaries at segment ends
    targets, durs, vowel_idx = [], [], []
    ctx_seq = []
    for i, vi in enumerate(order):
        w = VOWELS[vi]
        c = CONS[rng.integers(len(CONS))]
        targets.append(v.get_shape(f"{c}({CTX[w]})", "tract"))
        durs.append(C_SEG)
        vowel_idx.append(-1)
        targets.append(vowel_params(spk, w))
        durs.append(V_SEG)
        vowel_idx.append(i)
    targets.append(v.get_shape(f"{CONS[0]}(a)", "tract"))
    durs.append(C_SEG)
    vowel_idx.append(-1)
    edges = np.concatenate([[0], np.cumsum(durs)])
    total = edges[-1]
    nfr = int(total * SR / FRAME)
    # frame schedule of tract params at key frames (every KEY frames) by raised-cosine crossfades at the segment boundaries
    tk = np.arange(0, nfr + KEY, KEY) * FRAME / SR
    P = np.empty((len(tk), len(PMIN)))
    seg = np.clip(np.searchsorted(edges, tk, side="right") - 1, 0, len(targets) - 1)
    for n, (t_, s_) in enumerate(zip(tk, seg)):
        p = targets[s_].copy()
        d0 = t_ - edges[s_]
        d1 = edges[s_ + 1] - t_
        if s_ > 0 and d0 < TRANS / 2:
            a = 0.5 - 0.5 * np.cos(
                np.pi * (d0 + TRANS / 2) / TRANS
            )  # weight of the current target
            p = targets[s_ - 1] * (1 - a) + targets[s_] * a
        elif s_ < len(targets) - 1 and d1 < TRANS / 2:
            a = 0.5 - 0.5 * np.cos(
                np.pi * (TRANS / 2 - d1) / TRANS
            )  # weight of the next target
            p = targets[s_] * (1 - a) + targets[s_ + 1] * a
        P[n] = p
    # velum: 30% of tokens open 0.1-0.4 cm2 over their vowel segment, smoothed through the same crossfade
    vel_tok = np.where(
        rng.random(ntok) < velum_prob,
        rng.uniform(velum_range[0], velum_range[1], ntok),
        0.0,
    )
    vel_seg = np.zeros(len(targets))
    for si, vi in enumerate(vowel_idx):
        if vi >= 0:
            vel_seg[si] = vel_tok[vi]
    vel_key = np.interp(tk, (edges[:-1] + edges[1:]) / 2, vel_seg)
    vel_key = ss.savgol_filter(vel_key, 5, 1) if len(vel_key) > 5 else vel_key
    # keyframe tubes
    keys = [tube(P[n], spk, velum=vel_key[n]) for n in range(len(tk))]
    # glottis: quality, pressure, aspiration, F0 contour (declination + accents)
    q = rng.uniform(*q_range)
    asp = rng.uniform(-40, -10)
    pr = rng.uniform(6000, 12000)
    f0c = rng.uniform(*band)
    tf = np.arange(nfr) * FRAME / SR
    decl = -rng.uniform(1.0, 3.0) * (tf / total - 0.5)  # semitones, +-1..1.5 st
    acc = np.zeros(nfr)
    for i in range(ntok):
        c = edges[2 * i + 1] + V_SEG / 2
        acc += (
            rng.uniform(2, 4)
            * rng.choice([-1, 1])
            * np.exp(-0.5 * ((tf - c) / 0.08) ** 2)
            * 0.5
        )
    f0 = f0c * 2 ** ((decl + acc) / 12)
    g = glottis_shape(q)
    g[10] = asp
    g[1] = pr
    # synthesise
    v.synthesis_reset()
    t0 = keys[0]
    v.synthesis_add_tube(
        0,
        t0["tube_length"],
        t0["tube_area"],
        t0["tube_articulator"],
        t0["incisor_position"],
        0.0,
        t0["tongue_tip_side_elevation"],
        g,
    )
    out = []
    for i in range(nfr):
        a, b = divmod(i, KEY)
        w_ = b / KEY
        ka, kb = keys[a], keys[min(a + 1, len(keys) - 1)]
        L = ka["tube_length"] * (1 - w_) + kb["tube_length"] * w_
        A = ka["tube_area"] * (1 - w_) + kb["tube_area"] * w_
        inc = ka["incisor_position"] * (1 - w_) + kb["incisor_position"] * w_
        tts = (
            ka["tongue_tip_side_elevation"] * (1 - w_)
            + kb["tongue_tip_side_elevation"] * w_
        )
        vm = ka["velum_opening"] * (1 - w_) + kb["velum_opening"] * w_
        g[0] = f0[i]
        out.append(
            v.synthesis_add_tube(FRAME, L, A, ka["tube_articulator"], inc, vm, tts, g)
        )
    y = np.concatenate(out)
    meta = dict(
        band=list(band),
        f0_center=float(f0c),
        q=float(q),
        asp_db=float(asp),
        pressure=float(pr),
        total_s=float(total),
        tokens=[
            dict(
                vowel=VOWELS[order[i]],
                t0=float(edges[2 * i + 1]),
                t1=float(edges[2 * i + 2]),
                velum=float(vel_tok[i]),
                f0=float(
                    np.median(
                        f0[
                            int(edges[2 * i + 1] * SR / FRAME) : int(
                                edges[2 * i + 2] * SR / FRAME
                            )
                        ]
                    )
                ),
            )
            for i in range(ntok)
        ],
    )
    return y, meta


def _mulaw(x, mu=255.0, bits=8):
    """G.711-style companding: compress, quantise to 2**bits levels, expand."""
    x = np.clip(x, -1, 1)
    c = np.sign(x) * np.log1p(mu * np.abs(x)) / np.log1p(mu)
    q = np.round((c + 1) / 2 * (2**bits - 1)) / (2**bits - 1) * 2 - 1
    return np.sign(q) * ((1 + mu) ** np.abs(q) - 1) / mu


def channel_phone(y, seed):
    rng = np.random.default_rng(seed)
    x = ss.resample_poly(y, SR_OUT // 100, SR // 100)
    rt60 = rng.uniform(0.05, 0.4)
    drr = rng.uniform(5, 20)
    n = int(rt60 * SR_OUT)
    tail = rng.standard_normal(n) * np.exp(-6.9 * np.arange(n) / (rt60 * SR_OUT))
    tail *= 10 ** (-drr / 20) / np.sqrt((tail**2).sum())
    x = ss.fftconvolve(x, np.concatenate([[1.0], tail]))[: len(x)]
    snr = rng.uniform(10, 20)
    x = x + rng.standard_normal(len(x)) * np.sqrt((x**2).mean() / 10 ** (snr / 10))
    x = x / (np.abs(x).max() * 1.05)
    z = ss.resample_poly(x, 1, 2)  # 8 kHz
    sos = ss.butter(4, [300, 3400], btype="bandpass", fs=8000, output="sos")
    z = ss.sosfiltfilt(sos, z)
    z = z / (np.abs(z).max() * 1.05)
    z = _mulaw(z)
    x = ss.resample_poly(z, 2, 1)[: len(x)]
    x = x / (np.abs(x).max() * 1.05 + 1e-12)
    return x.astype(np.float32), dict(
        rt60=float(rt60),
        drr_db=float(drr),
        snr_db=float(snr),
        band_hz=[300, 3400],
        codec="mulaw8",
    )
