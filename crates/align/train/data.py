"""Training data: LibriSpeech utterances with MFA phone intervals, online augmentation, pre-rendered codec segments."""
import glob, os
import numpy as np, pandas as pd, soundfile as sf
from scipy import signal
import common, feats
import augment as aug

SEG = 64000                      # samples per training segment (4 s -> 398 frames)
NF = feats.n_frames(SEG)


class Corpus:
    """Utterances of a LibriSpeech split with MFA intervals. Only files present on disk are used."""
    def __init__(self, root, parquet, exclude_spk=(), only_spk=None, min_s=4.0, subset=1.0, seed=0):
        common.assert_not_locked(root, parquet)
        mfa = pd.read_parquet(parquet).set_index('identifier')
        self.items = []
        for f in sorted(glob.glob(f'{root}/*/*/*.flac')):
            uid = os.path.basename(f)[:-5]; spk = uid.split('-')[0]
            if spk in exclude_spk or (only_spk is not None and spk not in only_spk) or uid not in mfa.index:
                continue
            r = mfa.loc[uid]
            if r.duration < min_s:
                continue
            st = np.asarray(r.start, np.float64); en = np.asarray(r.end, np.float64)
            cl = np.array([common.CID.get(common.strip(p), 0) if p not in common.SILS else 0 for p in r.phones], np.int8)
            self.items.append((f, uid, spk, float(r.duration), st, en, cl))
        if subset < 1.0:
            rng = np.random.default_rng(seed)
            keep = rng.random(len(self.items)) < subset
            self.items = [it for it, k in zip(self.items, keep) if k]
        self.dur = np.array([it[3] for it in self.items])

    def __len__(self):
        return len(self.items)

    def labels(self, i, t_src):
        """Class per source time (s) array, via the MFA intervals."""
        _, _, _, _, st, en, cl = self.items[i]
        k = np.searchsorted(en, t_src, side='right')
        k = np.minimum(k, len(cl)-1)
        out = np.where((t_src >= st[k]) & (t_src < en[k]), cl[k], 0)
        return out.astype(np.int64)

    def frame_labels(self, i, start_sample, n_frames, speed=1.0):
        """Labels of the frames of a segment taken at `start_sample` of utterance i and played `speed` times faster."""
        t = 0.01*np.arange(n_frames)+0.0125
        return self.labels(i, start_sample/common.SR+t*speed)


def read_crop(item, start, n):
    x = sf.read(item[0], start=start, frames=n, dtype='float32')[0]
    if len(x) < n:
        x = np.concatenate([x, np.zeros(n-len(x), np.float32)])
    return x


class CodecPool:
    """Pre-rendered augmented + codec segments: data (N, SEG) int16, utt (N), start (N)."""
    def __init__(self, path):
        z = np.load(path)
        self.data, self.utt, self.start = z['data'], z['utt'], z['start']

    def __len__(self):
        return len(self.data)


class Batcher:
    def __init__(self, corpus, augmenter, codec_pool=None, scale=3.0, p_pool=0.25, p_speed=0.5, speed=(0.85, 1.2), seed=0):
        self.c, self.aug, self.pool = corpus, augmenter, codec_pool
        self.scale, self.p_pool, self.p_speed, self.speed = scale, p_pool, p_speed, speed
        self.seed = seed
        self.w = corpus.dur/corpus.dur.sum()

    def example(self, rng):
        if self.pool is not None and len(self.pool) and rng.random() < self.p_pool:
            j = rng.integers(len(self.pool))
            x = self.pool.data[j].astype(np.float32)/32768.0
            i, s0 = int(self.pool.utt[j]), int(self.pool.start[j])
            return x, self.c.frame_labels(i, s0, NF)
        i = rng.choice(len(self.c), p=self.w)
        f = rng.uniform(*self.speed) if rng.random() < self.p_speed else 1.0
        p = int(round(100/f)); f = 100/p                       # resampling ratio p/100 -> played f times faster
        n_src = int(np.ceil(SEG*f))+2*160
        n_max = int(self.c.dur[i]*common.SR)
        s0 = 160*int(rng.integers(0, max((n_max-n_src)//160, 1)))
        x = read_crop(self.c.items[i], s0, n_src)
        if f != 1.0:
            x = signal.resample_poly(x, p, 100).astype(np.float32)
        x = x[:SEG]
        x = self.aug(x, rng)
        return x, self.c.frame_labels(i, s0, NF, f)

    def batch(self, step, B):
        rng = np.random.default_rng([self.seed, step])
        xs, ys = [], []
        for _ in range(B):
            x, y = self.example(rng)
            xs.append(feats.features(x, self.scale)); ys.append(y)
        return np.stack(xs).transpose(0, 2, 1).copy(), np.stack(ys)

    def stream(self, B, start=0, depth=6, workers=2):
        from collections import deque
        from concurrent.futures import ThreadPoolExecutor
        ex = ThreadPoolExecutor(workers); futs = deque(); s = start
        for _ in range(depth):
            futs.append(ex.submit(self.batch, s, B)); s += 1
        while True:
            b = futs.popleft().result()
            futs.append(ex.submit(self.batch, s, B)); s += 1
            yield b
