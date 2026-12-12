"""Build the augmentation pools from the downloaded corpora.

  prep_pools.py noise  --demand DIR --rirs DIR --out DIR      noise_{train,dev,test}.npz
  prep_pools.py rir    --rirs DIR --out DIR                  rir_{train,dev,test}.npz
  prep_pools.py codec  --libri DIR --parquet FILE --out DIR --n N   codec_pool.npz (augmented + codec segments of train-clean-100)

Splits (nothing is shared between the three):
  noise  train: MUSAN free-sound (the RIRS_NOISES pointsource_noises), crc32(name) % 10 < 8     dev: the same, % 10 >= 8
         test (other recordings, other kinds of places, never seen): DEMAND, channel 1 of each of 17 environments
  RIR    train: simulated small and medium rooms 1-160 (5 RIRs per room) + RWCP real RIRs
         dev:   simulated small and medium rooms 161-200 (5 per room) + REVERB 2014 real RIRs
         test:  simulated LARGE rooms 1-40 (3 per room, 30-50 m wide, a different room family) + Aachen (AIR) real RIRs
  codec  train: mp3 opus gsm g722 mulaw       test: aac vorbis speex (render_eval.py)
"""
import os
for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import argparse, glob, sys, zlib, time
from multiprocessing import Pool
import numpy as np, soundfile as sf
from scipy import signal
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common, augment as aug, codec


def read16(f, max_s=None):
    x, sr = sf.read(f, dtype='float32', always_2d=True)
    x = x.mean(1)
    if sr != 16000:
        g = np.gcd(sr, 16000); x = signal.resample_poly(x, 16000//g, sr//g).astype(np.float32)
    if max_s:
        x = x[:int(max_s*16000)]
    return x


def pack(arrs, dtype):
    off = np.concatenate([[0], np.cumsum([len(a) for a in arrs])]).astype(np.int64)
    return np.concatenate(arrs).astype(dtype), off


def prep_noise(a):
    free = sorted(glob.glob(f'{a.rirs}/RIRS_NOISES/pointsource_noises/*.wav'))        # = the MUSAN free-sound recordings
    demand = sorted(glob.glob(f'{a.demand}/*/ch01.wav'))                              # DEMAND, one channel per environment
    if a.max_files:
        free, demand = free[:a.max_files], demand[:a.max_files]
    h = lambda f: zlib.crc32(os.path.basename(f).encode()) % 10
    sets = {'train': [f for f in free if h(f) < 8], 'dev': [f for f in free if h(f) >= 8], 'test': demand}
    for k, fs in sets.items():
        arrs = [np.clip(read16(f, 120)*32768, -32768, 32767).astype(np.int16) for f in fs]     # at most 2 minutes per file
        d, off = pack(arrs, np.int16)
        np.savez(f'{a.out}/noise_{k}.npz', data=d, off=off)
        print('noise', k, len(fs), 'files', d.size/16000/3600, 'h', flush=True)


def prep_rir(a):
    R = f'{a.rirs}/RIRS_NOISES'
    maxn = 16000*3//2

    def load(fs):
        out = []
        for f in fs:
            h = read16(f)
            if len(h) < 2000:
                continue
            p = int(np.argmax(np.abs(h))); h = h[p:p+maxn]
            out.append((h/(np.sqrt((h**2).sum())+1e-9)*32767*0.5).astype(np.int16))     # stored as int16, 0.5 of unit energy -> rescaled on use
        return out

    def sim(kind, rooms, per):
        fs = []
        for r in rooms:
            g = sorted(glob.glob(f'{R}/simulated_rirs/{kind}/Room{r:03d}/*.wav'))
            fs += g[:per]
        return fs
    real = sorted(glob.glob(f'{R}/real_rirs_isotropic_noises/*.wav'))
    isrir = lambda f: 'noise' not in os.path.basename(f)
    sets = {'train': sim('smallroom', range(1, 161), 5) + sim('mediumroom', range(1, 161), 5) + [f for f in real if isrir(f) and os.path.basename(f).startswith('RWCP')],
            'dev': sim('smallroom', range(161, 201), 5) + sim('mediumroom', range(161, 201), 5) + [f for f in real if isrir(f) and os.path.basename(f).startswith('RVB2014')],
            'test': sim('largeroom', range(1, 41), 3) + [f for f in real if isrir(f) and os.path.basename(f).startswith('air_')]}
    for k, fs in sets.items():
        if a.max_files:
            fs = fs[::max(1, len(fs)//a.max_files)]
        hs = load(fs)
        d, off = pack(hs, np.int16)
        np.savez(f'{a.out}/rir_{k}.npz', data=d, off=off)
        print('rir', k, len(hs), flush=True)


_G = {}


def _init(libri, parquet, out):
    import data, pools
    _G['c'] = data.Corpus(libri, parquet)
    _G['aug'] = pools.make_augmenter(out, 'train')
    _G['codecs'] = codec.available(codec.TRAIN)


def _one(i):
    import data
    rng = np.random.default_rng([12345, i])
    c = _G['c']
    u = rng.choice(len(c), p=c.dur/c.dur.sum())
    n_max = int(c.dur[u]*16000)
    s0 = 160*int(rng.integers(0, max((n_max-data.SEG)//160, 1)))
    x = data.read_crop(c.items[u], s0, data.SEG)
    x = _G['aug'](x, rng)
    name = _G['codecs'][rng.integers(len(_G['codecs']))]
    with codec.Tmp() as t:
        try:
            y, lag = codec.roundtrip(x, name, rng, t)
        except Exception as e:
            return None
    return u, s0, np.clip(y*32768, -32768, 32767).astype(np.int16)


def prep_codec(a):
    t0 = time.time()
    with Pool(a.procs, initializer=_init, initargs=(a.libri, a.parquet, a.out)) as p:
        res = [r for r in p.imap(_one, range(a.n), chunksize=16) if r is not None]
    np.savez(f'{a.out}/codec_pool.npz', data=np.stack([r[2] for r in res]), utt=np.array([r[0] for r in res]), start=np.array([r[1] for r in res]))
    print('codec pool', len(res), 'segments', '%.0f s' % (time.time()-t0), flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['noise', 'rir', 'codec']); ap.add_argument('--demand'); ap.add_argument('--rirs'); ap.add_argument('--libri'); ap.add_argument('--parquet')
    ap.add_argument('--out', required=True); ap.add_argument('--n', type=int, default=4000); ap.add_argument('--procs', type=int, default=os.cpu_count()); ap.add_argument('--max-files', type=int, default=0)
    a = ap.parse_args(); common.assert_not_locked(a.demand, a.rirs, a.libri, a.parquet, a.out); os.makedirs(a.out, exist_ok=True)
    {'noise': prep_noise, 'rir': prep_rir, 'codec': prep_codec}[a.cmd](a)
