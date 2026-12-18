"""Build the evaluation sets from LibriSpeech + MFA alignments (scripts/fetch.sh: our release mfa-labels-v1).

usage: prep_eval.py LIBRI_ROOT(LibriSpeech/<split>) SPEAKERS.TXT MFA_PARQUET SPLITNAME OUT_DIR N_SPK_PER_CELL UTTS_PER_SPK
Per speaker: sex from SPEAKERS.TXT, median F0 from autocorrelation on the speaker's utterances.
Picks, per sex, speakers spread over the F0 range (lowest, highest, middle) so high-pitched voices are included.
Writes OUT_DIR/<id>.npy (float32 16 kHz) and OUT_DIR/manifest.json.
"""
import sys, os, json, glob
import numpy as np, pandas as pd, soundfile as sf

root, spk_txt, parq, split, out, nper, nutt = sys.argv[1:8]
nper, nutt = int(nper), int(nutt)
os.makedirs(out, exist_ok=True)
sex = {}
for l in open(spk_txt):
    if l.startswith(';'): continue
    p = [x.strip() for x in l.split('|')]
    if len(p) > 2 and p[2].startswith(split): sex[p[0]] = p[1]
mfa = pd.read_parquet(parq).set_index('identifier')

def f0_median(x, sr=16000):
    fl, hop = int(.04*sr), int(.01*sr); vals = []
    for i in range(0, len(x)-fl, hop*3):
        f = x[i:i+fl]; f = f - f.mean()
        if np.sqrt((f**2).mean()) < 0.02: continue
        ac = np.correlate(f, f, 'full')[fl-1:]; ac /= ac[0]+1e-9
        lo, hi = sr//450, sr//65
        k = lo + np.argmax(ac[lo:hi])
        if ac[k] > 0.6: vals.append(sr/k)
    return float(np.median(vals)) if vals else float('nan')

spk_files = {}
for s in sex:
    fs = sorted(glob.glob(f'{root}/{s}/*/*.flac'))
    spk_files[s] = [f for f in fs if os.path.basename(f)[:-5] in mfa.index]
f0 = {}
for s, fs in spk_files.items():
    x = np.concatenate([sf.read(f)[0] for f in fs[:6]]); f0[s] = f0_median(x)
chosen = []
for g in 'FM':
    ss = sorted([s for s in sex if sex[s] == g], key=lambda s: f0[s])
    idx = sorted(set(np.linspace(0, len(ss)-1, nper).round().astype(int)))
    chosen += [ss[i] for i in idx]
man = []
rng = np.random.default_rng(0)
for s in chosen:
    fs = spk_files[s]; pick = sorted(rng.choice(len(fs), min(nutt, len(fs)), replace=False))
    for i in pick:
        uid = os.path.basename(fs[i])[:-5]
        x, sr = sf.read(fs[i], dtype='float32'); assert sr == 16000
        np.save(f'{out}/{uid}.npy', x)
        r = mfa.loc[uid]
        man.append(dict(id=uid, spk=s, sex=sex[s], f0=f0[s], dur=len(x)/sr, phones=list(r.phones), start=[float(v) for v in r.start], end=[float(v) for v in r.end]))
json.dump(man, open(f'{out}/manifest.json', 'w'))
for s in chosen: print(split, s, sex[s], 'F0 %.0f' % f0[s], sum(m['spk']==s for m in man), 'utts')
print(len(man), 'utts', sum(m['dur'] for m in man)/60, 'min')
