"""Load the prepared noise / RIR / codec pools (built by prep_pools.py)."""
import os
import numpy as np
import augment as aug
import data


def load_noise(d, split):
    p = os.path.join(d, f'noise_{split}.npz')
    if not os.path.exists(p):
        return None
    z = np.load(p)
    return aug.NoisePool(z['data'], z['off'])


def load_rirs(d, split):
    p = os.path.join(d, f'rir_{split}.npz')
    if not os.path.exists(p):
        return []
    z = np.load(p)
    return [z['data'][a:b].astype(np.float32)/16384.0 for a, b in zip(z['off'][:-1], z['off'][1:])]


def make_augmenter(d, split, **kw):
    return aug.Augmenter(load_noise(d, split), load_rirs(d, split), **kw)


def load_codec_pool(d):
    p = os.path.join(d, 'codec_pool.npz')
    return data.CodecPool(p) if os.path.exists(p) else None
