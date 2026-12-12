"""Train the aligner CNN on augmented LibriSpeech train-clean-100 with MFA frame labels and export `align.bin`.

usage: train.py --libri DIR --parquet FILE --pools DIR --out DIR [--minutes M | --steps N] [--width W] [--dil 1,2,4,8]
Only LibriSpeech train-clean-100 audio is used; dev-clean and test-clean speakers are never read here.
Frame label = MFA phone covering the frame centre (class 0 = silence / other)."""
import argparse, json, os, sys, time
import numpy as np, torch, torch.nn as nn
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common, feats, data, pools as P

ap = argparse.ArgumentParser()
ap.add_argument('--libri', required=True); ap.add_argument('--parquet', required=True); ap.add_argument('--pools', required=True)
ap.add_argument('--out', required=True); ap.add_argument('--minutes', type=float, default=10); ap.add_argument('--steps', type=int, default=0)
ap.add_argument('--width', type=int, default=192); ap.add_argument('--dil', default='1,2,4,8'); ap.add_argument('--batch', type=int, default=24)
ap.add_argument('--lr', type=float, default=2e-3); ap.add_argument('--seed', type=int, default=0); ap.add_argument('--threads', type=int, default=0)
ap.add_argument('--no-aug', action='store_true'); ap.add_argument('--subset', type=float, default=1.0)
a = ap.parse_args()
common.assert_not_locked(a.libri, a.parquet, a.pools, a.out)
torch.set_num_threads(a.threads or os.cpu_count()); torch.manual_seed(a.seed)
os.makedirs(a.out, exist_ok=True)
DIL = [int(v) for v in a.dil.split(',')]

corpus = data.Corpus(a.libri, a.parquet, subset=a.subset, seed=a.seed)
print('corpus', len(corpus), 'utts', corpus.dur.sum()/3600, 'h', flush=True)
augm = None if a.no_aug else P.make_augmenter(a.pools, 'train')
pool = None if a.no_aug else P.load_codec_pool(a.pools)
b0 = data.Batcher(corpus, (lambda x, rng: x) if augm is None else augm, pool, scale=1.0, seed=a.seed)
# one global feature scale: std of normalised features over 150 augmented segments (stored in the model file)
sc = []
for s in range(150):
    rng = np.random.default_rng([a.seed, 10**6+s]); x, _ = b0.example(rng); sc.append(feats.normalise(feats.raw_logmel(x), 1.0))
scale = float(np.std(np.concatenate(sc))); del sc
print('feature scale', scale, flush=True)
bt = data.Batcher(corpus, b0.aug, pool, scale=scale, seed=a.seed)
prior = np.zeros(len(common.CLASSES)); 
for s in range(60):
    prior += np.bincount(bt.batch(10**7+s, 4)[1].ravel(), minlength=len(common.CLASSES))
prior = (prior+1.0)/(prior+1.0).sum()


class Net(nn.Module):
    def __init__(s, w, nc, dil):
        super().__init__()
        s.c0 = nn.Conv1d(40, w, 5, padding=2); s.b0 = nn.BatchNorm1d(w)
        s.cs = nn.ModuleList([nn.Conv1d(w, w, 3, padding=d, dilation=d) for d in dil])
        s.bs = nn.ModuleList([nn.BatchNorm1d(w) for _ in dil])
        s.out = nn.Conv1d(w, nc, 1)

    def forward(s, x):
        h = torch.relu(s.b0(s.c0(x)))
        for c, b in zip(s.cs, s.bs):
            h = h + torch.relu(b(c(h)))
        return s.out(h)


net = Net(a.width, len(common.CLASSES), DIL)
print('params', sum(p.numel() for p in net.parameters()), flush=True)
opt = torch.optim.AdamW(net.parameters(), a.lr, weight_decay=1e-2)
t0 = time.time(); budget = a.minutes*60; step = 0; ema = None
stream = bt.stream(a.batch)
while (step < a.steps) if a.steps else (time.time()-t0 < budget):
    frac = step/a.steps if a.steps else (time.time()-t0)/budget
    lr = a.lr*min(1.0, (step+1)/50)*0.5*(1+np.cos(np.pi*frac))
    for g in opt.param_groups:
        g['lr'] = lr
    xb, yb = next(stream)
    net.train()
    loss = nn.functional.cross_entropy(net(torch.from_numpy(xb)), torch.from_numpy(yb))
    opt.zero_grad(); loss.backward(); opt.step(); step += 1
    ema = loss.item() if ema is None else 0.98*ema+0.02*loss.item()
    if step % 50 == 0:
        print(step, 'loss %.3f' % ema, 'lr %.5f' % lr, '%.0fs' % (time.time()-t0), flush=True)
print('steps', step, 'seconds %.0f' % (time.time()-t0), 'frames seen %.1f h' % (step*a.batch*data.NF/100/3600), flush=True)
net.eval()
torch.save(net.state_dict(), f'{a.out}/net.pt')


def fold(c, b):
    s = b.weight/torch.sqrt(b.running_var+b.eps)
    return c.weight*s[:, None, None], (c.bias-b.running_mean)*s+b.bias


layers = [(fold(net.c0, net.b0), 5, 1, 0)] + [(fold(c, b), 3, d, 1) for c, b, d in zip(net.cs, net.bs, DIL)] + [((net.out.weight, net.out.bias), 1, 1, 2)]
hdr = [0x434e4e32, len(layers)]; blob = bytearray(); tail = []
for (w, b), k, d, kind in layers:
    w = w.detach().numpy(); b = b.detach().numpy().astype(np.float32)
    sc_ = np.abs(w).max((1, 2))/127+1e-12; q = np.round(w/sc_[:, None, None]).astype(np.int8)
    hdr += [w.shape[0], w.shape[1], w.shape[2], d, kind]
    blob += sc_.astype(np.float32).tobytes()+b.tobytes()+np.ascontiguousarray(q.transpose(2, 1, 0)).tobytes()
hdr += [len(common.CLASSES)]
raw = np.array(hdr, np.int32).tobytes()+np.array([feats.RANGE, scale], np.float32).tobytes()+np.log(prior).astype(np.float32).tobytes()+bytes(blob)
open(f'{a.out}/align.bin', 'wb').write(raw)
json.dump(dict(width=a.width, dil=DIL, scale=scale, steps=step, seconds=time.time()-t0, batch=a.batch, bytes=len(raw), seed=a.seed, noaug=a.no_aug), open(f'{a.out}/train_info.json', 'w'))
print('align.bin', len(raw), 'bytes')
