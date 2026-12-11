"""DAP features of real vowel tokens on the ceiling grid (bench/features.py), plus optional WORLD variants.
   python3 real_features.py DATA VOWELS_TSV_GZ OUT.pkl [--mic 1] [--world] [--procs 4] [--limit-utt N]
VCTK: mic1 only (alignment done on mic1).  Token key = (corpus, speaker, utterance, vowel phone, variant).
WORLD variants (--world, first 12 sentences per speaker; pyworld CheapTrick envelope, DIO/StoneMask F0, D4C aperiodicity):
  warp0.90 warp0.95 warp1.05 warp1.10  (envelope frequency axis scaled by alpha, F0 kept; expect s_hat x alpha)
  f0x0.70 f0x1.40                      (F0 scaled, envelope kept; expect s_hat unchanged)"""
import gzip, json, os, pickle, sys, time
import numpy as np
import soundfile as sf
from math import gcd
from multiprocessing import Pool
from scipy.signal import resample_poly
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import features as Fz

WARPS = [0.90, 0.95, 1.05, 1.10]
F0X = [0.70, 1.40]


def load(path):
    x, fs = sf.read(path, dtype="float64")
    if x.ndim > 1: x = x.mean(1)
    if fs != Fz.FS:
        g = gcd(int(fs), Fz.FS); x = resample_poly(x, Fz.FS // g, int(fs) // g)
    return x


def world_variants(x):
    import pyworld as pw
    fs = Fz.FS
    f0, t = pw.dio(x, fs, f0_floor=60, f0_ceil=500); f0 = pw.stonemask(x, f0, t, fs)
    sp = pw.cheaptrick(x, f0, t, fs); ap = pw.d4c(x, f0, t, fs)
    nb = sp.shape[1]; fr = np.arange(nb) / (nb - 1) * fs / 2
    out = {}
    for a in WARPS:  # sp_w(f) = sp(f / a): formants move to a * f
        spw = np.array([np.interp(fr / a, fr, row) for row in sp])
        out[f"warp{a:.2f}"] = pw.synthesize(f0, spw, ap, fs)[: len(x)]
    for r in F0X:
        out[f"f0x{r:.2f}"] = pw.synthesize(f0 * r, sp, ap, fs)[: len(x)]
    return out


def job(a):
    corp, spk, utt, path, ivs, world = a
    x = load(path)
    xs = {"orig": x}
    if world:
        try: xs.update(world_variants(x))
        except Exception as e: print("world failed", spk, utt, e, flush=True)
    res = []
    for var, y in xs.items():
        if len(y) < len(x): y = np.pad(y, (0, len(x) - len(y)))
        iv = [((corp, spk, utt, ph, var, j), s0, s1) for j, (ph, s0, s1) in enumerate(ivs)]
        res += Fz.utterance_tokens(y, iv)
    return res


def main():
    data, vowels, outp = sys.argv[1:4]
    procs = int(sys.argv[sys.argv.index("--procs") + 1]) if "--procs" in sys.argv else 4
    lim = int(sys.argv[sys.argv.index("--limit-utt") + 1]) if "--limit-utt" in sys.argv else 0
    world = "--world" in sys.argv
    man = json.load(open(f"{data}/manifest.json"))
    iv = {}
    for l in gzip.open(vowels, "rt"):
        c, s, u, ph, s0, s1 = l.split(); iv.setdefault((c, s, u), []).append((ph, float(s0), float(s1)))
    jobs = []
    for corp in ("vctk", "libri"):
        for s, d in sorted(man[corp].items()):
            for k, u in enumerate(d["utts"][:lim] if lim else d["utts"]):
                p = f"{data}/{corp}/{s}/{u}" + ("_mic1" if corp == "vctk" else "") + ".flac"
                if (corp, s, u) in iv and os.path.exists(p): jobs.append((corp, s, u, p, iv[(corp, s, u)], world and k < 12))
    t0 = time.time()
    with Pool(procs) as p:
        toks = [t for r in p.imap_unordered(job, jobs, chunksize=2) for t in r]
    meta = {c: {s: dict(gender=d["gender"]) for s, d in man[c].items()} for c in ("vctk", "libri")}
    pickle.dump(dict(tokens=toks, meta=meta), open(outp, "wb"))
    print(f"{len(jobs)} utterances, {len(toks)} tokens, {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
