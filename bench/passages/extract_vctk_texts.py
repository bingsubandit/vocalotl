"""Manifest of VCTK dev speakers x texts (docs/research/prereg-passage-shift.md), parallel range fetch. usage: extract_vctk_texts.py SPLITS.json WORK VCTK-Corpus-0.92.zip (the 11.7 GB zip, downloaded once)"""
import os as _os
ROOT = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', '..') + '/'
import sys, os, re, json, zipfile, struct, zlib, urllib.request, concurrent.futures as cf, subprocess
sys.path.insert(0, '' + ROOT + 'crates/pipeline/adapters')
import common
URL = "https://datashare.ed.ac.uk/bitstream/handle/10283/3443/VCTK-Corpus-0.92.zip"
words = lambda s: len(re.findall(r"[a-z]+(?:'[a-z]+)*", s.lower()))
sp = json.load(open(sys.argv[1]))['speakers']
dev = sorted(s['speaker'] for s in sp if s['corpus'] == 'vctk' and s['fold'] not in ('test', 'excluded'))
Z = sys.argv[3]; z = zipfile.ZipFile(Z); info_by = {i.filename: i for i in z.infolist()}
import threading
TL = threading.local()
sex = {}
for l in z.read("speaker-info.txt").decode().splitlines()[1:]:
    f = l.split()
    if len(f) >= 3: sex[f[0]] = f[2]
def get(name):
    if not hasattr(TL, 'z'): TL.z = zipfile.ZipFile(Z)
    return TL.z.read(name)
pool = cf.ThreadPoolExecutor(4)
txtnames = [n for n in info_by if n.startswith('txt/') and n.split('/')[1] in dev and n.endswith('.txt') and n[-7:-4].isdigit() and int(n[-7:-4]) <= 80]
txt = dict(zip(txtnames, pool.map(lambda n: get(n).decode('utf-8', 'replace').strip(), txtnames)))
print('texts', len(txt), flush=True)
groups = {'rainbow_app': range(6, 12), 'stella': range(1, 6), 'rainbow_rest': range(12, 19)}
jobs, sel_log, TW = [], {}, {}
for spk in dev:
    T = lambda n: txt.get(f"txt/{spk}/{spk}_{n:03d}.txt")
    W = lambda n: f"wav48_silence_trimmed/{spk}/{spk}_{n:03d}_mic1.flac"
    sel = {g: [(n, T(n)) for n in r if T(n) and W(n) in info_by] for g, r in groups.items()}
    news, tot, n = [], 0, 25
    while tot < 98 and n < 600:
        if T(n) and W(n) in info_by: news.append((n, T(n))); tot += words(T(n))
        n += 1
    sel['news'] = news
    sel_log[spk] = {g: [n for n, _ in v] for g, v in sel.items()}
    TW[spk] = {g: min(1.0, sum(words(t) for _, t in v) / {'rainbow_app': 98, 'stella': 69, 'rainbow_rest': 100, 'news': 98}[g]) for g, v in sel.items()}
    for g, v in sel.items():
        for n, t in v: jobs.append((spk, g, n, t, W(n)))
os.makedirs(os.path.join(sys.argv[2], 'wav'), exist_ok=True)
def do(j):
    spk, g, n, t, w = j
    rel = f"wav/{spk}_{n:03d}.wav"
    p = os.path.join(sys.argv[2], rel)
    if not os.path.exists(p):
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'flac', '-i', 'pipe:0', '-ac', '1', '-c:a', 'pcm_s16le', p], input=get(w), check=True)
    return j, rel
lines = []
for k, (j, rel) in enumerate(pool.map(do, jobs)):
    spk, g, n, t, w = j
    lines.append('\t'.join(['vctk', f'{spk}-{g}', f'{spk}_{n:03d}', rel, t.replace('\t', ' '), f'sex={sex.get(spk,"?")},text={g}'.replace(',', ';')]))
    if k % 200 == 0: print(k, len(jobs), flush=True)
open(os.path.join(sys.argv[2], 'manifest.tsv'), 'w').write('\n'.join(lines) + '\n')
json.dump(sel_log, open(os.path.join(sys.argv[2], 'selection.json'), 'w')); json.dump(TW, open(os.path.join(sys.argv[2], 'tw.json'), 'w'))
print('done', len(lines))
