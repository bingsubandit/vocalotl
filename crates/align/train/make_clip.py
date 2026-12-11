"""Concatenate M0 test utterances into one ~60 s clip for the browser bench (speakers 1284, 2961, 7729 as in M0). Writes OUT.f32 and OUT.json
with the strict phone graph, the word graph (transcript + CMUdict variants) and the reference times.
usage: make_clip.py --libri DIR --parquet FILE --cmudict FILE --out PREFIX [--seconds 60] [--spk 1284 2961 7729] [--alpha 0.5 --d 4 --robust 'skip=8 rep=8 ...']"""
import argparse, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common, evalsets, robust_eval

ap = argparse.ArgumentParser()
ap.add_argument('--libri', required=True); ap.add_argument('--parquet', required=True); ap.add_argument('--cmudict', required=True); ap.add_argument('--out', required=True)
ap.add_argument('--seconds', type=float, default=60); ap.add_argument('--spk', nargs='*', default=['1284', '2961', '7729'])
ap.add_argument('--alpha', type=float, default=0.5); ap.add_argument('--d', type=int, default=4); ap.add_argument('--robust', default='')
a = ap.parse_args()
cmu = common.load_cmudict(a.cmudict)
utts = [u for u in evalsets.utterances('test', a.libri, a.parquet) if u['spk'] in a.spk]
tr = robust_eval.transcripts(a.libri, utts)
xs, ph, rs, re_, words, off = [], [], [], [], [], 0.0
for u in utts:
    if off >= a.seconds:
        break
    wm = robust_eval.word_map(u, tr(u['id']), cmu)
    xs.append(u['x']); ph += [common.CID[p] for p in u['phones']]; rs += [s+off for s in u['start']]; re_ += [e+off for e in u['end']]
    words += [cmu[w['w']] for w in wm] if wm else [[[common.CID[p] for p in u['phones']]]]
    off += len(u['x'])/16000
x = np.concatenate(xs).astype(np.float32); x.tofile(a.out+'.f32')
rob = {k: float(v) for k, v in (kv.split('=') for kv in a.robust.split())}
json.dump(dict(strict_graph=[[[p]] for p in ph], word_graph=words, ref_start=rs, ref_end=re_, dur=len(x)/16000, alpha=a.alpha, d=a.d, robust=rob), open(a.out+'.json', 'w'))
print(len(x)/16000, 's', len(ph), 'phones', len(words), 'words')
