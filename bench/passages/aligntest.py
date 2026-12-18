"""Align every audio (id = <text>__<voice>) with every passage graph (robust, the app's mode); print words found share and garbage share (app definitions)."""
import os as _os
ROOT = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', '..') + '/'
import sys, os, glob, subprocess, collections, json
d, out = sys.argv[1], sys.argv[2]
texts = ['rainbow', 'stella', 'north_wind_townsend', 'north_wind_ipa1912', 'bakery', 'storm']
G = {t: open(f'{t}.graph').read().strip() for t in texts}
nw = {t: len(G[t].split(';')) for t in texts}
rows = []
for f in sorted(glob.glob(f'{d}/*.f32')):
    a = os.path.basename(f)[:-4]
    for t in texts: rows.append(f'{a}|{t}\t{f}\t{G[t]}\trobust')
open('batch.tsv', 'w').write('\n'.join(rows) + '\n')
subprocess.run(['' + ROOT + 'crates/align/target/release/align_cli', '' + ROOT + 'crates/align/models/align.bin', 'batch.tsv', out], check=True)
words, garb, T = collections.defaultdict(set), collections.Counter(), {}
for l in open(out):
    f = l.rstrip('\n').split('\t')
    if f[1] == 'V': words[f[0]].add(int(f[2]))
    elif f[1] == 'S' and f[2] == '1': garb[f[0]] += int(f[7]) - int(f[6])
    elif f[1] == 'T': T[f[0]] = int(f[2])
res = {k: (len(words[k]) / nw[k.split('|')[1]], garb[k] / T[k]) for k in T}
json.dump(res, open(out + '.json', 'w'), indent=0)
by = collections.defaultdict(list)
for k, (w, g) in res.items():
    a, t = k.split('|'); spoken = a.split('__')[0]
    by[(spoken == t, t if spoken == t else 'wrong')].append((w, g))
for key in sorted(by):
    v = by[key]; ws = sorted(x[0] for x in v); gs = sorted(x[1] for x in v)
    print(key, 'n', len(v), 'words found min %.2f median %.2f' % (ws[0], ws[len(ws)//2]), 'garbage median %.2f max %.2f' % (gs[len(gs)//2], gs[-1]), 'pass(>=0.8 words, <=0.25 garbage) %d/%d' % (sum(w >= .8 and g <= .25 for w, g in v), len(v)))
