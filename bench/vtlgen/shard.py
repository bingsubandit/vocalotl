"""Generate one shard of the benchmark: truth, utterances, channel, DAP features.  Usage:
   python3 shard.py MANIFEST.json OUTDIR SHARD/NSHARDS [--procs N]
Writes OUTDIR/shard_<k>of<n>.pkl (truth + token features; no audio is stored)."""
import sys, os, json, pickle, time
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import gen, truth, truth_tds, features


def load_base(name):
    import vocaltractlab_cython as v
    if name != "JD3":
        v.VocalTractLabApi._close(); v.VocalTractLabApi._initialize(os.environ["BENCH_JD2_PATH"])


def reference(base):
    load_base(base)
    return {w: truth_tds.reference_formants(gen.ref_tube(w)).tolist() for w in gen.VOWELS}


def speaker_truth(spk, ref):
    out = {}
    for w in gen.VOWELS:
        t = gen.vowel_tube(spk, w)
        F, amb = truth_tds.formants_tds(t, ref_tube=gen.ref_tube(w), ref_f=ref[w])
        out[w] = dict(F=F.tolist(), amb=amb.tolist())
    return out


def utt_job(a):
    spk, band_i, seed = a
    y, meta = gen.utterance(spk, gen.BANDS[band_i], seed)
    x, ch = gen.channel(y, seed + 1)
    iv = [((i, tk["vowel"]), tk["t0"], tk["t1"]) for i, tk in enumerate(meta["tokens"])]
    toks = features.utterance_tokens(x, iv)
    return dict(band=band_i, meta=meta, channel=ch, tokens=toks)


def main():
    man = json.load(open(sys.argv[1])); out = sys.argv[2]
    k, n = map(int, sys.argv[3].split("/"))
    procs = int(sys.argv[sys.argv.index("--procs") + 1]) if "--procs" in sys.argv else 2
    truth_only = "--truth-only" in sys.argv
    spks = man["speakers"][k::n]
    t0 = time.time()
    res = []
    bases = sorted({s["base"] for s in spks})
    for base in bases:  # one base speaker per process pass (the API holds one active speaker)
        load_base(base)
        ref = reference(base)
        for s in [s for s in spks if s["base"] == base]:
            spk = gen.draw_speaker(s["seed"], s["length_cm"])
            tr = speaker_truth(spk, ref)
            if truth_only:
                utts = []
            else:
                with Pool(procs, initializer=load_base, initargs=(base,)) as p:
                    utts = p.map(utt_job, [(spk, b, s["seed"] * 10 + b) for b in range(len(gen.BANDS))])
            res.append(dict(spec=s, speaker={kk: spk[kk] for kk in ("length_cm", "kp", "ko")}, truth=tr, ref=ref, utts=utts))
            print(f"{s['id']} done {time.time()-t0:.0f}s", flush=True)
    os.makedirs(out, exist_ok=True)
    pickle.dump(res, open(f"{out}/{'truth' if truth_only else 'shard'}_{k}of{n}.pkl", "wb"))


if __name__ == "__main__":
    main()
