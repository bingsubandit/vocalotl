"""Revalidation of align.bin retrained on our own MFA labels: the criteria of docs/research/prereg-mfa-labels.md, applied mechanically.

  relabel_eval.py human OLD_results.json NEW_results.json OUT.json
      eval_human results (the 2026-12-12 scoring run, committed, and this run's): primary slot midpoint-in (clean TIMIT, strict, vs human),
      Hillenbrand clean slot midpoint-in, TIMIT phone-chain slot midpoint-in, and the paired speaker-cluster bootstrap (new minus old) of
      boundaries within 20 ms and label-matched midpoint-in from the per-utterance counts both runs store.
  relabel_eval.py gate OLD_DIR NEW_DIR OUT.json
      passage gate: synth.json (bench/passages/aligntest.py, `<out>.json`) and real.json (bench/passages/realalign.py stdout) of each model.
  relabel_eval.py cues OLD.jsonl NEW.jsonl OUT.json
      end-to-end dev bench: vocalotl-cues speaker lines of the VCTK dev passage manifest, old vs new model.
  relabel_eval.py decide OUT.json HUMAN.json GATE.json CUES.json
"""
import json, math, sys, zlib
import numpy as np

B = 10000
SEED = 20261218


def human(old_p, new_p, out_p):
    old, new = json.load(open(old_p)), json.load(open(new_p))
    m = lambda d, corpus, cond, key='strict|human': d[corpus][cond]['table'][key]
    r = {}
    tn, to = m(new, 'timit', 'clean'), m(old, 'timit', 'clean')
    r['primary_slot_mid_in'] = dict(new=tn['metrics']['slot_mid_in'], new_ci=tn['ci']['slot_mid_in'], old=to['metrics']['slot_mid_in'],
                                    old_ci=to['ci']['slot_mid_in'], slot_cov_new=tn['metrics']['slot_cov'], slot_cov_old=to['metrics']['slot_cov'])
    for k in ('bd_le20', 'bd_le40', 'bd_med_ms', 'vow_mid_in', 'slot_agree', 'slot_purity', 'bd_cov'):
        r.setdefault('secondary_clean', {})[k] = dict(new=tn['metrics'][k], old=to['metrics'][k])
    r['phone_slot_mid_in'] = dict(new=m(new, 'timit', 'phone')['metrics']['slot_mid_in'], old=m(old, 'timit', 'phone')['metrics']['slot_mid_in'])
    for c in ('p4', 'p8'):
        r[c + '_slot_mid_in'] = dict(new=m(new, 'timit', c)['metrics']['slot_mid_in'], old=m(old, 'timit', c)['metrics']['slot_mid_in'])
    r['hillenbrand_slot_mid_in'] = dict(new=m(new, 'hillenbrand', 'clean')['metrics']['slot_mid_in'], old=m(old, 'hillenbrand', 'clean')['metrics']['slot_mid_in'],
                                       new_edge_le20=m(new, 'hillenbrand', 'clean')['metrics']['edge_le20'], old_edge_le20=m(old, 'hillenbrand', 'clean')['metrics']['edge_le20'])
    # paired: per utterance [utt, n_ref_int, n_bd, n_bd_le20, n_vow, n_vow_in]
    po = {u[0]: u for u in old['timit']['clean']['per_utt']['strict|human']}
    pn = {u[0]: u for u in new['timit']['clean']['per_utt']['strict|human']}
    utts = sorted(set(po) & set(pn))
    spk = sorted({u.split('.')[0] for u in utts})
    S = {s: np.array([[po[u][2], po[u][3], po[u][4], po[u][5], pn[u][2], pn[u][3], pn[u][4], pn[u][5]] for u in utts if u.split('.')[0] == s], float).sum(0) for s in spk}
    M = np.array([S[s] for s in spk])
    def diff(X):
        return np.array([X[..., 5] / X[..., 4] - X[..., 1] / X[..., 0], X[..., 7] / X[..., 6] - X[..., 3] / X[..., 2]])
    point = diff(M.sum(0))
    rng = np.random.default_rng([SEED, zlib.crc32(b'timit/clean/paired')])
    idx = rng.integers(0, len(spk), size=(B, len(spk)))
    boot = diff(M[idx].sum(1))
    ci = np.percentile(boot, [2.5, 97.5], axis=1)
    r['paired_new_minus_old'] = dict(n_utts=len(utts), n_speakers=len(spk),
                                     bd_le20=dict(point=float(point[0]), ci=[float(ci[0, 0]), float(ci[1, 0])]),
                                     vow_mid_in=dict(point=float(point[1]), ci=[float(ci[0, 1]), float(ci[1, 1])]))
    p = r['primary_slot_mid_in']['new']
    r['pass'] = dict(primary=p >= 0.933, bd_le20=r['paired_new_minus_old']['bd_le20']['ci'][0] >= -0.03,
                     vow_mid_in=r['paired_new_minus_old']['vow_mid_in']['ci'][0] >= -0.02,
                     hillenbrand=r['hillenbrand_slot_mid_in']['new'] >= 0.98, phone=r['phone_slot_mid_in']['new'] >= 0.892)
    r['passed'] = all(r['pass'].values())
    json.dump(r, open(out_p, 'w'), indent=1)
    print(json.dumps(r, indent=1))


def _synth(p):
    """aligntest.py <out>.json: {'<text>__<voice>|<graph>': [words found, garbage]} -> right/wrong pass counts per text."""
    d = json.load(open(p))
    out = {}
    for k, (w, g) in d.items():
        a, t = k.split('|'); spoken = a.split('__')[0]
        key = ('right/' + t) if spoken == t else 'wrong'
        e = out.setdefault(key, dict(n=0, pass_gate=0))
        e['n'] += 1; e['pass_gate'] += int(w >= .8 and g <= .25)
    return out


def gate(old_d, new_d, out_p):
    r = {}
    for name, d in (('old', old_d), ('new', new_d)):
        r[name] = dict(synth=_synth(f'{d}/synth.json'), real=json.load(open(f'{d}/real.json')))
    ok = {}
    s = r['new']['synth']
    ok['synth_right_all'] = all(v['pass_gate'] == v['n'] for k, v in s.items() if k.startswith('right/'))
    ok['synth_wrong_none'] = s.get('wrong', dict(pass_gate=0))['pass_gate'] == 0
    rn, ro = r['new']['real'], r['old']['real']
    ok['real_wrong_none'] = all(v['pass_gate'] == 0 for k, v in rn.items() if k.endswith('/wrong'))
    ok['real_right_vs_old'] = all(rn[k]['pass_gate'] >= ro[k]['pass_gate'] - 1 for k in ro if k.endswith('/own'))
    r['pass'] = ok
    r['passed'] = all(ok.values())
    json.dump(r, open(out_p, 'w'), indent=1)
    print(json.dumps(r, indent=1))


def _speakers(p):
    out = {}
    for l in open(p):
        d = json.loads(l)
        if d.get('kind') != 'speaker':
            continue
        c = d.get('cues') or {}
        f0ok = (c.get('f0g_uncensored_frames') or 0) >= 200
        num = lambda k: c.get(k) if isinstance(c.get(k), (int, float)) and math.isfinite(c.get(k)) else float('nan')
        sc = num('scale')
        out[d['speaker']] = dict(ok=d.get('status') == 'ok', pitch=num('f0g_median_st_re100') if f0ok else float('nan'),
                                 res=math.log(sc) if sc > 0 else float('nan'))
    return out


def cues(old_p, new_p, out_p):
    o, n = _speakers(old_p), _speakers(new_p)
    r = dict(lines_old=len(o), lines_new=len(n), ok_old=sum(v['ok'] for v in o.values()), ok_new=sum(v['ok'] for v in n.values()))
    both = [s for s in o if s in n and o[s]['ok'] and n[s]['ok']]
    for k in ('pitch', 'res'):
        d = np.array([n[s][k] - o[s][k] for s in both])
        d = d[np.isfinite(d)]
        a = np.abs(d)
        r[k] = dict(n=int(len(d)), mean=float(d.mean()), median_abs=float(np.median(a)), p95_abs=float(np.percentile(a, 95)), max_abs=float(a.max()))
    r['pass'] = dict(ok_lines=r['ok_new'] >= r['ok_old'] - 2,
                     pitch_median=r['pitch']['median_abs'] <= 0.1, pitch_max=r['pitch']['max_abs'] <= 0.5,
                     res_mean=abs(r['res']['mean']) <= 0.01, res_p95=r['res']['p95_abs'] <= 0.025)
    r['passed'] = all(r['pass'].values())
    json.dump(r, open(out_p, 'w'), indent=1)
    print(json.dumps(r, indent=1))


def decide(out_p, *parts):
    r = {p: json.load(open(p)) for p in parts}
    v = dict(parts={p: x['passed'] for p, x in r.items()}, ship=all(x['passed'] for x in r.values()))
    json.dump(v, open(out_p, 'w'), indent=1)
    print(json.dumps(v, indent=1))


if __name__ == '__main__':
    {'human': human, 'gate': gate, 'cues': cues, 'decide': decide}[sys.argv[1]](*sys.argv[2:])
