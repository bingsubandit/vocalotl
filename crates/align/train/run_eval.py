"""Strict forced-alignment accuracy (M0 protocol: the reference phone string, silences removed) per condition, split by sex and F0 band.

usage: run_eval.py --split dev|test --libri DIR(LibriSpeech/<split>-clean) --parquet FILE --pools DIR --model align.bin --cli align_cli --work DIR --out DIR
       [--params 'alpha=0.5 d=4'] [--tag NAME]
Renders the evaluation audio once (cached in --work), aligns it with the native CLI (the same Rust code that is compiled to WebAssembly)
and writes accuracy_<split>_<tag>.md / .json. Never used to select anything on the test split: that is the caller's job."""
import argparse, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import evalsets, score

ap = argparse.ArgumentParser()
ap.add_argument('--split', required=True); ap.add_argument('--libri', required=True); ap.add_argument('--parquet', required=True)
ap.add_argument('--pools', required=True); ap.add_argument('--model', required=True); ap.add_argument('--cli', required=True)
ap.add_argument('--work', required=True); ap.add_argument('--out', required=True); ap.add_argument('--params', default='alpha=0.5 d=4'); ap.add_argument('--tag', default='strict')
ap.add_argument('--conds', default=''); ap.add_argument('--grid', action='store_true', help='dev only: choose alpha and d, print and write strict_params.txt')
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
ev = f'{a.work}/eval_{a.split}'
if not os.path.exists(f'{ev}/manifest.json'):
    evalsets.render(a.split, a.libri, a.parquet, a.pools, ev)
man = json.load(open(f'{ev}/manifest.json'))
conds = [c for c in sorted(os.listdir(ev)) if os.path.isdir(f'{ev}/{c}') and (not a.conds or c in a.conds.split(','))]
order = ['clean'] + [c for c in conds if c != 'clean']
if a.grid:
    assert a.split == 'dev', 'settings are chosen on dev speakers only'
    best = None
    for alpha in (0.0, 0.5, 1.0):
        for d in (3, 4, 5):
            vals = []
            for c in order:
                b = f'{a.work}/batch_grid.tsv'; o = f'{a.work}/out_grid.tsv'
                score.strict_batch(man, f'{ev}/{c}', b, f'alpha={alpha} d={d}'); score.run_cli(a.cli, a.model, b, o)
                sm = score.summary(score.score_strict(man, score.read_out(o)[0]))
                vals.append(sm['le20']+sm['vow_in'])
            m = float(np.mean(vals)); print('alpha', alpha, 'd', d, 'mean(le20+vowel_in) over conditions %.4f' % m, flush=True)
            if best is None or m > best[0]:
                best = (m, alpha, d)
    a.params = f'alpha={best[1]} d={best[2]}'
    open(f'{a.out}/strict_params.txt', 'w').write(a.params+'\n'); print('chosen', a.params)
lines = ['| condition | subset | boundaries | <=20 ms | <=40 ms | median | vowels | vowel mid-in |', '|---|---|---|---|---|---|---|---|']
res = {}; conf = {}
for c in order:
    b = f'{a.work}/batch_{a.split}_{c}.tsv'; o = f'{a.work}/out_{a.split}_{c}_{a.tag}.tsv'
    score.strict_batch(man, f'{ev}/{c}', b, a.params)
    score.run_cli(a.cli, a.model, b, o)
    segs, _, info = score.read_out(o)
    rows = score.score_strict(man, segs)
    lines += score.table(rows, c)
    res[c] = score.summary(rows); conf[c] = score.confidence_report(rows)
    res[c]['ms_per_min_audio'] = float(sum(v[1]+v[2] for v in info.values())/(sum(m['n'] for m in [dict(n=len(np.fromfile(f"{ev}/{c}/{m['id']}.f32", np.float32))/16000/60) for m in man])))
open(f'{a.out}/accuracy_{a.split}_{a.tag}.md', 'w').write('\n'.join(lines)+'\n')
json.dump(dict(params=a.params, accuracy=res, confidence=conf), open(f'{a.out}/accuracy_{a.split}_{a.tag}.json', 'w'), indent=1)
print('\n'.join(lines))
print(json.dumps(conf, indent=1))
