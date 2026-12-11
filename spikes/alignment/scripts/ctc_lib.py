"""CTC forced alignment (Viterbi over the CTC lattice) + evaluation metrics. Pure numpy; mirrors web/ctc.js."""
import numpy as np, json

VOWELS = set('aa ae ah ao aw ay eh er ey ih iy ow oy uh uw'.split())
SILS = {'[SIL]', '[UNK]', 'sil', 'spn', 'sp', ''}
FOLD = {'ao': 'aa'}   # TIMIT-39 folding used by the w2v2 model
FRAME = 0.02            # wav2vec2 frame stride (s)
RF_CENTRE = 0.0125      # centre of the first frame's receptive field: 400 samples / 2 = 12.5 ms

def ctc_viterbi(logp, tokens, blank=0):
    """logp (T,V) log posteriors, tokens list of ids. Returns path of extended-state index per frame."""
    T = logp.shape[0]; N = len(tokens); S = 2*N+1
    ext = np.full(S, blank); ext[1::2] = tokens
    NEG = -1e30
    d = np.full((T, S), NEG, dtype=np.float64); bp = np.zeros((T, S), dtype=np.int8)
    d[0, 0] = logp[0, blank]
    if S > 1: d[0, 1] = logp[0, ext[1]]
    skip_ok = np.zeros(S, bool)
    for s in range(3, S, 2): skip_ok[s] = ext[s] != ext[s-2]
    for t in range(1, T):
        prev = d[t-1]
        c0 = prev
        c1 = np.concatenate([[NEG], prev[:-1]])
        c2 = np.concatenate([[NEG, NEG], prev[:-2]]); c2 = np.where(skip_ok, c2, NEG)
        st = np.stack([c0, c1, c2]); a = st.argmax(0)
        d[t] = st.max(0) + logp[t, ext]; bp[t] = a
    s = S-1 if d[T-1, S-1] >= d[T-1, S-2] or S == 1 else S-2
    path = np.zeros(T, int)
    for t in range(T-1, -1, -1):
        path[t] = s; s -= int(bp[t, s])
    return path

def segments(path, n_tok, mode='gap', shift=0.0):
    """Per token (start,end) seconds in the audio timeline. mode: 'spike' (frames labelled with the token),
    'gap' (boundary between adjacent tokens = midpoint of the blank gap; edges end at the spike)."""
    first = np.full(n_tok, -1); last = np.full(n_tok, -1)
    for t, s in enumerate(path):
        if s % 2 == 1:
            k = s//2
            if first[k] < 0: first[k] = t
            last[k] = t
    # time of a frame's left edge, with the receptive-field centre convention: frame t covers [t*F, (t+1)*F)
    st = first*FRAME; en = (last+1)*FRAME
    if mode == 'gap':
        st = st.copy(); en = en.copy()
        for k in range(n_tok-1):
            g0, g1 = en[k], st[k+1]
            m = 0.5*(g0+g1); en[k] = m; st[k+1] = m
    return st+shift, en+shift

def evaluate(ref_phones, ref_start, ref_end, hyp_start, hyp_end):
    """ref_* are non-silence phones only (aligned with hyp). returns dict of arrays."""
    ds = np.abs(np.array(hyp_start)-np.array(ref_start)); de = np.abs(np.array(hyp_end)-np.array(ref_end))
    hm = 0.5*(np.array(hyp_start)+np.array(hyp_end))
    isv = np.array([p in VOWELS for p in ref_phones])
    inside = (hm >= np.array(ref_start)) & (hm <= np.array(ref_end))
    return dict(bd=np.concatenate([ds, de]), vow_in=inside[isv])

def ref_tokens(m, vocab):
    ph, s, e = [], [], []
    for p, a, b in zip(m['phones'], m['start'], m['end']):
        if p in SILS: continue
        ph.append(p.lower().rstrip('012')); s.append(a); e.append(b)
    return ph, s, e
