"""Realistic vowel benchmark generator (VocalTractLab JD3 tubes; GPL-3.0 dependency, bench only).

A speaker = JD3 vowel tube shapes with a per-speaker per-vowel articulation deviation, pharynx and oral section lengths
scaled by k_p, k_o (total tract length L, log(k_p/k_o) ~ N(0, 0.05) after Fitch & Giedd 1999).  An utterance = a CVCVC...
sequence (one vowel per token, 4 tokens per vowel, coarticulated by raised-cosine parameter transitions between targets),
synthesised with synthesis_add_tube (time-domain transmission-line model incl. subglottal, nasal, sinuses) and the geometric
glottis, then passed through a channel (16 kHz, synthetic room impulse response, noise).  Truth: truth_tds.py.
"""
import numpy as np
import scipy.signal as ss
import vocaltractlab_cython as v

VOWELS = ["a", "e", "i", "o", "u", "E", "I", "O", "U", "@"]
CONS = ["tt-alveolar-lateral", "ll-labial-closure", "tb-velar-closure", "tt-alveolar-closure"]
CTX = dict(a="a", e="i", i="i", o="u", u="u", E="a", I="i", O="u", U="u")
CTX["@"] = "a"
NP = 16  # pharynx sections scaled by k_p
FRAME = 110  # samples per synthesis state (44.1 kHz)
KEY = 8  # tube recomputed every KEY frames, linear in between
SR = 44100
SR_OUT = 16000
V_SEG, C_SEG, TRANS = 0.200, 0.080, 0.070  # s
PARAM_INFO = v.get_param_info("tract")
PMIN = np.array([p["min"] for p in PARAM_INFO])
PMAX = np.array([p["max"] for p in PARAM_INFO])
DEV_SPEAKER_VOWEL = 0.02  # sd of the per-speaker, per-vowel articulation deviation, fraction of the parameter range
LP0 = sum([0.443] * NP)
BANDS = [(100, 150), (150, 200), (200, 250), (250, 300), (300, 350)]


def draw_speaker(seed, length_cm):
    """Speaker with tract length (the 40 pharynx+mouth sections) length_cm."""
    rng = np.random.default_rng(seed)
    t = v.tract_state_to_tube_state(v.get_shape("a", "tract"))
    lp = t["tube_length"][:NP].sum()
    lo = t["tube_length"][NP:].sum()
    r = np.exp(rng.normal(0, 0.05))  # k_p / k_o
    ko = length_cm / (r * lp + lo)  # nominal /a/ lengths define the scale, the actual L follows the vowel tube
    kp = r * ko
    dev = {w: rng.normal(0, DEV_SPEAKER_VOWEL, len(PMIN)) * (PMAX - PMIN) for w in VOWELS}
    return dict(seed=int(seed), length_cm=float(length_cm), kp=float(kp), ko=float(ko), dev={w: d.tolist() for w, d in dev.items()})


def vowel_params(spk, w):
    return np.clip(v.get_shape(w, "tract") + np.array(spk["dev"][w]), PMIN, PMAX)


def tube(params, spk, velum=0.0):
    t = v.tract_state_to_tube_state(params)
    ln = np.array(t["tube_length"], float)
    ln[:NP] *= spk["kp"]
    ln[NP:] *= spk["ko"]
    scale = ln.sum() / np.sum(t["tube_length"])
    return dict(tube_length=ln, tube_area=np.array(t["tube_area"], float), tube_articulator=np.array(t["tube_articulator"], np.int32),
                incisor_position=t["incisor_position"] * scale, tongue_tip_side_elevation=t["tongue_tip_side_elevation"],
                velum_opening=float(velum))


def ref_tube(w):
    """The reference speaker's (unscaled, undeviated) vowel tube."""
    return tube(v.get_shape(w, "tract"), dict(kp=1.0, ko=1.0))


def vowel_tube(spk, w):
    """The static tube whose resonances are the truth for vowel w of this speaker."""
    return tube(vowel_params(spk, w), spk)


def glottis_shape(q):
    """q in [0,1]: 0 pressed, 0.5 modal, 1 breathy."""
    p, m, b = (v.get_shape(n, "glottis") for n in ("pressed", "modal", "breathy"))
    return p + (m - p) * 2 * q if q < 0.5 else m + (b - m) * (2 * q - 1)


def utterance(spk, band, seed, tokens_per_vowel=4):
    rng = np.random.default_rng(seed)
    order = rng.permutation(np.repeat(np.arange(len(VOWELS)), tokens_per_vowel))
    ntok = len(order)
    # target timeline: C0 V1 C1 V2 ... (targets = parameter vectors), boundaries at segment ends
    targets, durs, vowel_idx = [], [], []
    ctx_seq = []
    for i, vi in enumerate(order):
        w = VOWELS[vi]
        c = CONS[rng.integers(len(CONS))]
        targets.append(v.get_shape(f"{c}({CTX[w]})", "tract")); durs.append(C_SEG); vowel_idx.append(-1)
        targets.append(vowel_params(spk, w)); durs.append(V_SEG); vowel_idx.append(i)
    targets.append(v.get_shape(f"{CONS[0]}(a)", "tract")); durs.append(C_SEG); vowel_idx.append(-1)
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
            a = 0.5 - 0.5 * np.cos(np.pi * (d0 + TRANS / 2) / TRANS)  # weight of the current target
            p = targets[s_ - 1] * (1 - a) + targets[s_] * a
        elif s_ < len(targets) - 1 and d1 < TRANS / 2:
            a = 0.5 - 0.5 * np.cos(np.pi * (TRANS / 2 - d1) / TRANS)  # weight of the next target
            p = targets[s_] * (1 - a) + targets[s_ + 1] * a
        P[n] = p
    # velum: 30% of tokens open 0.1-0.4 cm2 over their vowel segment, smoothed through the same crossfade
    vel_tok = np.where(rng.random(ntok) < 0.3, rng.uniform(0.1, 0.4, ntok), 0.0)
    vel_seg = np.zeros(len(targets))
    for si, vi in enumerate(vowel_idx):
        if vi >= 0: vel_seg[si] = vel_tok[vi]
    vel_key = np.interp(tk, (edges[:-1] + edges[1:]) / 2, vel_seg)
    vel_key = ss.savgol_filter(vel_key, 5, 1) if len(vel_key) > 5 else vel_key
    # keyframe tubes
    keys = [tube(P[n], spk, velum=vel_key[n]) for n in range(len(tk))]
    # glottis: quality, pressure, aspiration, F0 contour (declination + accents)
    q = rng.uniform(0, 1)
    asp = rng.uniform(-40, -10)
    pr = rng.uniform(6000, 12000)
    f0c = rng.uniform(*band)
    tf = np.arange(nfr) * FRAME / SR
    decl = -rng.uniform(1.0, 3.0) * (tf / total - 0.5)  # semitones, +-1..1.5 st
    acc = np.zeros(nfr)
    for i in range(ntok):
        c = edges[2 * i + 1] + V_SEG / 2
        acc += rng.uniform(2, 4) * rng.choice([-1, 1]) * np.exp(-0.5 * ((tf - c) / 0.08) ** 2) * 0.5
    f0 = f0c * 2 ** ((decl + acc) / 12)
    g = glottis_shape(q)
    g[10] = asp; g[1] = pr
    # synthesise
    v.synthesis_reset()
    t0 = keys[0]
    v.synthesis_add_tube(0, t0["tube_length"], t0["tube_area"], t0["tube_articulator"], t0["incisor_position"], 0.0, t0["tongue_tip_side_elevation"], g)
    out = []
    for i in range(nfr):
        a, b = divmod(i, KEY)
        w_ = b / KEY
        ka, kb = keys[a], keys[min(a + 1, len(keys) - 1)]
        L = ka["tube_length"] * (1 - w_) + kb["tube_length"] * w_
        A = ka["tube_area"] * (1 - w_) + kb["tube_area"] * w_
        inc = ka["incisor_position"] * (1 - w_) + kb["incisor_position"] * w_
        tts = ka["tongue_tip_side_elevation"] * (1 - w_) + kb["tongue_tip_side_elevation"] * w_
        vm = ka["velum_opening"] * (1 - w_) + kb["velum_opening"] * w_
        g[0] = f0[i]
        out.append(v.synthesis_add_tube(FRAME, L, A, ka["tube_articulator"], inc, vm, tts, g))
    y = np.concatenate(out)
    meta = dict(band=list(band), f0_center=float(f0c), q=float(q), asp_db=float(asp), pressure=float(pr), total_s=float(total),
                tokens=[dict(vowel=VOWELS[order[i]], t0=float(edges[2 * i + 1]), t1=float(edges[2 * i + 2]), velum=float(vel_tok[i]),
                             f0=float(np.median(f0[int(edges[2 * i + 1] * SR / FRAME): int(edges[2 * i + 2] * SR / FRAME)]))) for i in range(ntok)])
    return y, meta


def channel(y, seed):
    """Resample to 16 kHz, add a synthetic room response (exp-decay noise tail, RT60 0.05-0.4 s, direct-to-reverberant 5-20 dB) and white noise (SNR 15-40 dB)."""
    rng = np.random.default_rng(seed)
    x = ss.resample_poly(y, SR_OUT // 100, SR // 100)  # 160/441
    rt60 = rng.uniform(0.05, 0.4)
    drr = rng.uniform(5, 20)
    n = int(rt60 * SR_OUT)
    tail = rng.standard_normal(n) * np.exp(-6.9 * np.arange(n) / (rt60 * SR_OUT))
    tail *= 10 ** (-drr / 20) / np.sqrt((tail**2).sum())
    h = np.concatenate([[1.0], tail])
    x = ss.fftconvolve(x, h)[: len(x)]
    snr = rng.uniform(15, 40)
    x = x + rng.standard_normal(len(x)) * np.sqrt((x**2).mean() / 10 ** (snr / 10))
    x = x / (np.abs(x).max() * 1.05)
    return x.astype(np.float32), dict(rt60=float(rt60), drr_db=float(drr), snr_db=float(snr))
