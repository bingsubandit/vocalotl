"""Real crowd-sourced recordings (FLEURS en_us test, CC BY 4.0: read sentences recorded by many speakers on their own devices).
There is NO hand-labelled reference: nothing here measures accuracy against truth. It reports
  - words found / garbage share / mean word confidence of the robust decoder on the known sentence (CMUdict variants),
  - how well each model's alignment survives an extra degradation of the same recording (stability: boundaries within 20 / 40 ms of its own
    alignment of the original), for the new aligner and for the M0 spike model (python reference of spikes/alignment, same phone string),
  - agreement of the two models with each other.
usage: real_eval.py --fleurs DIR --cmudict F --model align.bin --cli align_cli --m0 spikes/alignment/model_cnn --m0scripts spikes/alignment/scripts --pools DIR --work DIR --out DIR [--n 120] [--params ...]"""
import argparse, csv, json, os, subprocess, sys, zlib
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common, score, augment as aug, codec, pools as P

ap = argparse.ArgumentParser()
ap.add_argument('--fleurs', required=True); ap.add_argument('--cmudict', required=True); ap.add_argument('--model', required=True); ap.add_argument('--cli', required=True)
ap.add_argument('--m0', required=True); ap.add_argument('--m0scripts', required=True); ap.add_argument('--pools', required=True); ap.add_argument('--work', required=True)
ap.add_argument('--out', required=True); ap.add_argument('--n', type=int, default=120); ap.add_argument('--base', default='alpha=0.5 d=4'); ap.add_argument('--params', default='')
a = ap.parse_args(); os.makedirs(a.work, exist_ok=True); os.makedirs(a.out, exist_ok=True)
cmu = common.load_cmudict(a.cmudict)
rows = list(csv.reader(open(f'{a.fleurs}/test.tsv', encoding='utf-8'), delimiter='\t'))
utts = []
seen = set()
for r in rows:
    fn, text = r[1], r[3]
    ws = text.split()
    if not os.path.exists(f'{a.fleurs}/test/{fn}') or fn in seen or any(w not in cmu for w in ws) or not 6 <= len(ws) <= 40:
        continue
    seen.add(fn); x, sr = sf.read(f'{a.fleurs}/test/{fn}', dtype='float32')
    if x.ndim > 1: x = x[:, 0]
    if sr != 16000 or not 3 <= len(x)/sr <= 20:
        continue
    utts.append((fn[:-4], x, ws, r[-1] if r[-1] in ('MALE', 'FEMALE') else ''))
rng = np.random.default_rng(0); idx = rng.permutation(len(utts))[:a.n]; utts = [utts[i] for i in sorted(idx)]
print('utterances', len(utts), flush=True)
noise = P.load_noise(a.pools, 'test'); rirs = P.load_rirs(a.pools, 'test'); cods = codec.available(codec.TEST)

def degrade(x, key):
    """Extra degradation (unseen noise, unseen RIR, unseen codec) for the stability check."""
    r = np.random.default_rng(zlib.crc32(key.encode()))
    y = aug.apply_rir(x, rirs[r.integers(len(rirs))]); y = aug.add_noise(y, noise.sample(r, len(y)), 15.0)
    with codec.Tmp() as t:
        y, _ = codec.roundtrip(np.clip(y, -1, 1), cods[r.integers(len(cods))], r, t)
    return y.astype(np.float32)

W = f'{a.work}/real'; os.makedirs(W, exist_ok=True)
batch = {'orig': [], 'deg': []}
for uid, x, ws, g in utts:
    gt = common.graph_text([cmu[w] for w in ws])
    for k, y in (('orig', x), ('deg', degrade(x, uid))):
        y.astype(np.float32).tofile(f'{W}/{uid}.{k}.f32')
        batch[k].append(f"{uid}\t{W}/{uid}.{k}.f32\t{gt}\trobust\t{a.base} {a.params}")
res = {}
for k in batch:
    open(f'{W}/b_{k}.tsv', 'w').write('\n'.join(batch[k])+'\n')
    subprocess.run([a.cli, a.model, f'{W}/b_{k}.tsv', f'{W}/o_{k}.tsv'], check=True)
    res[k] = score.read_out(f'{W}/o_{k}.tsv')

def phones_of(segs, visits, ws):
    """phone string (class ids) and times of the words found, from the robust alignment."""
    out = []
    for v in visits:
        out.append(int(v[0]))
    return out

# per-utterance: strict phone string from the robust path on the ORIGINAL (words found, variants chosen), then align it with both models
import importlib.util
def _load(name, path):
    sp = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(sp); sys.modules[name] = m; sp.loader.exec_module(m); return m
sys.modules['feats_m0'] = None
f0m = _load('feats_m0', f'{a.m0scripts}/feats.py')
sys.path.insert(0, a.m0scripts)
H = _load('hmm_lib_m0', f'{a.m0scripts}/hmm_lib.py')
W0 = np.load(f'{a.m0}/ref_weights.npz'); prior0 = np.load(f'{a.m0}/prior.npy'); cls0 = json.load(open(f'{a.m0}/classes.json')); cid0 = {c: i for i, c in enumerate(cls0)}
T0, HOP = common.T0, common.HOP
stab = {'new': [], 'm0': []}; agree = []; stats = dict(words=0, found=0, garb_frames=0, frames=0, conf=[])
new_strict = []
for uid, x, ws, g in utts:
    segs, visits, info = res['orig']
    v = visits.get(uid, np.zeros((0, 8))); s = segs[uid]
    stats['words'] += len(ws); stats['found'] += len(v); stats['conf'] += list(v[:, 5]); stats['frames'] += info[uid][0]
    stats['garb_frames'] += float(((s[:, 0] == 1)*(s[:, 5]-s[:, 4])).sum())
    ph = s[s[:, 0] == 2]
    if len(ph) < 10:
        continue
    seq = []
    for r in ph:
        w, var = int(r[1]), int(r[2]); seq.append(cmu[ws[w]][var][int(r[3])])
    new_strict.append((uid, seq))
    # new model, strict, original and degraded
    for k in ('orig', 'deg'):
        yy = np.fromfile(f'{W}/{uid}.{k}.f32', np.float32)
        open(f'{W}/s_{uid}_{k}.tsv', 'w').write(f"{uid}\t{W}/{uid}.{k}.f32\t{';'.join(map(str, seq))}\tstrict\t{a.base}\n")
        subprocess.run([a.cli, a.model, f'{W}/s_{uid}_{k}.tsv', f'{W}/so_{uid}_{k}.tsv'], check=True)
    so = {k: score.read_out(f'{W}/so_{uid}_{k}.tsv')[0][uid] for k in ('orig', 'deg')}
    so = {k: v_[v_[:, 0] == 2] for k, v_ in so.items()}
    tb = lambda q: np.concatenate([T0+HOP*q[:, 4], T0+HOP*q[:, 5]])
    stab['new'].append(np.abs(tb(so['orig'])-tb(so['deg'])))
    # M0 python reference, same phone string
    ids0 = [cid0[common.CLASSES[c]] for c in seq]; al = {}
    for k in ('orig', 'deg'):
        yy = np.fromfile(f'{W}/{uid}.{k}.f32', np.float32)
        post = H.cnn_forward(f0m.logmel(yy), W0)
        em = post-0.5*np.log(prior0)[None]
        hs, he = H.segments(H.hmm_viterbi(em, ids0, 0, 4), len(ids0)); al[k] = np.concatenate([hs, he])
    stab['m0'].append(np.abs(al['orig']-al['deg']))
    agree.append(np.abs(al['orig']-tb(so['orig'])))
def fr(l, th): d = np.concatenate(l); return float((d <= th+1e-9).mean())
out = dict(n_utterances=len(utts), words=stats['words'], words_found=stats['found'], garbage_share=stats['garb_frames']/max(stats['frames'], 1),
           mean_word_conf=float(np.mean(stats['conf'])), median_word_conf=float(np.median(stats['conf'])),
           stability_new_le20=fr(stab['new'], .02), stability_new_le40=fr(stab['new'], .04), stability_m0_le20=fr(stab['m0'], .02), stability_m0_le40=fr(stab['m0'], .04),
           agree_new_vs_m0_le20=fr(agree, .02), agree_new_vs_m0_le40=fr(agree, .04), n_boundaries=int(sum(len(d) for d in stab['new'])))
json.dump(out, open(f'{a.out}/real_fleurs.json', 'w'), indent=1); print(json.dumps(out, indent=1))
