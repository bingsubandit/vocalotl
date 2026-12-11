"""Write data/rainbow.graph (graph text for parse_graph: words ';', variants '|', class ids ',') and data/rainbow_words.txt from the
passage text and CMUdict (all alternative pronunciations, stress removed, duplicates removed). Class ids follow train/classes.json.
usage: make_rainbow_graph.py CMUDICT_FILE"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
cmu = common.load_cmudict(sys.argv[1])
ws, g = common.rainbow_words(cmu)
d = os.path.join(common.HERE, '..', 'data')
open(f'{d}/rainbow.graph', 'w').write(common.graph_text(g)+'\n')
open(f'{d}/rainbow_words.txt', 'w').write('\n'.join(ws)+'\n')
print(len(ws), 'words,', sum(len(w) for w in g), 'pronunciation variants,', sum(len(v) for w in g for v in w), 'phones in all variants')
