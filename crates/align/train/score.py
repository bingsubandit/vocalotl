"""Scoring against MFA (as in the M0 spike): boundary = start or end of each non-silence phone; vowel mid-in = share of vowel tokens
whose aligned midpoint lies inside the reference vowel. Reads align_cli output."""
import json, subprocess, os
import numpy as np
import common

HOP, T0 = common.HOP, common.T0


def read_out(path):
    segs, visits, info = {}, {}, {}
    for line in open(path):
        f = line.rstrip('\n').split('\t')
        if f[1] == 'S':
            segs.setdefault(f[0], []).append([float(v) for v in f[2:]])
        elif f[1] == 'V':
            visits.setdefault(f[0], []).append([float(v) for v in f[2:]])
        else:
            info[f[0]] = [float(v) for v in f[2:]]
    return {k: np.array(v) for k, v in segs.items()}, {k: np.array(v) for k, v in visits.items()}, info


def run_cli(cli, model, batch, out):
    subprocess.run([cli, model, batch, out], check=True)


def strict_batch(man, audio_dir, path, params=''):
    with open(path, 'w') as f:
        for m in man:
            ids = [common.CID[p] for p in m['phones']]
            f.write(f"{m['id']}\t{audio_dir}/{m['id']}.f32\t{';'.join(map(str, ids))}\tstrict\t{params}\n")


def score_strict(man, segs):
    """-> list of (utterance, dict(bd, vow_in, conf, vowel_conf, vowel_ok, bd_u, bd_conf))"""
    rows = []
    for m in man:
        s = segs[m['id']]
        s = s[s[:, 0] == 2]                       # phone segments (kind 2), in order: one per phone (graph = one word per phone)
        n = len(m['phones'])
        assert len(s) == n, (m['id'], len(s), n)
        hs = T0+HOP*s[:, 4]; he = T0+HOP*s[:, 5]
        rs, re_ = np.array(m['start']), np.array(m['end'])
        ds, de = np.abs(hs-rs), np.abs(he-re_)
        mid = 0.5*(hs+he); inside = (mid >= rs) & (mid <= re_)
        isv = np.array([p in common.VOWELS for p in m['phones']])
        conf = s[:, 6]; gop = s[:, 7]
        rows.append((m, dict(bd=np.concatenate([ds, de]), vow_in=inside[isv], vow_conf=conf[isv], vow_gop=gop[isv],
                             ph_err=np.maximum(ds, de), ph_conf=conf, ph_gop=gop)))
    return rows


def table(rows, name):
    """List of formatted lines: ALL, sex, F0 bands."""
    out = []
    def rep(sel, label):
        r = [x for m, x in rows if sel(m)]
        if not r:
            return
        bd = np.concatenate([x['bd'] for x in r]); vi = np.concatenate([x['vow_in'] for x in r])
        out.append('| %s | %s | %d | %.1f%% | %.1f%% | %.1f ms | %d | %.1f%% |' % (name, label, len(bd), 100*(bd <= .02+1e-9).mean(), 100*(bd <= .04+1e-9).mean(), 1000*np.median(bd), len(vi), 100*vi.mean()))
    rep(lambda m: True, 'ALL')
    for g in 'FM':
        rep(lambda m, g=g: m['sex'] == g, 'sex ' + g)
    for lo, hi in [(0, 150), (150, 200), (200, 999)]:
        rep(lambda m, lo=lo, hi=hi: lo <= m['f0'] < hi, 'F0 %d-%d' % (lo, hi))
    return out


def summary(rows):
    bd = np.concatenate([x['bd'] for m, x in rows]); vi = np.concatenate([x['vow_in'] for m, x in rows])
    return dict(n_bd=len(bd), le20=float((bd <= .02+1e-9).mean()), le40=float((bd <= .04+1e-9).mean()), median_ms=float(1000*np.median(bd)), n_vow=len(vi), vow_in=float(vi.mean()))


def auroc(score, positive):
    """P(score of a random positive > score of a random negative)."""
    score = np.asarray(score); positive = np.asarray(positive, bool)
    p, n = score[positive], score[~positive]
    if len(p) == 0 or len(n) == 0:
        return float('nan')
    from scipy.stats import rankdata
    r = rankdata(np.concatenate([p, n]))
    return float((r[:len(p)].sum()-len(p)*(len(p)+1)/2)/(len(p)*len(n)))


def confidence_report(rows):
    """Does the per-phone confidence flag the doubtful phones? AUROC of confidence for 'boundaries within 40 ms' (all phones) and for
    'vowel midpoint inside the reference vowel' (vowels); error of the 20% least confident vs the rest."""
    ph_conf = np.concatenate([x['ph_conf'] for m, x in rows]); ph_gop = np.concatenate([x['ph_gop'] for m, x in rows])
    ph_ok = np.concatenate([x['ph_err'] for m, x in rows]) <= .04
    vc = np.concatenate([x['vow_conf'] for m, x in rows]); vg = np.concatenate([x['vow_gop'] for m, x in rows]); vok = np.concatenate([x['vow_in'] for m, x in rows])
    q = np.quantile(vc, 0.2)
    low = vc <= q
    return dict(auroc_boundary_post=auroc(ph_conf, ph_ok), auroc_boundary_gop=auroc(ph_gop, ph_ok),
                auroc_vowel_post=auroc(vc, vok), auroc_vowel_gop=auroc(vg, vok),
                vowel_mid_in_all=float(vok.mean()), vowel_mid_in_top80=float(vok[~low].mean()), vowel_mid_in_bottom20=float(vok[low].mean()),
                n_vowels=int(len(vc)), phones_le40=float(ph_ok.mean()))
