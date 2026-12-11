"""Formant extraction on real vowel tokens: 4 finalist estimators x 5 ceilings (the estimators and ceiling grid of
../formants/estimators.py are imported unchanged). Writes one pickle per shard: for every token
(corpus, spk, utt, mic, vowel, f0) the F1..F3 frames and relative bandwidths per (config, ceiling).
Usage: python3 compute.py DATA_DIR VOWELS_TSV_GZ OUT_DIR [--shard i/n] [--limit-spk N] [--corpus vctk|libri]"""
import sys, os, json, gzip, pickle, time, argparse
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from multiprocessing import Pool
import parselmouth

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "formants"))
import estimators as E  # noqa: E402  (synth.FS = 16000)

FS = 16000
MIN_DUR = 0.080
CONFIGS = {"burg": ("burg", {}), "swlp": ("swlp", dict(order=10, M=16)), "ame": ("ame", dict(order=12, DQ=0.2)),
           "dap": ("dap", dict(order=10))}  # settings fixed by the synthetic dev set (../formants/dev_choice.json)

def load(path):
    x, fs = sf.read(path, dtype="float64")
    if x.ndim > 1: x = x.mean(1)
    if fs != FS:
        from math import gcd
        g = gcd(int(fs), FS); x = resample_poly(x, FS // g, int(fs) // g)
    return x

def f0_track(x):
    pt = parselmouth.Sound(x, FS).to_pitch_ac(time_step=0.01, pitch_floor=60, pitch_ceiling=500)
    t = pt.xs(); f = pt.selected_array["frequency"]
    return t, f

def utt_job(a):
    corp, spk, utt, mic, path, ivs = a
    x = load(path)
    t, f = f0_track(x)
    toks = []
    for ph, s0, s1 in ivs:
        if s1 - s0 < MIN_DUR: continue
        i0, i1 = int(s0 * FS), int(s1 * FS)
        seg = x[i0:i1]
        if len(seg) < int(MIN_DUR * FS): continue
        m = (t >= s0 + 0.15 * (s1 - s0)) & (t <= s1 - 0.15 * (s1 - s0)) & (f > 0)
        if m.sum() < 3: continue
        fv = f[m]
        f0med = float(np.median(fv))
        # per-sample F0 for AME/DAP: interpolate voiced frames inside the token, hold ends
        tv = t[(t >= s0) & (t <= s1) & (f > 0)]; fvv = f[(t >= s0) & (t <= s1) & (f > 0)]
        ts = (np.arange(len(seg)) / FS) + s0
        f0s = np.clip(np.interp(ts, tv, fvv) if len(tv) else np.full(len(seg), f0med), 60, 450)
        tok = dict(x=seg, f0=f0s)
        res = {}
        for name, (meth, par) in CONFIGS.items():
            for c in E.CEILS:
                F, bw = E.run(tok, meth, c, **par)
                res[(name, c)] = (F.astype(np.float32), bw.astype(np.float32))
        toks.append(dict(corp=corp, spk=spk, utt=utt, mic=mic, ph=ph, f0=f0med, dur=s1 - s0, res=res))
    return toks

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data"); ap.add_argument("vowels"); ap.add_argument("out")
    ap.add_argument("--shard", default="0/1"); ap.add_argument("--limit-spk", type=int, default=0)
    ap.add_argument("--limit-utt", type=int, default=0); ap.add_argument("--corpus", default="")
    ap.add_argument("--procs", type=int, default=4)
    a = ap.parse_args()
    k, n = map(int, a.shard.split("/"))
    man = json.load(open(f"{a.data}/manifest.json"))
    iv = {}
    for l in gzip.open(a.vowels, "rt"):
        c, s, u, ph, s0, s1 = l.split()
        iv.setdefault((c, s, u), []).append((ph, float(s0), float(s1)))
    jobs = []
    for corp in ("vctk", "libri"):
        if a.corpus and corp != a.corpus: continue
        for si, (s, d) in enumerate(sorted(man[corp].items())):
            if a.limit_spk and si >= a.limit_spk: break
            for u in (d["utts"][:a.limit_utt] if a.limit_utt else d["utts"]):
                for mic in ((1, 2) if corp == "vctk" else (0,)):
                    p = f"{a.data}/{corp}/{s}/{u}" + (f"_mic{mic}" if mic else "") + ".flac"
                    if (corp, s, u) in iv: jobs.append((corp, s, u, mic, p, iv[(corp, s, u)]))
    jobs = jobs[k::n]
    t0 = time.time()
    with Pool(a.procs) as p:
        out = [t for r in p.imap_unordered(utt_job, jobs, chunksize=2) for t in r]
    os.makedirs(a.out, exist_ok=True)
    pickle.dump(out, open(f"{a.out}/tokens_{k}of{n}.pkl", "wb"))
    print(f"shard {k}/{n}: {len(jobs)} utterance passes, {len(out)} tokens, {time.time()-t0:.0f}s")

if __name__ == "__main__":
    main()
