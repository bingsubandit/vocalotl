"""Tests of the clip selection rule (data/clips/select.py). Run: python3 -I data/clips/test_select.py"""

import importlib.util, os, unittest

spec = importlib.util.spec_from_file_location(
    "clipsel", os.path.join(os.path.dirname(os.path.abspath(__file__)), "select.py")
)
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)


def u(utt, group, idx, dur, snr=30.0):
    return {"utt": utt, "group": group, "idx": idx, "dur": dur, "snr": snr}


class Window(unittest.TestCase):
    def test_joins_consecutive_up_to_target(self):
        items = [u(f"1-2-{i}", "2", i, 4.0) for i in range(5)]
        w = S.best_window(items)
        self.assertEqual(
            [i["idx"] for i in w], [0, 1, 2]
        )  # 3 * 4 + 2 * 0.3 = 12.6; four would be 4 * 4 + 3 * 0.3 = 16.9 > 15
        self.assertLessEqual(S.total_s(w), S.TARGET_S)

    def test_gap_counted(self):
        items = [u("a-b-0", "b", 0, 7.4), u("a-b-1", "b", 1, 7.4)]
        self.assertEqual(len(S.best_window(items)), 1)  # 14.8 + 0.3 > 15

    def test_not_consecutive_not_joined(self):
        items = [u("a-b-0", "b", 0, 5.0), u("a-b-2", "b", 2, 5.0)]
        self.assertEqual(len(S.best_window(items)), 1)

    def test_none_when_all_too_long(self):
        self.assertIsNone(S.best_window([u("a-b-0", "b", 0, 20.0)]))


class Choose(unittest.TestCase):
    def test_band_excludes_noisy_neighbour(self):
        utts = [
            u("1-2-0", "2", 0, 5.0, 40.0),
            u("1-2-1", "2", 1, 5.0, 40.0),
            u("1-2-2", "2", 2, 5.0, 20.0),  # 20 dB below the median: not joined
        ]
        w, how = S.choose(utts)
        self.assertEqual([i["utt"] for i in w], ["1-2-0", "1-2-1"])
        self.assertEqual(how, "chapter")

    def test_band_is_relative_to_median_not_best(self):
        utts = [u(f"1-2-{i}", "2", i, 4.0, 30.0) for i in range(3)] + [
            u("1-3-0", "3", 0, 4.0, 100.0)  # an outlier estimate must not exclude the others
        ]
        w, _ = S.choose(utts)
        self.assertEqual(len(w), 3)

    def test_longest_stretch_wins_over_higher_snr(self):
        utts = [u("1-2-0", "2", 0, 3.0, 45.0)] + [
            u(f"1-3-{i}", "3", i, 4.5, 44.0) for i in range(3)
        ]
        w, _ = S.choose(utts)
        self.assertEqual(w[0]["group"], "3")

    def test_one_chapter_only(self):
        utts = [u("1-2-0", "2", 0, 4.0), u("1-3-1", "3", 1, 4.0)]
        w, _ = S.choose(utts)
        self.assertEqual(len(w), 1)

    def test_too_long_falls_back_to_shortest(self):
        utts = [u("1-2-0", "2", 0, 20.0), u("1-2-5", "2", 5, 18.0)]
        w, how = S.choose(utts)
        self.assertEqual((w[0]["utt"], how), ("1-2-5", "long"))

    def test_empty(self):
        self.assertIsNone(S.choose([]))


class Vctk(unittest.TestCase):
    def v(self, n, dur=3.0, snr=30.0):
        g = "a" if n in S.RAINBOW else "b" if n < 6 else "c"
        return u(f"p225_{n:03d}", g, n, dur, snr)

    def test_rainbow_in_order_from_the_first_sentence(self):
        utts = [self.v(n) for n in (1, 2, 3, 6, 7, 8, 9, 10, 11, 30)]
        w, how = S.choose(utts, rainbow=True)
        self.assertEqual(how, "rainbow")
        self.assertEqual(
            [i["idx"] for i in w], [6, 7, 8, 9]
        )  # 4 * 3 + 0.9 = 12.9; five would be 16.2

    def test_rainbow_with_a_gap_in_numbering(self):
        utts = [self.v(7), self.v(8), self.v(9)]  # 006 missing
        w, how = S.choose(utts, rainbow=True)
        self.assertEqual((how, [i["idx"] for i in w]), ("rainbow", [7, 8, 9]))

    def test_rainbow_beats_better_snr_elsewhere(self):
        utts = [self.v(6, 3.0, 25.0), self.v(26, 3.0, 45.0), self.v(27, 3.0, 45.0)]
        w, how = S.choose(utts, rainbow=True)
        self.assertEqual((how, w[0]["idx"]), ("rainbow", 6))

    def test_fallback_to_other_utterances(self):
        utts = [self.v(1), self.v(2), self.v(26), self.v(27), self.v(28)]
        w, how = S.choose(utts, rainbow=True)
        self.assertEqual(how, "other")
        self.assertEqual(
            [i["idx"] for i in w], [26, 27, 28]
        )  # longest of the two runs, 1 and 2 are the elicitation paragraph

    def test_noisy_rainbow_sentence_not_joined(self):
        utts = [self.v(6, 3.0, 30.0), self.v(7, 3.0, 30.0), self.v(8, 3.0, 10.0)]
        w, _ = S.choose(utts, rainbow=True)
        self.assertEqual([i["idx"] for i in w], [6, 7])


class Clean(unittest.TestCase):
    def rec(self, **q):
        base = {"snr_db": 30.0, "clip_frac": 0, "duration_s": 4.0}
        return {"status": "ok", "quality": {**base, **q}}

    def test_clean(self):
        self.assertEqual(S.clean(self.rec()), (30.0, 4.0))

    def test_rejects(self):
        self.assertIsNone(S.clean(self.rec(clip_frac=0.01)))
        self.assertIsNone(S.clean(self.rec(snr_db=None)))
        self.assertIsNone(S.clean({**self.rec(), "status": "failed"}))


if __name__ == "__main__":
    unittest.main()
