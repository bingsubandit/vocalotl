"""Train the small dilated-CNN frame classifier (candidate b) on MFA frame labels.
usage: train_cnn.py TRAIN_EVAL_DIR(s)... -- see main; trains on every utterance in LibriSpeech dev-clean EXCEPT the
speakers listed in --exclude (used for choosing settings) and writes weights + int8 export.
Frame label = MFA phone covering the frame centre (10 ms * t + 12.5 ms); class 0 = silence/other."""
import sys, os, json, glob, time, argparse
import numpy as np, pandas as pd, soundfile as sf, torch, torch.nn as nn
sys.path.insert(0, os.path.dirname(__file__))
from feats import logmel
ap = argparse.ArgumentParser()
ap.add_argument('--libri'); ap.add_argument('--parquet'); ap.add_argument('--exclude', nargs='*', default=[])
ap.add_argument('--out'); ap.add_argument('--minutes', type=float, default=5); ap.add_argument('--width', type=int, default=192)
a = ap.parse_args()
torch.set_num_threads(4); torch.manual_seed(0); np.random.seed(0)
mfa = pd.read_parquet(a.parquet).set_index('identifier')
CL = sorted({p for ps in mfa.phones for p in ps if p not in ('[SIL]', '[UNK]', 'spn', '')})
cid = {p: i+1 for i, p in enumerate(CL)}   # 0 = sil
X, Y = [], []
t0 = time.time()
for f in sorted(glob.glob(f'{a.libri}/*/*/*.flac')):
    spk = f.split('/')[-3]; uid = os.path.basename(f)[:-5]
    if spk in a.exclude or uid not in mfa.index: continue
    x = sf.read(f, dtype='float32')[0]; m = logmel(x); r = mfa.loc[uid]
    c = 0.010*np.arange(len(m))+0.0125
    lab = np.zeros(len(m), np.int64)
    for p, s, e in zip(r.phones, r.start, r.end):
        if p in cid: lab[(c >= s) & (c < e)] = cid[p]
    X.append(m); Y.append(lab)
print('features', len(X), 'utts', sum(len(y) for y in X)/100/3600, 'h', time.time()-t0, 's', flush=True)
class Net(nn.Module):
    def __init__(s, w, nc):
        super().__init__()
        s.c0 = nn.Conv1d(40, w, 5, padding=2); s.b0 = nn.BatchNorm1d(w)
        s.cs = nn.ModuleList([nn.Conv1d(w, w, 3, padding=d, dilation=d) for d in (1, 2, 4, 8)])
        s.bs = nn.ModuleList([nn.BatchNorm1d(w) for _ in range(4)])
        s.out = nn.Conv1d(w, nc, 1)
    def forward(s, x):          # x (B,40,T)
        h = torch.relu(s.b0(s.c0(x)))
        for c, b in zip(s.cs, s.bs): h = h + torch.relu(b(c(h)))
        return s.out(h)
prior = np.bincount(np.concatenate(Y), minlength=len(CL)+1)+1.0; prior = (prior/prior.sum()).astype(np.float32)
net = Net(a.width, len(CL)+1)
print('params', sum(p.numel() for p in net.parameters()))
opt = torch.optim.AdamW(net.parameters(), 2e-3, weight_decay=1e-2)
L, B = 300, 32; t0 = time.time(); step = 0; budget = a.minutes*60
lens = np.array([len(y) for y in Y]); pr = lens/lens.sum()
while time.time()-t0 < budget:
    frac = (time.time()-t0)/budget
    for g in opt.param_groups: g['lr'] = 2e-3*0.5*(1+np.cos(np.pi*frac))
    xb, yb = [], []
    for u in np.random.choice(len(X), B, p=pr):
        s = np.random.randint(0, max(1, len(X[u])-L)); xb.append(X[u][s:s+L]); yb.append(Y[u][s:s+L])
    n = min(len(v) for v in yb); xb = torch.tensor(np.stack([v[:n] for v in xb])).transpose(1, 2); yb = torch.tensor(np.stack([v[:n] for v in yb]))
    loss = nn.functional.cross_entropy(net(xb), yb)
    opt.zero_grad(); loss.backward(); opt.step(); step += 1
    if step % 100 == 0: print(step, '%.3f' % loss.item(), '%.0fs' % (time.time()-t0), flush=True)
net.eval()
with torch.no_grad():       # training-set frame accuracy (not an evaluation)
    acc = np.mean([(net(torch.tensor(X[u])[None].transpose(1, 2))[0].argmax(0).numpy() == Y[u]).mean() for u in range(0, len(X), 20)])
print('train frame acc %.3f' % acc)
# fold BN into convs, int8 per-output-channel export
def fold(c, b):
    s = b.weight/torch.sqrt(b.running_var+b.eps)
    return c.weight*s[:, None, None], (c.bias-b.running_mean)*s+b.bias
layers = [fold(net.c0, net.b0)] + [fold(c, b) for c, b in zip(net.cs, net.bs)] + [(net.out.weight, net.out.bias)]
os.makedirs(a.out, exist_ok=True); np.save(f'{a.out}/prior.npy', prior)
blob = bytearray(); meta = []
for w, b in layers:
    w = w.detach().numpy(); b = b.detach().numpy().astype(np.float32)       # w (Cout,Cin,K)
    sc = np.abs(w).max((1, 2))/127+1e-12; q = np.round(w/sc[:, None, None]).astype(np.int8)
    meta.append(dict(cout=w.shape[0], cin=w.shape[1], k=w.shape[2]))
    wq = (q*sc[:, None, None]).astype(np.float32)
    meta[-1]['wdeq'] = wq   # for python reference
    blob += sc.astype(np.float32).tobytes() + b.tobytes() + np.ascontiguousarray(q.transpose(2, 1, 0)).tobytes()  # layout (K,Cin,Cout)
np.savez(f'{a.out}/ref_weights.npz', **{f'w{i}': m['wdeq'] for i, m in enumerate(meta)}, **{f'b{i}': l[1].detach().numpy() for i, l in enumerate(layers)})
hdr = np.array([0x434e4e31, len(meta)] + sum([[m['cout'], m['cin'], m['k']] for m in meta], []) + [len(CL)+1], np.int32).tobytes()
open(f'{a.out}/cnn.bin', 'wb').write(hdr + bytes(blob)); json.dump(['sil']+[p.lower() for p in CL], open(f'{a.out}/classes.json', 'w'))
print('cnn.bin', len(hdr)+len(blob), 'bytes')
