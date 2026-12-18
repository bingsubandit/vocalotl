"""Score docs/research/prereg-passage-shift.md from vocalotl-cues output. usage: shift.py OUT.jsonl SELECTION.json TXT_WORDS.json"""
import sys, json, math, random, statistics as st
from statistics import NormalDist
N = NormalDist()
rows = {}
for l in open(sys.argv[1]):
    d = json.loads(l)
    if d['kind'] != 'speaker' or d['status'] != 'ok': continue
    spk, g = d['speaker'].split('-', 1)
    c = d['cues']; q = d.get('quality', {})
    sex = (d.get('meta') or {}).get('sex')
    f0ok = (c.get('f0g_uncensored_frames') or 0) >= 200  # 2 s at 10 ms (features.py min_uncensored_voiced_s)
    num = lambda k: (c.get(k) if isinstance(c.get(k), (int, float)) and math.isfinite(c.get(k)) else float('nan'))
    sp = num('s_peak_hz_median'); sc = num('scale')
    rows[(spk, g)] = dict(sex=sex, words_frac=q.get('n_words_found', 0) / max(1, q.get('n_words_text', 1)),
        pitch=num('f0g_median_st_re100') if f0ok else float('nan'), fuse=math.log(sc) if sc > 0 else float('nan'),
        f0_med=num('f0g_median_st_re100') if f0ok else float('nan'), f0_p90=num('f0g_p90_st_re100') if f0ok else float('nan'),
        f0_sd=num('f0g_sd_st') if f0ok else float('nan'), ln_s=math.log(sc) if sc > 0 else float('nan'),
        f2n=num('f2_norm_median'), ln_speak=math.log(sp) if sp > 0 else float('nan'), vdisp=num('vowel_dispersion'),
        dur=q.get('duration_s'))
sel = json.load(open(sys.argv[2]))
TW = json.load(open(sys.argv[3]))  # words per group available per speaker / expected
CUES = ['f0_med', 'f0_p90', 'f0_sd', 'ln_s', 'f2n', 'ln_speak', 'vdisp']
T = {'pitch': 3.8, 'fuse': math.log(1.076)}; SEM = {'pitch': 3.32 / (1.96 * math.sqrt(2)), 'fuse': math.log(1.0688) / (1.96 * math.sqrt(2))}
def ok(s, g): return (s, g) in rows and TW[s][g] >= 0.8
def rate(ds, k):
    s = math.sqrt(2) * SEM[k]; t = T[k]
    return st.mean(1 - N.cdf((t - d) / s) + N.cdf((-t - d) / s) for d in ds)
def boot(xs, f, n=2000, seed=1):
    r = random.Random(seed); v = sorted(f([xs[r.randrange(len(xs))] for _ in xs]) for _ in range(n))
    return v[int(.025 * n)], v[int(.975 * n) - 1]
# within-sex SD on rainbow_app (pooled F and M: sqrt of the mean of the two variances)
def wsd(k):
    vs = []
    for sx in 'FM':
        x = [v[k] for (s, g), v in rows.items() if g == 'rainbow_app' and v['sex'] == sx and not math.isnan(v[k])]
        vs.append(st.variance(x))
    return math.sqrt(st.mean(vs))
out = {'n_speakers_rows': len({s for s, g in rows}), 'texts': {}}
base_dur = st.median(v['dur'] for (s, g), v in rows.items() if g == 'rainbow_app')
for X in ['rainbow_rest', 'stella', 'news']:
    spk = [s for s in sorted({s for s, g in rows}) if ok(s, X) and ok(s, 'rainbow_app')]
    R = {'n': len(spk), 'median_duration_s': st.median(rows[(s, X)]['dur'] for s in spk), 'baseline_median_duration_s': base_dur}
    for k in ['pitch', 'fuse']:
        ds = [rows[(s, X)][k] - rows[(s, 'rainbow_app')][k] for s in spk]
        ds = [d for d in ds if not math.isnan(d)]
        R[k] = dict(n=len(ds), mean=st.mean(ds), sd=st.stdev(ds), mean_ci=boot(ds, st.mean), false_claim_rate=rate(ds, k),
                    rate_ci=boot(ds, lambda x: rate(x, k)), share_abs_over_T=sum(abs(d) > T[k] for d in ds) / len(ds))
    R['comparable'] = R['pitch']['false_claim_rate'] <= 0.05 and R['fuse']['false_claim_rate'] <= 0.05
    R['cues'] = {}
    for k in CUES:
        ds = [rows[(s, X)][k] - rows[(s, 'rainbow_app')][k] for s in spk]
        ds = [d for d in ds if not math.isnan(d)]
        sd0 = wsd(k); m = st.mean(ds); lo, hi = boot(ds, st.mean)
        z = abs(m) / sd0
        R['cues'][k] = dict(n=len(ds), mean=m, mean_ci=(lo, hi), sd=st.stdev(ds), within_sex_sd=sd0, mean_std=m / sd0, sd_std=st.stdev(ds) / sd0,
                            size='negligible' if z < .2 else 'small' if z < .5 else 'large')
    sz = [v['size'] for v in R['cues'].values()]; sds = [v['sd_std'] for v in R['cues'].values()]
    R['recommendation'] = 'shared reference' if all(s == 'negligible' for s in sz) else ('passage-specific reference or same passage only' if max(sds) >= .5 else 'per-passage offset')
    out['texts'][X] = R
json.dump(out, sys.stdout, indent=1)
