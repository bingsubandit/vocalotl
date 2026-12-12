"""Diagnostic generator (dev speakers only): the ladder R1..R4 of bench/DIAGNOSTIC.md, built on bench/vtlgen/gen.py (not modified).
  R1  steady vowels (no consonants), flat F0 110 Hz, modal voice (q 0.5, aspiration -25 dB, pressure 8000), no velum, clean 16 kHz
  R2  R1 with each F0 band (flat at the band centre)
  R3  R2 + F0 contour (declination + accents) + voice quality, pressure and aspiration drawn as in gen.py
  R4a R3 + consonant contexts (coarticulation) + velum opening on 30% of tokens
  R4  R4a + channel (room response, noise): the full generator"""
import os, sys
import numpy as np
import scipy.signal as ss
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "vtlgen"))
import gen
import vocaltractlab_cython as v

RUNGS = {"R1": dict(flat=True, nuis=False, cvc=False, velum=False, chan=False),
         "R2": dict(flat=True, nuis=False, cvc=False, velum=False, chan=False),
         "R3": dict(flat=False, nuis=True, cvc=False, velum=False, chan=False),
         "R4a": dict(flat=False, nuis=True, cvc=True, velum=True, chan=False),
         "R4": dict(flat=False, nuis=True, cvc=True, velum=True, chan=True)}


def utterance(spk, f0c, seed, flat, nuis, cvc, velum, tokens_per_vowel=2):
    rng = np.random.default_rng(seed)
    V = gen.VOWELS
    order = rng.permutation(np.repeat(np.arange(len(V)), tokens_per_vowel))
    ntok = len(order)
    targets, durs, vidx = [], [], []
    for i, vi in enumerate(order):
        w = V[vi]
        if cvc:
            c = gen.CONS[rng.integers(len(gen.CONS))]
            targets.append(v.get_shape(f"{c}({gen.CTX[w]})", "tract")); durs.append(gen.C_SEG); vidx.append(-1)
        targets.append(gen.vowel_params(spk, w)); durs.append(gen.V_SEG); vidx.append(i)
    if cvc:
        targets.append(v.get_shape(f"{gen.CONS[0]}(a)", "tract")); durs.append(gen.C_SEG); vidx.append(-1)
    edges = np.concatenate([[0], np.cumsum(durs)]); total = edges[-1]
    nfr = int(total * gen.SR / gen.FRAME)
    tk = np.arange(0, nfr + gen.KEY, gen.KEY) * gen.FRAME / gen.SR
    seg = np.clip(np.searchsorted(edges, tk, side="right") - 1, 0, len(targets) - 1)
    P = np.empty((len(tk), len(gen.PMIN))); T = gen.TRANS
    for n, (t_, s_) in enumerate(zip(tk, seg)):
        p = targets[s_].copy(); d0 = t_ - edges[s_]; d1 = edges[s_ + 1] - t_
        if s_ > 0 and d0 < T / 2:
            a = 0.5 - 0.5 * np.cos(np.pi * (d0 + T / 2) / T); p = targets[s_ - 1] * (1 - a) + targets[s_] * a
        elif s_ < len(targets) - 1 and d1 < T / 2:
            a = 0.5 - 0.5 * np.cos(np.pi * (T / 2 - d1) / T); p = targets[s_] * (1 - a) + targets[s_ + 1] * a
        P[n] = p
    vel_tok = np.where(rng.random(ntok) < 0.3, rng.uniform(0.1, 0.4, ntok), 0.0) if velum else np.zeros(ntok)
    vel_seg = np.zeros(len(targets))
    for si, vi in enumerate(vidx):
        if vi >= 0: vel_seg[si] = vel_tok[vi]
    vel_key = np.interp(tk, (edges[:-1] + edges[1:]) / 2, vel_seg)
    keys = [gen.tube(P[n], spk, velum=vel_key[n]) for n in range(len(tk))]
    if nuis:
        q, asp, pr = rng.uniform(0, 1), rng.uniform(-40, -10), rng.uniform(6000, 12000)
    else:
        q, asp, pr = 0.5, -25.0, 8000.0
    tf = np.arange(nfr) * gen.FRAME / gen.SR
    f0 = np.full(nfr, float(f0c))
    if not flat:
        decl = -rng.uniform(1.0, 3.0) * (tf / total - 0.5)
        acc = np.zeros(nfr)
        for i in range(ntok):
            vs = [k for k, x in enumerate(vidx) if x == i][0]
            c = (edges[vs] + edges[vs + 1]) / 2
            acc += rng.uniform(2, 4) * rng.choice([-1, 1]) * np.exp(-0.5 * ((tf - c) / 0.08) ** 2) * 0.5
        f0 = f0c * 2 ** ((decl + acc) / 12)
    g = gen.glottis_shape(q); g[10] = asp; g[1] = pr
    v.synthesis_reset(); t0 = keys[0]
    v.synthesis_add_tube(0, t0["tube_length"], t0["tube_area"], t0["tube_articulator"], t0["incisor_position"], 0.0, t0["tongue_tip_side_elevation"], g)
    out = []
    for i in range(nfr):
        a, b = divmod(i, gen.KEY); w_ = b / gen.KEY
        ka, kb = keys[a], keys[min(a + 1, len(keys) - 1)]
        L = ka["tube_length"] * (1 - w_) + kb["tube_length"] * w_; A = ka["tube_area"] * (1 - w_) + kb["tube_area"] * w_
        inc = ka["incisor_position"] * (1 - w_) + kb["incisor_position"] * w_
        tts = ka["tongue_tip_side_elevation"] * (1 - w_) + kb["tongue_tip_side_elevation"] * w_
        vm = ka["velum_opening"] * (1 - w_) + kb["velum_opening"] * w_
        g[0] = f0[i]
        out.append(v.synthesis_add_tube(gen.FRAME, L, A, ka["tube_articulator"], inc, vm, tts, g))
    y = np.concatenate(out)
    ivs = []
    for i in range(ntok):
        vs = [k for k, x in enumerate(vidx) if x == i][0]
        ivs.append(((i, V[order[i]]), float(edges[vs]), float(edges[vs + 1])))
    return y, ivs, dict(q=float(q), asp=float(asp), pr=float(pr))
