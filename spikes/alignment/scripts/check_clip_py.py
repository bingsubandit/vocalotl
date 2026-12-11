"""Python reference for the browser clip: usage check_clip_py.py MODELDIR CLIP_PREFIX ALPHA D  (parity check with web/bench_cnn.mjs)"""
import sys, json, numpy as np
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from feats import logmel; from hmm_lib import *
mdir, cp, alpha, D = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4])
cls = json.load(open(f'{mdir}/classes.json')); clip = json.load(open(cp+'.json')); x = np.fromfile(cp+'.f32', np.float32)
post = cnn_forward(logmel(x), np.load(f'{mdir}/ref_weights.npz')); print('first posterior row, first 5:', post[0, :5].round(4).tolist())
ids = [cls.index(p) for p in clip['phones']]
hs, he = segments(hmm_viterbi(post-alpha*np.log(np.load(f'{mdir}/prior.npy'))[None], ids, 0, D), len(ids))
d = np.concatenate([np.abs(hs-np.array(clip['ref_start'])), np.abs(he-np.array(clip['ref_end']))])
print('within20 %.4f within40 %.4f' % ((d <= .0201).mean(), (d <= .0401).mean()))
