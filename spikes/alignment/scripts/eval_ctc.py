"""Align with cached CTC log-posteriors and score against the MFA reference.
usage: eval_ctc.py POST.npz EVAL_DIR VOCAB.json MODE SHIFT_MS [--csv out]
"""
import sys, json, numpy as np
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from ctc_lib import *
post, ev, vocab, mode, shift = sys.argv[1:6]; shift = float(shift)/1000
V = json.load(open(vocab)); P = np.load(post); man = json.load(open(f'{ev}/manifest.json'))
rows = []
for m in man:
    ph, s, e = ref_tokens(m, V)
    ids = [V[FOLD.get(p, p)] for p in ph]
    path = ctc_viterbi(P[m['id']], ids)
    hs, he = segments(path, len(ids), mode, shift)
    r = evaluate(ph, s, e, hs, he)
    rows.append((m, r))
def rep(sel, name):
    bd = np.concatenate([r['bd'] for m, r in rows if sel(m)]); vi = np.concatenate([r['vow_in'] for m, r in rows if sel(m)])
    if len(bd): print('%-18s n_bd=%6d  <=20ms %5.1f%%  <=40ms %5.1f%%  median %5.1f ms | vowels n=%5d mid-in %5.1f%%' % (name, len(bd), 100*(bd<=.02).mean(), 100*(bd<=.04).mean(), 1000*np.median(bd), len(vi), 100*vi.mean()))
rep(lambda m: True, 'ALL')
for g in 'FM': rep(lambda m, g=g: m['sex'] == g, 'sex ' + g)
for lo, hi in [(0, 150), (150, 200), (200, 999)]: rep(lambda m, lo=lo, hi=hi: lo <= m['f0'] < hi, 'F0 %d-%d' % (lo, hi))
