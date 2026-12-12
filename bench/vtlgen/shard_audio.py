"""Audio shard of the M3b benchmark: utterances as int16 PCM (16 kHz) with the vowel intervals of the generator (no truth, no features).
   python3 shard_audio.py MANIFEST.json OUTDIR SHARD/NSHARDS --arm clean|stress [--group dev|test|all] [--procs N]
Per utterance: OUTDIR/<speaker id>.<arm>.b<band>.i16 (raw little-endian) and one line in OUTDIR/index_<k>of<n>.jsonl
(id, arm, band, f0_center, channel, seed, intervals [vowel, t0, t1, f0, velum]).  Truth is not recomputed here (dev truth: bench-truth artifacts of run 48908362881).
The manifest's `arms` entry (v3) sets tokens per vowel, glottis quality range, velum and channel; without it (the old dev manifest) the clean defaults apply."""

import sys, os, json, time
import numpy as np
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen, gen_v3


def load_base(name):
    import vocaltractlab_cython as v

    if name != "JD3":
        v.VocalTractLabApi._close()
        v.VocalTractLabApi._initialize(os.environ["BENCH_JD2_PATH"])


DEFAULT_ARMS = dict(
    clean=dict(
        tokens_per_vowel=4,
        q_range=[0.0, 1.0],
        velum_prob=0.3,
        velum_range=[0.1, 0.4],
        channel="room",
        seed_offset=0,
    ),
    stress=dict(
        tokens_per_vowel=2,
        q_range=[0.85, 1.0],
        velum_prob=1.0,
        velum_range=[0.2, 0.4],
        channel="phone",
        seed_offset=500000000,
    ),
)


def job(a):
    spk, band_i, seed, arm = a
    y, meta = gen_v3.utterance(
        spk,
        gen.BANDS[band_i],
        seed,
        tokens_per_vowel=arm["tokens_per_vowel"],
        q_range=tuple(arm["q_range"]),
        velum_prob=arm["velum_prob"],
        velum_range=tuple(arm["velum_range"]),
    )
    x, ch = (gen_v3.channel_phone if arm["channel"] == "phone" else gen.channel)(
        y, seed + 1
    )
    return band_i, seed, meta, ch, np.round(np.clip(x, -1, 1) * 32767).astype("<i2")


def main():
    man = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    k, n = map(int, sys.argv[3].split("/"))
    armname = sys.argv[sys.argv.index("--arm") + 1]
    group = sys.argv[sys.argv.index("--group") + 1] if "--group" in sys.argv else "all"
    procs = int(sys.argv[sys.argv.index("--procs") + 1]) if "--procs" in sys.argv else 2
    arm = man.get("arms", DEFAULT_ARMS)[armname]
    spks = [s for s in man["speakers"] if group in ("all", s["group"])][k::n]
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    idx = open(f"{out}/index_{k}of{n}.jsonl", "a")
    for base in sorted({s["base"] for s in spks}):
        load_base(base)
        for s in [s for s in spks if s["base"] == base]:
            spk = gen.draw_speaker(s["seed"], s["length_cm"])
            with Pool(procs, initializer=load_base, initargs=(base,)) as p:
                res = p.map(
                    job,
                    [
                        (spk, b, s["seed"] * 10 + b + arm["seed_offset"], arm)
                        for b in range(len(gen.BANDS))
                    ],
                )
            for band_i, seed, meta, ch, x in res:
                name = f"{s['id']}.{armname}.b{band_i}"
                x.tofile(f"{out}/{name}.i16")
                iv = [
                    [t["vowel"], t["t0"], t["t1"], t["f0"], t["velum"]]
                    for t in meta["tokens"]
                ]
                idx.write(
                    json.dumps(
                        dict(
                            name=name,
                            id=s["id"],
                            arm=armname,
                            band=band_i,
                            f0_center=meta["f0_center"],
                            q=meta["q"],
                            channel=ch,
                            seed=seed,
                            n=int(len(x)),
                            intervals=iv,
                        )
                    )
                    + "\n"
                )
            idx.flush()
            print(f"{s['id']} {armname} done {time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
