"""Align with the small CNN + HMM and score against MFA. usage: eval_cnn.py MODELDIR EVAL_DIR ALPHA D [--prior-from train.npy]"""
import sys, json, numpy as np
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from ctc_lib import ref_tokens, evaluate
from feats import logmel
from hmm_lib import *
mdir, ev, alpha, D = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4])
cls = json.load(open(f'{mdir}/classes.json')); cid = {c: i for i, c in enumerate(cls)}
W = np.load(f'{mdir}/ref_weights.npz'); prior = np.load(f'{mdir}/prior.npy')
man = json.load(open(f'{ev}/manifest.json')); rows = []
cache = {}
import os, pickle
cp = f'{mdir}/post_{os.path.basename(ev)}.pkl'
if os.path.exists(cp): cache = pickle.load(open(cp, 'rb'))
else:
    for m in man: cache[m['id']] = cnn_forward(logmel(np.load(f'{ev}/{m["id"]}.npy')), W)
    pickle.dump(cache, open(cp, 'wb'))
for m in man:
    ph, s, e = ref_tokens(m, None); ids = [cid[p] for p in ph]
    em = cache[m['id']] - alpha*np.log(prior)[None]
    hs, he = segments(hmm_viterbi(em, ids, 0, D), len(ids))
    rows.append((m, evaluate(ph, s, e, hs, he)))
def rep(sel, name):
    bd = np.concatenate([r['bd'] for m, r in rows if sel(m)]); vi = np.concatenate([r['vow_in'] for m, r in rows if sel(m)])
    if len(bd): print('%-18s n_bd=%6d  <=20ms %5.1f%%  <=40ms %5.1f%%  median %5.1f ms | vowels n=%5d mid-in %5.1f%%' % (name, len(bd), 100*(bd<=.02).mean(), 100*(bd<=.04).mean(), 1000*np.median(bd), len(vi), 100*vi.mean()))
rep(lambda m: True, 'ALL')
for g in 'FM': rep(lambda m, g=g: m['sex'] == g, 'sex ' + g)
for lo, hi in [(0, 150), (150, 200), (200, 999)]: rep(lambda m, lo=lo, hi=hi: lo <= m['f0'] < hi, 'F0 %d-%d' % (lo, hi))
