"""Frame-posterior HMM forced alignment (python reference of wasm/src/lib.rs `viterbi`).
Graph: [G0] P1 [G1] P2 ... PN [GN]; phone = D states (min duration D frames, last state self-loops),
G = optional silence state (one frame minimum, self-loop). Emission score = logp[class] - alpha*log prior[class]."""
import numpy as np
HOP = 0.010; T0 = 0.0075    # left edge of frame t is T0 + HOP*t (frame centre = 12.5 ms + 10 ms t)

def cnn_forward(x, W):
    """x (T,40) -> log posteriors (T,C) using the dequantised folded weights W (npz). Mirrors the Rust forward."""
    def conv(h, w, b, d):                        # w (Cout,Cin,K), same padding
        K = w.shape[2]; T = h.shape[0]; pad = d*(K-1)//2
        hp = np.pad(h, ((pad, pad), (0, 0))); out = np.tile(b, (T, 1))
        for k in range(K): out += hp[k*d:k*d+T] @ w[:, :, k].T
        return out
    h = np.maximum(conv(x, W['w0'], W['b0'], 1), 0)
    for i, d in enumerate((1, 2, 4, 8), 1): h = h + np.maximum(conv(h, W[f'w{i}'], W[f'b{i}'], d), 0)
    z = conv(h, W['w5'], W['b5'], 1)
    z = z - z.max(1, keepdims=True); return z - np.log(np.exp(z).sum(1, keepdims=True))

def hmm_viterbi(em, labels, sil=0, D=3):
    """em (T,C) emission scores; labels list of class ids. returns per-frame node index: even 2k = gap k, odd 2k+1 = phone k."""
    T = em.shape[0]; N = len(labels)
    # state list: (node, sub, class)
    st = []
    for k in range(N+1):
        st.append((2*k, 0, sil))
        if k < N:
            for j in range(D): st.append((2*k+1, j, labels[k]))
    S = len(st); cls = np.array([s[2] for s in st]); NEG = -1e30
    preds = [[] for _ in range(S)]        # predecessors of each state (incl. self-loop)
    idx = {(n, j): i for i, (n, j, c) in enumerate(st)}
    for i, (n, j, c) in enumerate(st):
        if n % 2 == 0:                    # gap k: from itself, from last state of phone k-1
            k = n//2; preds[i].append(i)
            if k > 0: preds[i].append(idx[(2*k-1, D-1)])
        else:
            k = n//2
            if j == 0:
                preds[i].append(idx[(2*k, 0)])                       # from gap k
                if k > 0: preds[i].append(idx[(2*k-1, D-1)])         # directly from phone k-1
            else: preds[i].append(idx[(n, j-1)])
            if j == D-1: preds[i].append(i)
    P = max(len(p) for p in preds); pm = np.full((S, P), -1)
    for i, p in enumerate(preds): pm[i, :len(p)] = p
    d = np.full(S, NEG); d[idx[(0, 0)]] = em[0, sil]; d[idx[(1, 0)]] = em[0, labels[0]]
    bp = np.zeros((T, S), np.int32); valid = pm >= 0
    for t in range(1, T):
        cand = np.where(valid, d[np.where(valid, pm, 0)], NEG); a = cand.argmax(1)
        bp[t] = pm[np.arange(S), a]; d = cand.max(1)+em[t, cls]
    fin = [idx[(2*N, 0)], idx[(2*N-1, D-1)]]; s = fin[int(np.argmax([d[f] for f in fin]))]
    node = np.zeros(T, int)
    for t in range(T-1, -1, -1):
        node[t] = st[s][0]; s = bp[t, s]
    return node

def segments(node, n):
    first = np.full(n, -1); last = np.full(n, -1)
    for t, v in enumerate(node):
        if v % 2 == 1:
            k = v//2
            if first[k] < 0: first[k] = t
            last[k] = t
    return T0+HOP*first, T0+HOP*(last+1)
