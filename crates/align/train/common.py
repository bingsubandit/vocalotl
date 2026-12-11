"""Shared constants, CMUdict parsing and Rainbow Passage graph building for the aligner training and evaluation scripts."""
import json, os, re
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CLASSES = json.load(open(os.path.join(HERE, 'classes.json')))   # 'sil' + 39 ARPAbet phones without stress (same as M0)
CID = {c: i for i, c in enumerate(CLASSES)}
VOWELS = set('aa ae ah ao aw ay eh er ey ih iy ow oy uh uw'.split())
SILS = {'[SIL]', '[UNK]', 'sil', 'spn', 'sp', ''}
SR = 16000
HOP = 0.010
T0 = 0.0075          # left edge of frame t is T0 + HOP*t (frame centre 12.5 ms + 10 ms t)


def strip(p):
    return p.lower().rstrip('012')


def load_cmudict(path):
    """cmudict.dict: 'word phone phone ...' with alternatives 'word(2) ...'. Returns {word: [[class ids], ...]} (stress removed,
    duplicate variants removed, order kept)."""
    d = {}
    for line in open(path, encoding='latin-1'):
        line = line.split('#')[0].strip()
        if not line:
            continue
        w, *ph = line.split()
        w = re.sub(r'\(\d+\)$', '', w).lower()
        ids = [CID[strip(p)] for p in ph]
        v = d.setdefault(w, [])
        if ids not in v:
            v.append(ids)
    return d


def words_of(text):
    """Lower-case words of a text; apostrophes kept, other punctuation removed."""
    return re.findall(r"[a-z]+(?:'[a-z]+)*", text.lower())


def graph_text(words):
    """words: list (per word) of list (variants) of lists (class ids) -> text understood by align_cli / parse_graph."""
    return ';'.join('|'.join(','.join(map(str, v)) for v in w) for w in words)


def rainbow_words(cmu, text_path=None):
    """The Rainbow Passage as (word list, graph words). Words missing from CMUdict raise."""
    text = open(text_path or os.path.join(HERE, '..', 'data', 'rainbow.txt'), encoding='utf-8').read()
    ws = words_of(text)
    miss = sorted({w for w in ws if w not in cmu})
    if miss:
        raise KeyError('not in CMUdict: %s' % miss)
    return ws, [cmu[w] for w in ws]
