"""Diagnostic shard (dev speakers only).  python3 diag_shard.py MANIFEST OUTDIR k/n   -> OUTDIR/diag_<k>of<n>.pkl
Speakers: the first 4 dev speakers of each tract-length bin (24), 2 tokens per vowel; rungs R1 (1 band), R2, R3, R4a, R4 (5 bands each)."""
import json, os, pickle, sys, time
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "vtlgen"))
import gen, gen_diag, diag_features as DF

CENTERS = [125.0, 175.0, 225.0, 275.0, 325.0]


def job(a):
    spk, rung, band, seed = a
    cfg = gen_diag.RUNGS[rung]
    f0c = 110.0 if rung == "R1" else (CENTERS[band] if cfg["flat"] else np.random.default_rng(seed).uniform(*gen.BANDS[band]))
    y, ivs, meta = gen_diag.utterance(spk, f0c, seed, cfg["flat"], cfg["nuis"], cfg["cvc"], cfg["velum"])
    if cfg["chan"]: x, ch = gen.channel(y, seed + 1)
    else:
        import scipy.signal as ss
        x = ss.resample_poly(y, 160, 441); x = x / (np.abs(x).max() * 1.05)
    return dict(rung=rung, band=band, f0c=float(f0c), meta=meta, tokens=DF.utterance_tokens(x, ivs))


def main():
    man = json.load(open(sys.argv[1])); out = sys.argv[2]; k, n = map(int, sys.argv[3].split("/"))
    dev = [s for s in man["speakers"] if s["group"] == "dev"]
    sel = [s for b in range(6) for s in [x for x in dev if x["bin"] == b][:4]][k::n]
    res = []; t0 = time.time()
    for s in sel:
        spk = gen.draw_speaker(s["seed"], s["length_cm"])
        jobs = [(spk, "R1", 0, s["seed"] * 10)] + [(spk, r, b, s["seed"] * 10 + b) for r in ("R2", "R3", "R4a", "R4") for b in range(5)]
        with Pool(2) as p: utts = p.map(job, jobs)
        res.append(dict(spec=s, utts=utts)); print(s["id"], f"{time.time()-t0:.0f}s", flush=True)
    os.makedirs(out, exist_ok=True)
    pickle.dump(res, open(f"{out}/diag_{k}of{n}.pkl", "wb"))


if __name__ == "__main__": main()
