"""Concatenate eval utterances into one ~60 s clip with token ids and reference times (for the browser bench).
usage: make_clip.py EVAL_DIR VOCAB.json OUT_PREFIX SECONDS [speaker-id ...]"""
import sys, json, numpy as np
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from ctc_lib import *
ev, vocab, out, secs = sys.argv[1:5]; spk = sys.argv[5:]; secs = float(secs)
V = json.load(open(vocab)); man = [m for m in json.load(open(f'{ev}/manifest.json')) if not spk or m['spk'] in spk]
xs, ph, ids, rs, re_, off = [], [], [], [], [], 0.0
for m in man:
    if off >= secs: break
    x = np.load(f'{ev}/{m["id"]}.npy'); xs.append(x)
    p, s, e = ref_tokens(m, V)
    ph += p; ids += [V[FOLD.get(q, q)] for q in p]; rs += [a+off for a in s]; re_ += [a+off for a in e]; off += len(x)/16000
x = np.concatenate(xs).astype(np.float32); x.tofile(out+'.f32')
json.dump(dict(phones=ph, tokens=ids, ref_start=rs, ref_end=re_, dur=len(x)/16000), open(out+'.json', 'w'))
print(len(x)/16000, 's', len(ids), 'tokens')
