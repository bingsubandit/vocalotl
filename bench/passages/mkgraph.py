"""Graph for any passage text (as make_rainbow_graph.py), with a small override list for words missing from CMUdict. usage: mkgraph.py CMUDICT TEXT OUT"""
import os as _os
ROOT = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', '..') + '/'
import sys
sys.path.insert(0, '' + ROOT + 'crates/align/train')
import common
cmu = common.load_cmudict(sys.argv[1])
cmu.setdefault('wayfaring', [[common.CID[p.lower()] if p.lower() in common.CID else common.CID[p] for p in 'W EY F EH R IH NG'.split()]])
ws, g = common.rainbow_words(cmu, sys.argv[2])
open(sys.argv[3], 'w').write(common.graph_text(g))
print(sys.argv[2], len(ws), 'words', sum(len(w) for w in g), 'variants')
