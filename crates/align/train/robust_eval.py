"""Misread, skip, repeat and garbage evaluation of the word-graph decoder, with ground truth from the MFA phone alignment.

Each M0 evaluation utterance is mapped to words (LibriSpeech transcript + CMUdict variants, matched against the MFA phone string; utterances
with a word that matches no variant are dropped). Scenarios (script = what the aligner is told, audio = what was said):
  none     script = the words, all CMUdict variants offered         (does the robust graph cost anything on a faithful read?)
  extra    ~10% extra words in the script that were never spoken    (skipped words)
  missing  ~10% words left out of the script but spoken             (unscripted speech, garbage)
  subst    ~10% script words replaced by another word               (misread words)
  repeat   a phrase of 2-4 words is spoken twice (audio edited)     (repeats)
Per word the outcome is correct if a present word is found with start and end within 40 ms of the truth (any occurrence for a repeated word),
or an absent word has no visit. Same conditions as run_eval.py (clean and degraded). Use `--search` on dev only to choose the decoder penalties.
"""
import argparse, json, os, subprocess, sys, zlib
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common, evalsets, score

SR = 16000
SCEN = ['none', 'extra', 'missing', 'subst', 'repeat']


def transcripts(root, utts):
    t = {}
    for u in utts:
        spk, chap, _ = u['id'].split('-')
        p = f'{root}/{spk}/{chap}/{spk}-{chap}.trans.txt'
        if p not in t:
            t[p] = dict(l.strip().split(' ', 1) for l in open(p))
    return lambda uid: t[f"{root}/{uid.split('-')[0]}/{uid.split('-')[1]}/{'-'.join(uid.split('-')[:2])}.trans.txt"][uid]


def word_map(u, text, cmu):
    P = [common.CID[p] for p in u['phones']]
    pos, words = 0, []
    for w in common.words_of(text):
        if w not in cmu:
            return None
        hit = [(vi, v) for vi, v in enumerate(cmu[w]) if P[pos:pos+len(v)] == v]
        if not hit:
            return None
        vi, v = hit[0]
        words.append(dict(w=w, var=vi, i0=pos, i1=pos+len(v), start=u['start'][pos], end=u['end'][pos+len(v)-1]))
        pos += len(v)
    return words if pos == len(P) else None


def build(split, libri, parquet, pdir, cmu, out, seed=0):
    utts = evalsets.utterances(split, libri, parquet)
    tr = transcripts(libri, utts)
    vocab = sorted(cmu)
    conds_all = evalsets.conditions(split, pdir)
    conds = {k: conds_all[k] for k in ('clean', 'phone', 'noise_snr10')}
    os.makedirs(out, exist_ok=True)
    items, dropped = [], 0
    from evalsets import codec
    with codec.Tmp() as tmp:
        for u in utts:
            wm = word_map(u, tr(u['id']), cmu)
            if wm is None:
                dropped += 1
                continue
            rng = np.random.default_rng([seed, zlib.crc32(u['id'].encode())])
            n = len(wm)
            for sc in SCEN:
                x = u['x']; script = []; truth = []                  # per script word: dict(present, occ=[(start,end)])
                shift = 0.0
                if sc in ('none', 'extra', 'missing', 'subst'):
                    drop = set(); sub = {}; extra_after = {}
                    if sc == 'missing':
                        k = max(1, n//10); starts = rng.choice(n, k, replace=False)
                        for s in starts:
                            for j in range(s, min(n, s+(rng.integers(1, 4) if rng.random() < 0.3 else 1))):
                                drop.add(int(j))
                        drop = set(list(drop)[:max(1, n//5)])
                    if sc == 'subst':
                        for s in rng.choice(n, max(1, n//10), replace=False):
                            sub[int(s)] = vocab[rng.integers(len(vocab))]
                    if sc == 'extra':
                        for s in rng.choice(n, max(1, n//10), replace=False):
                            extra_after[int(s)] = vocab[rng.integers(len(vocab))]
                    for i, w in enumerate(wm):
                        if i in drop:
                            continue
                        if i in sub:
                            script.append(cmu[sub[i]]); truth.append(dict(present=False, occ=[], word=sub[i], true=w['w']))
                        else:
                            script.append(cmu[w['w']]); truth.append(dict(present=True, occ=[(w['start'], w['end'])], word=w['w']))
                        if i in extra_after:
                            script.append(cmu[extra_after[i]]); truth.append(dict(present=False, occ=[], word=extra_after[i]))
                    missing_spans = [(wm[i]['start'], wm[i]['end']) for i in sorted(drop)]
                else:    # repeat
                    L = int(rng.integers(2, 5)); i0 = int(rng.integers(0, max(1, n-L-1))); i1 = min(n-1, i0+L-1)
                    prev_end = wm[i0-1]['end'] if i0 > 0 else max(wm[i0]['start']-0.1, 0.0)
                    a = 0.5*(prev_end+wm[i0]['start']); nxt = wm[i1+1]['start'] if i1+1 < n else wm[i1]['end']+0.1
                    b = 0.5*(wm[i1]['end']+nxt)
                    ia, ib = int(round(a*SR)), int(round(b*SR)); cf = int(0.005*SR)
                    seg = x[ia:ib].copy(); ramp = np.linspace(0, 1, cf, dtype=np.float32)
                    first = x[:ib].copy(); first[-cf:] *= ramp[::-1]
                    seg[:cf] *= ramp; seg[-cf:] *= ramp[::-1]
                    rest = x[ib:].copy(); rest[:cf] *= ramp
                    x = np.concatenate([first, seg, rest]); d = (ib-ia)/SR
                    for i, w in enumerate(wm):
                        script.append(cmu[w['w']])
                        occ = [(w['start'], w['end'])]
                        if i0 <= i <= i1:
                            occ.append((w['start']+d, w['end']+d))
                        elif i > i1:
                            occ = [(w['start']+d, w['end']+d)]
                        truth.append(dict(present=True, occ=occ, word=w['w']))
                    missing_spans = []
                gtxt = common.graph_text(script)
                for cn, fn in conds.items():
                    r2 = np.random.default_rng([seed, zlib.crc32(u['id'].encode()), zlib.crc32((sc+cn).encode())])
                    y = evalsets.q16(fn(x.copy(), r2, tmp))
                    key = f"{u['id']}.{sc}.{cn}"
                    os.makedirs(f'{out}/audio', exist_ok=True)
                    y.astype(np.float32).tofile(f'{out}/audio/{key}.f32')
                    items.append(dict(key=key, id=u['id'], scen=sc, cond=cn, graph=gtxt, truth=truth, sex=u['sex'], f0=u['f0'], missing=missing_spans, n_true=n,
                                      words=[w['w'] for w in wm]))
    json.dump(items, open(f'{out}/items.json', 'w'))
    print('robust items', len(items), 'utterances dropped (no variant match)', dropped, flush=True)
    return items


def run(cli, model, out, items, mode, params, tag):
    b, o = f'{out}/batch_{tag}.tsv', f'{out}/out_{tag}.tsv'
    with open(b, 'w') as f:
        for it in items:
            f.write(f"{it['key']}\t{out}/audio/{it['key']}.f32\t{it['graph']}\t{mode}\t{params}\n")
    subprocess.run([cli, model, b, o], check=True)
    return score.read_out(o)


def judge(items, segs, visits, tol=0.04):
    """Per item: dict(ok_present, n_present, ok_absent, n_absent, bd20, bd40, garbage_cover, repeat_found, ...)."""
    res = []
    for it in items:
        v = visits.get(it['key'], np.zeros((0, 8))); s = segs.get(it['key'], np.zeros((0, 8)))
        T0, H = common.T0, common.HOP
        by = {}
        for r in v:
            by.setdefault(int(r[0]), []).append((T0+H*r[3], T0+H*r[4], r[5]))
        r = dict(present=0, found=0, within20=0, within40=0, absent=0, absent_found=0, absent_found_hi=0, rep_n=0, rep_both=0, conf_present=[], conf_absent=[])
        for i, t in enumerate(it['truth']):
            occ = by.get(i, [])
            if t['present']:
                r['present'] += 1
                if occ:
                    r['found'] += 1
                    best = max(occ, key=lambda o: o[2]); r['conf_present'].append(best[2])
                    e = min(max(abs(best[0]-a), abs(best[1]-b)) for a, b in t['occ'])
                    r['within20'] += e <= 0.02+1e-9; r['within40'] += e <= tol+1e-9
                if len(t['occ']) == 2:
                    r['rep_n'] += 1
                    r['rep_both'] += sum(1 for o in occ if min(max(abs(o[0]-a), abs(o[1]-b)) for a, b in t['occ']) <= 0.1) >= 2
            else:
                r['absent'] += 1
                if occ:
                    r['absent_found'] += 1; r['conf_absent'].append(max(o[2] for o in occ))
        gar = 0.0; tot = 0.0
        for a, b in it['missing']:
            tot += b-a
            for q in s[s[:, 0] == 1]:
                gar += max(0.0, min(b, T0+H*q[5])-max(a, T0+H*q[4]))
        r['gar_cover'], r['gar_total'] = gar, tot
        res.append(r)
    return res


def aggregate(items, res):
    out = {}
    for sc in SCEN:
        for cn in ('clean', 'phone', 'noise_snr10', 'ALL'):
            idx = [i for i, it in enumerate(items) if it['scen'] == sc and (cn == 'ALL' or it['cond'] == cn)]
            if not idx:
                continue
            g = lambda k: sum(res[i][k] for i in idx)
            pres, ab = g('present'), g('absent')
            correct = g('within40')+(ab-g('absent_found'))
            d = dict(words=pres+ab, present=pres, absent=ab, found=g('found')/max(pres, 1), le20=g('within20')/max(pres, 1), le40=g('within40')/max(pres, 1),
                     absent_rejected=(1-g('absent_found')/ab) if ab else None, word_acc=correct/max(pres+ab, 1),
                     garbage_cover=(g('gar_cover')/g('gar_total')) if g('gar_total') else None, repeat_both=(g('rep_both')/g('rep_n')) if g('rep_n') else None)
            out[f'{sc}/{cn}'] = d
    return out


def objective(agg):
    """Mean word accuracy over scenarios (conditions pooled)."""
    return float(np.mean([agg[f'{sc}/ALL']['word_acc'] for sc in SCEN]))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--split', required=True); ap.add_argument('--libri', required=True); ap.add_argument('--parquet', required=True); ap.add_argument('--pools', required=True)
    ap.add_argument('--cmudict', required=True); ap.add_argument('--model', required=True); ap.add_argument('--cli', required=True); ap.add_argument('--work', required=True)
    ap.add_argument('--out', required=True); ap.add_argument('--params', default=''); ap.add_argument('--base', default='alpha=0.5 d=4'); ap.add_argument('--search', action='store_true')
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    cmu = common.load_cmudict(a.cmudict)
    wd = f'{a.work}/robust_{a.split}'
    items = json.load(open(f'{wd}/items.json')) if os.path.exists(f'{wd}/items.json') else build(a.split, a.libri, a.parquet, a.pools, cmu, wd)
    if a.search:
        # coordinate search, dev only: skip, rep, garb, enter
        cur = dict(skip=8.0, rep=8.0, garb=2.0, enter=4.0); grid = dict(skip=[2, 4, 8, 12, 16], rep=[2, 4, 8, 12, 16], garb=[0.5, 1, 2, 3, 4], enter=[0, 2, 4, 8, 12])
        hist = []
        def ev(p, tag):
            ps = a.base+' '+' '.join(f'{k}={v}' for k, v in p.items())
            sg, vs, _ = run(a.cli, a.model, wd, items, 'robust', ps, tag)
            agg = aggregate(items, judge(items, sg, vs)); return objective(agg), agg
        best, _ = ev(cur, 'search'); hist.append((dict(cur), best))
        for rnd in range(2):
            for k in grid:
                for v in grid[k]:
                    if v == cur[k]:
                        continue
                    p = dict(cur); p[k] = v; sc, _ = ev(p, 'search'); hist.append((p, sc))
                    print(rnd, p, '%.4f' % sc, flush=True)
                    if sc > best + 1e-9:
                        best, cur = sc, p
        json.dump(dict(best=cur, objective=best, history=hist), open(f'{a.out}/robust_search_{a.split}.json', 'w'), indent=1)
        print('BEST', cur, best)
    else:
        rows = {}
        for mode, ps, tag in [('strict', a.base, 'strict'), ('robust', a.base+' '+a.params, 'robust')]:
            sg, vs, _ = run(a.cli, a.model, wd, items, mode, ps, tag)
            rows[tag] = aggregate(items, judge(items, sg, vs))
        json.dump(rows, open(f'{a.out}/robust_{a.split}.json', 'w'), indent=1)
        L = ['| scenario | decoder | words | found | <=20 ms | <=40 ms | absent words rejected | garbage cover of unscripted speech | repeats seen twice | word accuracy |', '|---|---|---|---|---|---|---|---|---|---|']
        f = lambda v: '-' if v is None else '%.1f%%' % (100*v)
        for sc in SCEN:
            for tag in ('strict', 'robust'):
                d = rows[tag][f'{sc}/ALL']
                L.append(f"| {sc} | {tag} | {d['words']} | {f(d['found'])} | {f(d['le20'])} | {f(d['le40'])} | {f(d['absent_rejected'])} | {f(d['garbage_cover'])} | {f(d['repeat_both'])} | {f(d['word_acc'])} |")
        open(f'{a.out}/robust_{a.split}.md', 'w').write('\n'.join(L)+'\n'); print('\n'.join(L))
