"""Every passage's graph builds deterministically from its text and CMUdict, and equals the shipped file (Rainbow's is the byte-identical
original). usage: CMUDICT=path/to/cmudict.dict python3 -m unittest test_passage_graphs   (skipped without CMUDICT; fetch with train/fetch_data.sh cmudict)"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common, make_passage_graphs as m

CMU = os.environ.get('CMUDICT')


@unittest.skipUnless(CMU and os.path.exists(CMU), 'set CMUDICT')
class PassageGraphs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cmu = common.load_cmudict(CMU)

    def test_each_graph_equals_the_shipped_file_and_is_deterministic(self):
        for p in m.passages():
            ws, g, txt = m.graph_of(self.cmu, p)
            self.assertEqual(txt, m.graph_of(self.cmu, p)[2], p['id'])
            self.assertEqual(txt, open(os.path.join(m.DATA, p['graph'])).read(), p['id'])
            self.assertEqual(len(txt.strip().split(';')), len(ws), p['id'])

    def test_rainbow_is_the_original_graph(self):
        p = next(q for q in m.passages() if q['id'] == 'rainbow')
        ws, g = common.rainbow_words(self.cmu)
        self.assertEqual(m.graph_of(self.cmu, p)[2], common.graph_text(g) + '\n')

    def test_wayfaring_comes_from_the_override(self):
        w = next(q for q in m.passages() if q['id'] == 'wind')
        self.assertNotIn('wayfaring', self.cmu)
        self.assertIn('wayfaring', w['pronunciations'])
        self.assertEqual(len(m.graph_of(self.cmu, w)[1]), 123)

    def test_every_word_of_every_other_passage_is_in_cmudict(self):
        for p in m.passages():
            miss = [x for x in common.words_of(open(os.path.join(m.DATA, p['text'])).read()) if x not in self.cmu and x not in p.get('pronunciations', {})]
            self.assertEqual(miss, [], p['id'])


if __name__ == '__main__':
    unittest.main()
