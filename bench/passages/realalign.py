"""App-mode alignment of real VCTK readings joined into one take per speaker and text. usage: realalign.py WORK OUTDIR"""
ROOT = __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..') + '/'
import sys, os, json, subprocess, collections, re, statistics as st
sys.path.insert(0, '' + ROOT + 'crates/align/train'); import common
cmu = common.load_cmudict(os.environ['CMUDICT'])
W, O = sys.argv[1], sys.argv[2]; os.makedirs(O, exist_ok=True)
man = [l.rstrip('\n').split('\t') for l in open(f'{W}/manifest.tsv') if l.strip()]
by = collections.defaultdict(list)
for c, spk, utt, rel, text, meta in man: by[spk].append((rel, text))
graphs = {}
def graph(text):
    ws = common.words_of(text); ws = [w for w in ws if w in cmu]
    return common.graph_text([cmu[w] for w in ws]), len(ws)
app = {'rainbow_app': open(os.path.join(os.environ['GRAPHS'], 'rainbow.graph')).read().strip(), 'stella': open(os.path.join(os.environ['GRAPHS'], 'stella.graph')).read().strip()}
rows, nw = [], {}
sil = b'\x00' * (4 * 4800)  # 0.3 s at 16 kHz f32
for key, items in sorted(by.items()):
    spk, g = key.split('-', 1)
    if g not in ('rainbow_app', 'stella', 'rainbow_rest'): continue
    pcm = b''
    for rel, _ in items:
        pcm += subprocess.run(['ffmpeg', '-v', 'error', '-i', f'{W}/{rel}', '-ar', '16000', '-ac', '1', '-f', 'f32le', '-'], capture_output=True, check=True).stdout + sil
    f = f'{O}/{key}.f32'; open(f, 'wb').write(pcm)
    own, n = graph(' '.join(t for _, t in items)); nw[key + '|own'] = n
    rows.append(f'{key}|own\t{f}\t{own}\trobust')
    wrong = 'stella' if g != 'stella' else 'rainbow_app'
    rows.append(f'{key}|wrong\t{f}\t{app[wrong]}\trobust'); nw[key + '|wrong'] = len(app[wrong].split(';'))
open(f'{O}/batch.tsv', 'w').write('\n'.join(rows) + '\n')
subprocess.run(['' + ROOT + 'crates/align/target/release/align_cli', '' + ROOT + 'crates/align/models/align.bin', f'{O}/batch.tsv', f'{O}/out.tsv'], check=True)
words, garb, T = collections.defaultdict(set), collections.Counter(), {}
for l in open(f'{O}/out.tsv'):
    f = l.rstrip('\n').split('\t')
    if f[1] == 'V': words[f[0]].add(int(f[2]))
    elif f[1] == 'S' and f[2] == '1': garb[f[0]] += int(f[7]) - int(f[6])
    elif f[1] == 'T': T[f[0]] = int(f[2])
res = collections.defaultdict(list)
for k in T:
    key, kind = k.split('|'); g = key.split('-', 1)[1]
    res[(g, kind)].append((len(words[k]) / nw[k], garb[k] / T[k]))
summary = {}
for (g, kind), v in sorted(res.items()):
    w = [x[0] for x in v]; gb = [x[1] for x in v]
    summary[f'{g}/{kind}'] = dict(n=len(v), words_found_median=st.median(w), words_found_min=min(w), garbage_median=st.median(gb), garbage_max=max(gb),
                                  pass_gate=sum(a >= .8 and b <= .25 for a, b in v))
json.dump(summary, sys.stdout, indent=1)
