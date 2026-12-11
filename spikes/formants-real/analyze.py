"""Consistency checks on real voices from the token shards written by compute.py.
Usage: python3 analyze.py DATA_DIR SHARD_DIR [OUT_JSON]
Dev speakers (VCTK dev split, mic1) fit the vowel norms mu_i(v) and the ceiling-selection state; nothing is tuned
on test speakers. Scale model: log F_ijv = log s + log mu_i(v) + e over F1..F3, Huber-pooled (../formants/run.py)."""
import sys, os, glob, json, pickle, random
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "formants"))
from run import huber  # noqa: E402
import estimators as E  # noqa: E402

CEILS = E.CEILS
EST = ["burg", "swlp", "ame", "dap"]
VARIANTS = [("burg", "fix5000"), ("burg", "fix5500")] + [(e, m) for e in EST for m in ("sel", "selKS")]
PHS = ["AA", "AE", "AH", "AO", "EH", "ER", "IH", "IY", "UH", "UW"]
NBOOT = 2000

def load_tokens(shards):
    toks = []
    for f in sorted(glob.glob(f"{shards}/tokens_*.pkl")):
        toks += pickle.load(open(f, "rb"))
    return toks

class Data:
    def __init__(self, toks, man):
        self.t = toks
        self.man = man
        self.by = {}  # (corp, spk, mic) -> token indices
        for i, t in enumerate(toks):
            self.by.setdefault((t["corp"], t["spk"], t["mic"]), []).append(i)
        self._lg, self._ks = {}, {}

    def raw(self, i, est, c):
        k = (i, est, c)
        if k not in self._lg:
            F = self.t[i]["res"][(est, c)][0].astype(float)
            with np.errstate(all="ignore"):
                self._lg[k] = np.log(np.where(F > 0, F, np.nan))
        return self._lg[k]

    def smooth(self, i, est, c):
        k = (i, est, c)
        if k not in self._ks:
            F, bw = self.t[i]["res"][(est, c)]
            Fs = E.kalman_smooth(F.astype(float), bw.astype(float))
            with np.errstate(all="ignore"):
                self._ks[k] = np.log(np.where(Fs > 0, Fs, np.nan))
        return self._ks[k]

    def frames(self, idx, est, c, ks):
        """Concatenated log-formants (n,3) and the phone index (n,) over tokens idx."""
        L, P = [], []
        for i in idx:
            a = self.smooth(i, est, c) if ks else self.raw(i, est, c)
            L.append(a); P.append(np.full(len(a), PHS.index(self.t[i]["ph"])))
        return np.concatenate(L), np.concatenate(P)

def resid(L, P, mu):
    return L - mu[P]

def fit_score(L, P, mu):
    d = resid(L, P, mu).ravel(); fin = np.isfinite(d)
    if fin.sum() < 10: return 9.0
    return 1.4826 * np.median(np.abs(d[fin] - np.median(d[fin]))) + 0.5 * (1 - fin.mean())

def choose_ceil(D, idx, est, mu):
    best = None
    for c in CEILS:
        L, P = D.frames(idx, est, c, False)
        sc = fit_score(L, P, mu)
        if best is None or sc < best[0]: best = (sc, c)
    return best[1]

def log_s(L, P, mu):
    return huber(resid(L, P, mu).ravel())

def scale(D, idx, est, mode, mu):
    """-> (ceiling, log s) for the tokens idx under variant mode."""
    if mode.startswith("fix"): c, ks = int(mode[3:]), False
    else: c, ks = choose_ceil(D, idx, est, mu), mode.endswith("KS")
    L, P = D.frames(idx, est, c, ks)
    return c, log_s(L, P, mu)

def fit_norms(D, dev, est, mode):
    """Vowel norms mu[ph, 0:3] (log Hz) from dev speakers (mic1) by alternating Huber fits; mean log s over dev = 0."""
    c0 = int(mode[3:]) if mode.startswith("fix") else 5500
    ks = mode.endswith("KS")
    ceil = {s: c0 for s in dev}
    mu = np.zeros((len(PHS), 3)); ls = {s: 0.0 for s in dev}
    for rnd in range(5):
        data = {s: D.frames(D.by[("vctk", s, 1)], est, ceil[s], ks and rnd >= 3) for s in dev}
        for it in range(3):
            if it > 0 or rnd > 0:
                for s in dev: ls[s] = log_s(*data[s], mu)
            for v in range(len(PHS)):
                for k in range(3):
                    x = np.concatenate([data[s][0][data[s][1] == v, k] - ls[s] for s in dev])
                    mu[v, k] = huber(x) if np.isfinite(x).sum() > 20 else np.nan
            mu[np.isnan(mu)] = np.nanmean(mu, 0)[np.where(np.isnan(mu))[1]]
            m = np.mean([log_s(*data[s], mu) for s in dev])
            mu += m
        if mode in ("sel", "selKS") and rnd in (1, 2):
            ceil = {s: choose_ceil(D, D.by[("vctk", s, 1)], est, mu) for s in dev}
    return mu, ceil

# ------------------------------------------------------------------ statistics
def icc21(a, b):
    x = np.stack([a, b], 1); n, k = x.shape
    gm = x.mean(); rm = x.mean(1); cm = x.mean(0)
    msr = k * ((rm - gm) ** 2).sum() / (n - 1)
    msc = n * ((cm - gm) ** 2).sum() / (k - 1)
    mse = ((x - rm[:, None] - cm[None, :] + gm) ** 2).sum() / ((n - 1) * (k - 1))
    return (msr - mse) / (msr + (k - 1) * mse + k * (msc - mse) / n)

def within_sex(a, b, sex):
    a, b = a.copy(), b.copy()
    for g in set(sex):
        m = np.array([s == g for s in sex]); mm = np.concatenate([a[m], b[m]]).mean()
        a[m] -= mm; b[m] -= mm
    return a, b

def boot(stat, n, rng, nb=NBOOT):
    """Percentile 95% CI of stat(index array) over speakers resampled with replacement."""
    v = [stat(rng.integers(0, n, n)) for _ in range(nb)]
    return np.nanpercentile(v, [2.5, 97.5])

def fmt(est, ci, p=2, pct=False):
    return f"{est:.{p}f} [{ci[0]:.{p}f}, {ci[1]:.{p}f}]"

def pair_stats(a, b, sex, rng):
    """a, b: log s of the same speakers under two conditions."""
    a, b, n = np.asarray(a), np.asarray(b), len(a)
    md = lambda i: np.median(np.abs(np.exp(a[i] - b[i]) - 1)) * 100
    ic = lambda i: icc21(a[i], b[i])
    aw, bw = within_sex(a, b, sex)
    iw = lambda i: icc21(aw[i], bw[i])
    allv = np.arange(n)
    return dict(medabs=(md(allv), boot(md, n, rng)), icc=(ic(allv), boot(ic, n, rng)), icc_within=(iw(allv), boot(iw, n, rng)),
                bias=(np.mean(np.exp(b - a) - 1) * 100, None), n=n)

def main(data, shards, out_json="results.json"):
    man = json.load(open(f"{data}/manifest.json"))
    D = Data(load_tokens(shards), man)
    dev = sorted(s for s, d in man["vctk"].items() if d["split"] == "dev")
    test = {"vctk": sorted(s for s, d in man["vctk"].items() if d["split"] == "test"), "libri": sorted(man["libri"])}
    sex = lambda c, ss: [man[c][s]["gender"] for s in ss]
    res = {}
    for est, mode in VARIANTS:
        name = f"{est} {mode}"
        rng = np.random.default_rng(7)
        mu, _ = fit_norms(D, dev, est, mode)
        R = {}
        for corp in ("vctk", "libri"):
            mic = 1 if corp == "vctk" else 0
            S = test[corp]; g = sex(corp, S); n = len(S)
            full, half, bins_, slopes, ceils = [], [], [], [], []
            for s in S:
                idx = D.by.get((corp, s, mic), [])
                c_all, ls_all = scale(D, idx, est, mode, mu); full.append(ls_all); ceils.append(c_all)
                ut = sorted(man[corp][s]["utts"]); r = random.Random(f"{s}-split"); r.shuffle(ut)
                hA = set(ut[: len(ut) // 2])
                ia = [i for i in idx if D.t[i]["utt"] in hA]; ib = [i for i in idx if D.t[i]["utt"] not in hA]
                half.append((scale(D, ia, est, mode, mu)[1], scale(D, ib, est, mode, mu)[1]))
                f0 = np.array([D.t[i]["f0"] for i in idx]); q = np.quantile(f0, [1 / 3, 2 / 3])
                b = np.digitize(f0, q)
                xs, ys = [], []
                for k in range(3):
                    sub = [i for i, bb in zip(idx, b) if bb == k]
                    L, P = D.frames(sub, est, c_all, mode.endswith("KS"))
                    xs.append(np.log(np.median([D.t[i]["f0"] for i in sub]))); ys.append(log_s(L, P, mu))
                slopes.append(np.polyfit(xs, ys, 1)[0])
            full, slopes = np.array(full), np.array(slopes); half = np.array(half)
            medf0 = np.array([np.median([D.t[i]["f0"] for i in D.by[(corp, s, mic)]]) for s in S])
            hi = medf0 > np.median(medf0)
            r1 = pair_stats(half[:, 0], half[:, 1], g, rng)
            sl = {}
            for lab, m in (("low-F0", ~hi), ("high-F0", hi), ("all", np.ones(n, bool))):
                v = slopes[m]; k = len(v)
                sl[lab] = (v.mean(), boot(lambda i: v[i].mean(), k, rng), k)
            isF = np.array([x == "F" for x in g])
            sv = np.exp(full)
            ratio = lambda i: sv[i][~isF[i]].mean() / sv[i][isF[i]].mean()
            def ratio_b(rr):
                v = []
                for _ in range(NBOOT):
                    iF = rr.choice(np.where(isF)[0], isF.sum()); iM = rr.choice(np.where(~isF)[0], (~isF).sum())
                    v.append(sv[iM].mean() / sv[iF].mean())
                return np.percentile(v, [2.5, 97.5])
            R[corp] = dict(stab=r1, slope=sl, ratio=(sv[~isF].mean() / sv[isF].mean(), ratio_b(rng)),
                           ceil_counts={c: int(sum(x == c for x in ceils)) for c in CEILS}, n=n)
            if corp == "vctk":
                s2 = []
                for s in S:
                    idx2 = D.by.get((corp, s, 2), [])
                    s2.append(scale(D, idx2, est, mode, mu)[1] if idx2 else np.nan)
                s2 = np.array(s2); ok = np.isfinite(s2)
                R[corp]["mic"] = pair_stats(full[ok], s2[ok], [x for x, o in zip(g, ok) if o], rng)
        res[name] = R
        print(f"done {name}", flush=True)
    write_md(res, man, dev, test, D)

def write_md(res, man, dev, test, D):
    L = []
    nt = {c: sum(1 for t in D.t if t["corp"] == c) for c in ("vctk", "libri")}
    L.append(f"tokens: {nt}; dev speakers (VCTK, fit only): {' '.join(dev)}")
    L.append(f"VCTK test speakers ({len(test['vctk'])}): {' '.join(test['vctk'])}")
    L.append(f"LibriSpeech test speakers ({len(test['libri'])}): {' '.join(test['libri'])}\n")
    for corp in ("vctk", "libri"):
        L.append(f"### {corp}: checks 1, 2, 4 (test speakers, n={len(test[corp])}; value [95% CI over speakers])\n")
        L.append("| variant | stab med abs % | stab ICC | stab ICC within-sex | slope low-F0 | slope high-F0 | slope all | M/F ratio of s |")
        L.append("|---|---|---|---|---|---|---|---|")
        for name, R in res.items():
            r = R[corp]; st = r["stab"]; sl = r["slope"]
            L.append(f"| {name} | {fmt(*st['medabs'])} | {fmt(*st['icc'])} | {fmt(*st['icc_within'])} | "
                     f"{fmt(*sl['low-F0'][:2], p=3)} | {fmt(*sl['high-F0'][:2], p=3)} | {fmt(*sl['all'][:2], p=3)} | {fmt(*r['ratio'])} |")
        L.append("")
    L.append("### VCTK check 3: mic1 vs mic2 (same utterances)\n")
    L.append("| variant | med abs % diff | ICC | ICC within-sex | mean bias % (mic2 vs mic1) | n |\n|---|---|---|---|---|---|")
    for name, R in res.items():
        m = R["vctk"]["mic"]
        L.append(f"| {name} | {fmt(*m['medabs'])} | {fmt(*m['icc'])} | {fmt(*m['icc_within'])} | {m['bias'][0]:.2f} | {m['n']} |")
    L.append("\n### Selected ceilings (VCTK test, mic1, number of speakers per ceiling)\n")
    for name, R in res.items():
        L.append(f"- {name}: {R['vctk']['ceil_counts']}")
    open("results.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))

if __name__ == "__main__":
    main(*sys.argv[1:4])
