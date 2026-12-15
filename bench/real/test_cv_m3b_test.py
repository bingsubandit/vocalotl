"""Tests of bench/real/cv_m3b_test.py on synthetic rows and mock archives (no network, no Common Voice data): python3 -I bench/real/test_cv_m3b_test.py"""

import gzip, hashlib, io, json, os, subprocess, sys, tarfile, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cv_m3b_test as C
import draw_test_v3 as D


def p(n):
    return f"common_voice_en_{n}.mp3"


class Rule(unittest.TestCase):
    def test_clip_number(self):
        self.assertEqual(C.clip_number("common_voice_en_41250123.mp3"), 41250123)
        self.assertEqual(C.clip_number("common_voice_en-GB_7.mp3"), 7)
        for bad in ("common_voice_en_12.wav", "clip_12.mp3", "common_voice_en_.mp3", "x/common_voice_en_1.mp3", "common_voice_en_1a.mp3"):
            with self.assertRaises(SystemExit):
                C.clip_number(bad)

    def test_sessions_gap_and_order(self):
        ns = [10, 5, 50005, 50006, 100006, 100007 + 50000, 100007 + 50000 + 50001]
        s = C.split_sessions([p(n) for n in ns])
        # 5,10,50005,50006,100006: every step <= 50000 -> one session; 150007 differs from 100006 by 50001 -> new; 200008 differs by 50001 -> new
        self.assertEqual([[n for n, _ in x] for x in s], [[5, 10, 50005, 50006, 100006], [150007], [200008]])
        s = C.split_sessions([p(1), p(50002)])
        self.assertEqual(len(s), 2)  # 50001 > 50000
        self.assertEqual(len(C.split_sessions([p(1), p(50001)])), 1)  # exactly 50000
        self.assertEqual(len(C.split_sessions([p(1), p(1), p(2)])[0]), 2)  # duplicates once
        self.assertEqual(C.split_sessions([]), [])

    def test_mismatch_fails_loudly(self):
        with self.assertRaises(SystemExit):
            C.split_sessions([p(1), "weird.mp3"])

    def test_choose(self):
        mk = lambda sizes: [[(i, p(i)) for i in range(z)] for z in sizes]
        self.assertEqual(C.choose(mk([12, 30, 12])), [1, 0])  # larger first, tie to the earlier
        self.assertEqual(C.choose(mk([20, 20])), [0, 1])
        self.assertEqual(C.choose(mk([11, 40, 11])), None)  # only one session of >= 12
        self.assertEqual(C.choose(mk([40])), None)
        self.assertEqual(C.choose(mk([12, 11, 13])), [2, 0])


def mp3(secs=0.3):
    return subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency=200:duration={secs}", "-f", "mp3", "pipe:1"],
        check=True,
        capture_output=True,
    ).stdout


def sid_rank(c):
    return D.rank("commonvoice", C.cv.sid(c))


class Mock(unittest.TestCase):
    """Two subsets; 4 fold-4 speakers per label with different session structures; draw n=4 (2 per label)."""

    def build(self, d):
        clients = {}  # client_id -> (label, subset, list of N)
        gen = lambda *runs: [n for base, k in runs for n in range(base, base + k)]
        spec = {}
        for i in range(5):
            spec[f"f{i}"] = ("F", "sub-aaaa1111", gen((1000 * (i + 1), 14 + i), (400000, 13), (900000, 30)))
            spec[f"m{i}"] = ("M", "sub-bbbb2222", gen((100 * (i + 1), 40), (300000, 12 + i % 2)))
        spec["f_one"] = ("F", "sub-aaaa1111", gen((1, 50)))  # one session only: ineligible
        spec["m_small"] = ("M", "sub-bbbb2222", gen((1, 30), (500000, 11)))  # second session too small
        spec["m_excl"] = ("M", "sub-bbbb2222", gen((1, 30), (500000, 30)))  # R3-dropped
        speakers, tsv, clips = [], {"sub-aaaa1111": [], "sub-bbbb2222": []}, {}
        audio = mp3()
        for c, (lab, sub, ns) in spec.items():
            sid = C.cv.sid(c)
            fold = "4"
            speakers.append(dict(corpus="commonvoice", speaker=sid, fold=fold, label=lab, subset=sub.split("-", 1)[1] and sub, disputed=False, touched=False, libritts_p_majority="none"))
            for n in ns:
                tsv[sub].append((c, p(n), f"sentence {n} of {c}"))
                clips.setdefault(sub, {})[p(n)] = audio
        speakers.append(dict(corpus="commonvoice", speaker="0" * 16, fold="1", label="F", subset="sub-aaaa1111", disputed=False, touched=False, libritts_p_majority="none"))
        os.makedirs(os.path.join(d, "arch"))
        for sub in tsv:
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w:gz") as tf:
                def add(name, data):
                    ti = tarfile.TarInfo(name)
                    ti.size = len(data)
                    tf.addfile(ti, io.BytesIO(data))
                head = "client_id\tpath\tsentence\tgender\n"
                # tables first: train.tsv holds half of the rows, validated.tsv all of them (the union must be taken without duplicates)
                rows = tsv[sub]
                add("corp/en/train.tsv", (head + "".join(f"{c}\t{q}\t{t}\tx\n" for c, q, t in rows[::2])).encode())
                add("corp/en/validated.tsv", (head + "".join(f"{c}\t{q}\t{t}\tx\n" for c, q, t in rows)).encode())
                for q, a in sorted(clips[sub].items()):
                    add(f"corp/en/clips/{q}", a)
            open(os.path.join(d, "arch", f"ds-{sub}.tar.gz"), "wb").write(buf.getvalue())
        json.dump(dict(speakers=speakers), open(os.path.join(d, "splits.json"), "w"))
        json.dump(dict(schema="x", speakers={}), open(os.path.join(d, "excl.json"), "w"))
        json.dump(dict(sids=[C.cv.sid("m_excl")]), open(os.path.join(d, "drop.json"), "w"))
        return spec

    def test_draw_and_fetch(self):
        d = tempfile.mkdtemp()
        spec = self.build(d)
        slugs = "ds-sub-aaaa1111,ds-sub-bbbb2222"
        a = lambda *x: C.argparse.Namespace(**dict(x))
        C.draw(
            a(
                ("datasets", slugs), ("splits", f"{d}/splits.json"), ("exclusions", f"{d}/excl.json"), ("drop_clients", f"{d}/drop.json"),
                ("out_list", f"{d}/list.json"), ("out_private", f"{d}/sel.json"), ("local_archives", f"{d}/arch"), ("release_repo", ""), ("work", d), ("n", 4),
            )
        )
        lst = json.load(open(f"{d}/list.json"))
        sel = json.load(open(f"{d}/sel.json"))["speakers"]
        self.assertEqual(lst["eligible"], {"F": 5, "M": 5})
        self.assertEqual(len(lst["sex"]), 4)
        self.assertEqual(sorted(lst["sex"].values()), ["F", "F", "M", "M"])
        self.assertEqual(lst["vctk"], [])
        self.assertNotIn(C.cv.sid("m_excl"), lst["sex"])
        self.assertNotIn(C.cv.sid("f_one"), lst["sex"])
        # the draw is the first 2 per label in hash order among the 5 eligible
        for lab, pre in (("F", "f"), ("M", "m")):
            order = sorted((f"{pre}{i}" for i in range(5)), key=sid_rank)[:2]
            got = {s for s, l in lst["sex"].items() if l == lab}
            self.assertEqual(got, {C.cv.sid(c) for c in order})
        for c, v in zip(lst["sex"], range(4)):
            sz = lst["sessions"][c]
            self.assertTrue(all(isinstance(x, int) for x in sz))
            ch = lst["chosen"][c]
            self.assertGreaterEqual(sz[ch[0]], sz[ch[1]])
            s = sel[c]
            self.assertEqual(len(s["S1"]), min(24, sz[ch[0]]))
            self.assertEqual(len(s["S2"]), min(24, sz[ch[1]]))
            for k in ("S1", "S2"):
                ns = [C.clip_number(x) for x in s[k]]
                self.assertEqual(ns, sorted(ns))
        # the public list holds no path, clip number, sentence or raw client id
        txt = open(f"{d}/list.json").read()
        for bad in ("common_voice_en", ".mp3\"", "sentence", "client_id"):
            self.assertNotIn(bad, txt)
        self.assertEqual(hashlib.sha256(open(f"{d}/sel.json", "rb").read()).hexdigest(), lst["private_selection_sha256"])
        # fetch one subset and check the manifest: chapter 1 = larger session, utterances in clip-number order
        for slug in slugs.split(","):
            w = f"{d}/work_{slug}"
            C.fetch(a(("slug", slug), ("selection", f"{d}/sel.json"), ("list", f"{d}/list.json"), ("local_archives", f"{d}/arch"), ("release_repo", ""), ("work", w)))
            rows = [l.rstrip("\n").split("\t") for l in open(f"{w}/manifest.tsv")]
            self.assertTrue(rows)
            for r in rows:
                self.assertTrue(os.path.exists(os.path.join(w, r[3])))
            for spk in {r[1] for r in rows}:
                mine = [r for r in rows if r[1] == spk]
                ch = [int(r[5].split("chapter=")[1]) for r in mine]
                self.assertEqual(ch, sorted(ch))
                self.assertEqual(ch.count(1), len(sel[spk]["S1"]))
                self.assertEqual(ch.count(2), len(sel[spk]["S2"]))
                self.assertEqual([r[2] for r in mine if r[5].endswith("chapter=1")], [os.path.splitext(x)[0] for x in sel[spk]["S1"]])
                self.assertIn("sentence", mine[0][4])
        # a tampered selection is refused
        sel2 = json.load(open(f"{d}/sel.json"))
        sel2["speakers"][next(iter(sel2["speakers"]))]["S1"].pop()
        json.dump(sel2, open(f"{d}/sel_bad.json", "w"), sort_keys=True, indent=0)
        with self.assertRaises(SystemExit):
            C.fetch(a(("slug", slugs.split(",")[0]), ("selection", f"{d}/sel_bad.json"), ("list", f"{d}/list.json"), ("local_archives", f"{d}/arch"), ("release_repo", ""), ("work", d + "/w2")))

    def test_summary_counts_only(self):
        d = tempfile.mkdtemp()
        tok = lambda se, n, dur=0.1: [dict(se=se, d=dur) for _ in range(n)]
        with gzip.open(f"{d}/t.jsonl.gz", "wt") as f:
            f.write(json.dumps(dict(unit="a", id="a", tokens=tok(1, 100) + tok(2, 80) + tok(2, 5, 0.01))) + "\n")  # short tokens do not count
            f.write(json.dumps(dict(unit="b", id="b", tokens=tok(1, 100) + tok(2, 59))) + "\n")  # below 60 in a session
            f.write(json.dumps(dict(unit="c", id="c", tokens=tok(1, 70))) + "\n")  # one session
        open(f"{d}/h.jsonl", "w").write("".join(json.dumps(dict(speaker=s, hum_flag=v)) + "\n" for s, v in (("a", True), ("b", False), ("c", None))))
        C.summary(C.argparse.Namespace(out=f"{d}/s.json", tokens=[f"{d}/t.jsonl.gz"], hum=[f"{d}/h.jsonl"]))
        s = json.load(open(f"{d}/s.json"))
        self.assertEqual(s["speakers_with_tokens"], 3)
        self.assertEqual(s["speakers_below_60_tokens_in_a_session"], 2)
        self.assertEqual((s["tokens_per_session_min"], s["tokens_per_session_median"]), (59, 80))
        self.assertEqual((s["hum_flagged"], s["hum_not_flagged"], s["hum_insufficient_pause"]), (1, 1, 1))
        C.hum_flagged(C.argparse.Namespace(out=f"{d}/f.json", inputs=[f"{d}/h.jsonl"]))
        self.assertEqual(json.load(open(f"{d}/f.json")), ["a"])


if __name__ == "__main__":
    unittest.main()
