"""s_true references for M1 v2 (lead decision): primary median of log(F_true / F_ref) over formants and vowels; sensitivity Huber and
-k log(tract length) (k fitted on dev truth: Huber s_true on log L)."""

import numpy as np
import methods as M
import synth_data as S

V = S.VOWELS


def ratios(rec, vowels=V):
    d = {}
    for w in vowels:
        F, amb = np.array(rec["truth"][w]["F"]), np.array(rec["truth"][w]["amb"])
        d[w] = np.log(F[~amb] / np.array(rec["ref"][w])[~amb])
    return d


def s_ref(rec, vowels=V):
    d = ratios(rec, vowels)
    x = np.concatenate(list(d.values()))
    return dict(
        median=float(np.median(x)), huber=float(M.huber(x)), mean=float(x.mean())
    )


def reliability(recs, key, draws=500, seed=0):
    """Split-half reliability over vowels (random 5/5 splits), Spearman-Brown, averaged over draws; also the mean split correlation."""
    rng = np.random.default_rng(seed)
    D = [ratios(r) for r in recs]
    f = {"median": np.median, "huber": M.huber, "mean": np.mean}[key]
    out = []
    for _ in range(draws):
        p = rng.permutation(len(V))
        A = [V[i] for i in p[:5]]
        B = [V[i] for i in p[5:]]
        a = np.array([f(np.concatenate([d[w] for w in A])) for d in D])
        b = np.array([f(np.concatenate([d[w] for w in B])) for d in D])
        r = np.corrcoef(a, b)[0, 1]
        out.append(2 * r / (1 + r))
    return (
        float(np.mean(out)),
        float(np.percentile(out, 2.5)),
        float(np.percentile(out, 97.5)),
    )
