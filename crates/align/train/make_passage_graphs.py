"""Write the word graph of every passage in data/passages.json (graph text for parse_graph: words ';', variants '|', class ids ',';
all CMUdict pronunciations, stress removed, duplicates removed, plus the manifest's `pronunciations` for words CMUdict lacks).
Deterministic: the same text and dictionary give the same bytes. Rainbow's output equals the shipped data/rainbow.graph.
usage: make_passage_graphs.py CMUDICT_FILE [OUT_DIR]   (OUT_DIR defaults to ../data; `--check` as OUT_DIR compares with the shipped files)"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

DATA = os.path.join(common.HERE, '..', 'data')


def passages():
    return json.load(open(os.path.join(DATA, 'passages.json')))['passages']


def graph_of(cmu, p):
    """Graph text (with the final newline) of passage `p` from its text file."""
    cmu = dict(cmu)
    for w, ph in p.get('pronunciations', {}).items():
        cmu[w] = [[common.CID[x.lower()] for x in ph.split()]]
    ws, g = common.rainbow_words(cmu, os.path.join(DATA, p['text']))
    return ws, g, common.graph_text(g) + '\n'


if __name__ == '__main__':
    cmu = common.load_cmudict(sys.argv[1])
    out = sys.argv[2] if len(sys.argv) > 2 else DATA
    bad = 0
    for p in passages():
        ws, g, txt = graph_of(cmu, p)
        if out == '--check':
            same = open(os.path.join(DATA, p['graph'])).read() == txt
            bad += not same
            print(p['id'], 'same' if same else 'DIFFERENT')
        else:
            open(os.path.join(out, p['graph']), 'w').write(txt)
            print(p['id'], len(ws), 'words,', sum(len(w) for w in g), 'variants')
    sys.exit(1 if bad else 0)
