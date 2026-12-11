"""Generate the parity fixtures of the Rust crate from the M0 Python spikes (spikes/formants, spikes/formants-real).

usage: python3 tools/gen_fixtures.py OUT_DIR [REAL_CLIP.f32 REAL_CLIP.json]
needs numpy, scipy, praat-parselmouth. Writes synth.f32, synth.json (and real.f32, real.json with a clip).
The audio is stored as float32 and the reference is computed from exactly those float32 values.
"""
import sys, os, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SPIKE = os.path.join(HERE, "..", "..", "..", "spikes", "formants")
sys.path.insert(0, SPIKE)
import synth, estimators as E, run as R  # noqa: E402
import parselmouth  # noqa: E402

METHODS = {"lp": ("lp", dict(order=10)), "dap": ("dap", dict(order=10)), "burg": ("burg", {})}
FS = synth.FS


def nan2none(a):
    a = np.asarray(a, float)
    return [[None if not np.isfinite(v) else float(v) for v in r] if a.ndim > 1 else (None if not np.isfinite(r) else float(r))
            for r in a]


def token_ref(x, f0s_fn):
    """Reference frames of one token for every method and ceiling. f0s_fn(times) -> F0 per frame."""
    dur = len(x) / FS
    times = E.frame_times(dur)
    f0f = f0s_fn(times)
    out = {"f0_frames": [float(v) for v in f0f], "res": {}}
    tok = dict(x=x, f0=None)
    for name, (m, par) in METHODS.items():
        for c in E.CEILS:
            if m == "burg":
                F, bw = E.burg(tok, c)
            else:
                xs = x
                y, fs2 = E.prep(xs, c)
                frs = E.frames(y, fs2, times)
                F = np.full((len(times), 3), np.nan); bw = np.full(len(times), np.nan)
                fn = dict(lp=E.lp_autocorr, dap=E.lp_dap)[m]
                for i, fr in enumerate(frs):
                    a = fn(fr, par["order"], f0=float(f0f[i]), fs2=fs2)
                    f, b = E.poles_to_formants(a, fs2)
                    F[i] = f; bw[i] = np.mean(b / f)
            out["res"][f"{name}:{c}"] = {"F": nan2none(F), "bw": nan2none(bw)}
    return out


def huber_s(d):
    return float(np.exp(R.huber(np.concatenate(d))))


def write_set(outdir, name, toks, xs, mu_of, group_of, extra):
    allx = np.concatenate(xs).astype(np.float32)
    allx.tofile(f"{outdir}/{name}.f32")
    meta = dict(extra, tokens=[])
    off = 0
    for t, x in zip(toks, xs):
        t = dict(t); t["offset"] = off; t["n"] = len(x); off += len(x)
        meta["tokens"].append(t)
    # per-group selection exactly as run.py does it (fit criterion), s by Huber over the chosen ceiling
    for m in METHODS:
        sel = {}
        for g in sorted({t["group"] for t in meta["tokens"]}):
            idx = [i for i, t in enumerate(meta["tokens"]) if t["group"] == g]
            best = None; scores = {}
            for c in E.CEILS:
                d = np.concatenate([(np.log(np.array(meta["tokens"][i]["ref"]["res"][f"{m}:{c}"]["F"], float).reshape(-1, 3)) - np.log(mu_of(meta["tokens"][i]))).ravel() for i in idx])
                fin = np.isfinite(d)
                sc = 9 if fin.sum() < 10 else 1.4826 * np.median(np.abs(d[fin] - np.median(d[fin]))) + 0.5 * (1 - fin.mean())
                scores[c] = float(sc)
                if best is None or sc < best[0]: best = (sc, c)
            c = best[1]
            ds = [(np.log(np.array(meta["tokens"][i]["ref"]["res"][f"{m}:{c}"]["F"], float).reshape(-1, 3)) - np.log(mu_of(meta["tokens"][i]))).ravel() for i in idx]
            sel[str(g)] = dict(ceiling=c, s=huber_s(ds), scores=scores)
        meta.setdefault("selected", {})[m] = sel
    json.dump(meta, open(f"{outdir}/{name}.json", "w"))


def fix_none(F):
    return F  # None in JSON becomes NaN via float(None) guarded above


def main():
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    # ---- synthetic set: spike dev seed, 3 speakers, F0 bands 0, 2, 4
    toks = [t for t in synth.make_set(R.DEV_SEED, synth.DEV_VOWELS, 3) if t["band"] in (0, 2, 4)]
    xs, metas = [], []
    for t in toks:
        x = t["x"].astype(np.float32).astype(np.float64)
        xs.append(x)
        f0 = t["f0"]
        ref = token_ref(x, lambda times, f0=f0: f0[np.minimum((times * FS).astype(int), len(f0) - 1)])
        metas.append(dict(group=t["spk"], vowel=t["vowel"], band=t["band"], s_true=t["s"], f_true=[float(v) for v in t["F"][:3]],
                          f0_median=float(np.median(f0)), f0_p90=float(np.percentile(f0, 90)), ref=ref))
    mu = {v: [float(z) for z in synth.ref_formants(v)[:3]] for v in synth.VOWELS}
    write_set(out, "synth", metas, xs, lambda t: np.array(mu[t["vowel"]]), None,
              dict(fs=FS, norms=mu, seed=R.DEV_SEED, n_speakers=3, bands=[0, 2, 4]))
    # ---- real clip (LibriSpeech, 16 kHz float32) with MFA vowel intervals
    if len(sys.argv) > 3:
        x32 = np.fromfile(sys.argv[2], np.float32); cj = json.load(open(sys.argv[3]))
        sec = 15.0
        x32 = x32[: int(sec * FS)]; x = x32.astype(np.float64)
        arpa = {"iy": "i", "ih": "I", "eh": "E", "ae": "ae", "aa": "a", "ao": "o", "uh": "U", "uw": "u", "ah": "V", "er": "er"}
        snd = parselmouth.Sound(x, FS)
        pt = snd.to_pitch_ac(time_step=0.01, pitch_floor=60, pitch_ceiling=500)
        tp = pt.xs(); fp = pt.selected_array["frequency"]
        voiced = fp[fp > 0]; st = 12 * np.log2(voiced / 100)
        rm = []; rx = []
        for ph, s0, s1 in zip(cj["phones"], cj["ref_start"], cj["ref_end"]):
            if ph not in arpa or s1 > sec or s1 - s0 < 0.08: continue
            seg = x[int(s0 * FS): int(s1 * FS)]
            m = (tp >= s0 + .15 * (s1 - s0)) & (tp <= s1 - .15 * (s1 - s0)) & (fp > 0)
            if m.sum() < 3: continue
            f0med = float(np.median(fp[m]))
            sel = (tp >= s0) & (tp <= s1) & (fp > 0)
            def f0fn(times, s0=s0, sel=sel, f0med=f0med, seg=seg):
                ts = np.arange(len(seg)) / FS + s0
                f0s = np.clip(np.interp(ts, tp[sel], fp[sel]) if sel.any() else np.full(len(seg), f0med), 60, 450)
                return f0s[np.minimum((times * FS).astype(int), len(seg) - 1)]
            rx.append(seg)
            rm.append(dict(group=0, vowel=arpa[ph], start=s0, end=s1, ref=token_ref(seg, f0fn)))
        write_set(out, "real", rm, rx, lambda t: np.array(mu[t["vowel"]]), None,
                  dict(fs=FS, norms=mu, clip_seconds=sec, praat_f0=dict(
                      median_hz=float(np.median(voiced)), median_st=float(np.median(st)), p90_st=float(np.percentile(st, 90)),
                      sd_st=float(st.std()), voiced_frac=float((fp > 0).mean()))))
        # the real tokens are cut from the clip: store the whole clip once
        x32.tofile(f"{out}/real_clip.f32")
        os.remove(f"{out}/real.f32")


if __name__ == "__main__":
    main()
