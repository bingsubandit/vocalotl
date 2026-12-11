"""Evaluation sets: the M0 dev / test utterances (data/eval_utterances_m0.json) rendered under fixed, seeded conditions.
dev conditions use dev noise files and dev RIRs (same families as training, other files / rooms); test conditions use noise
types, rooms and codecs that no training or selection step has seen (see prep_pools.py)."""
import json, os, zlib
import numpy as np, pandas as pd, soundfile as sf
import common, augment as aug, codec, pools as P

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT_NAME = {'dev': 'dev-clean', 'test': 'test-clean'}


def utterances(split, libri_root, parquet):
    """Utterances with MFA reference (non-silence phones)."""
    lst = json.load(open(os.path.join(HERE, '..', 'data', 'eval_utterances_m0.json')))[split]
    mfa = pd.read_parquet(parquet).set_index('identifier')
    out = []
    for u in lst:
        uid = u['id']; spk, chap, _ = uid.split('-')
        x, sr = sf.read(f'{libri_root}/{spk}/{chap}/{uid}.flac', dtype='float32'); assert sr == 16000
        r = mfa.loc[uid]
        ph, st, en = [], [], []
        for p, a, b in zip(r.phones, r.start, r.end):
            if p in common.SILS:
                continue
            ph.append(common.strip(p)); st.append(float(a)); en.append(float(b))
        out.append(dict(id=uid, spk=spk, sex=u['sex'], f0=u['f0'], x=x, phones=ph, start=st, end=en))
    return out


def q16(x):
    return (np.round(np.clip(x, -1, 1)*32767)/32768).astype(np.float32)


def conditions(split, pdir):
    """name -> function(x, rng, tmpdir). Noise / RIR pools of the split's own family."""
    noise, rirs = P.load_noise(pdir, split), P.load_rirs(pdir, split)
    cods = codec.available(codec.TRAIN if split == 'dev' else codec.TEST)
    def rir(x, rng):
        return aug.apply_rir(x, rirs[rng.integers(len(rirs))])
    def nz(x, rng, snr):
        return aug.add_noise(x, noise.sample(rng, len(x)), snr)
    c = {'clean': lambda x, rng, t: x}
    for s in ((20, 10, 5) if split == 'dev' else (20, 10, 5, 0)):
        c[f'noise_snr{s}'] = (lambda s: lambda x, rng, t: nz(x, rng, s))(s)
    c['reverb'] = lambda x, rng, t: rir(x, rng)
    def phone(x, rng, t):
        x = aug.random_eq(x, rng)
        x = rir(x, rng)
        x = nz(x, rng, rng.uniform(10, 25))
        x = aug.gain_clip(x, rng, p_clip=0.0)
        y, _ = codec.roundtrip(x, cods[rng.integers(len(cods))], rng, t)
        return y
    c['phone'] = phone
    if split == 'test':
        c['quiet'] = lambda x, rng, t: x*10**(-40/20)
        def clipped(x, rng, t):
            lim = 0.25*np.abs(x).max()
            return np.clip(x, -lim, lim)/lim*0.9
        c['clipped'] = clipped
    return c


def render(split, libri_root, parquet, pdir, out, conds=None):
    utts = utterances(split, libri_root, parquet)
    cs = conditions(split, pdir)
    os.makedirs(out, exist_ok=True)
    man = []
    for u in utts:
        man.append({k: v for k, v in u.items() if k != 'x'})
    json.dump(man, open(f'{out}/manifest.json', 'w'))
    with codec.Tmp() as tmp:
        for name, fn in cs.items():
            if conds and name not in conds:
                continue
            os.makedirs(f'{out}/{name}', exist_ok=True)
            for u in utts:
                rng = np.random.default_rng([zlib.crc32(name.encode()), zlib.crc32(u['id'].encode())])
                y = q16(fn(u['x'].copy(), rng, tmp))
                y.astype(np.float32).tofile(f'{out}/{name}/{u["id"]}.f32')
    return list(cs)
