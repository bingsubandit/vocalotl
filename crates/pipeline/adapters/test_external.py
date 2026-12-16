"""Tests of the EARS, SAA and PTMV adapters (synthetic fixtures, no network): python3 -I test_external.py (run from this folder).
Covers layout parsing, the label mapping, the SAA list rule, the PTMV grouping rule and shard selection."""

import collections, io, json, os, subprocess, sys, tempfile, unittest, zipfile
import xml.sax.saxutils as sx

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common, ears, ptmv, saa


def wav(path_or_none, secs=0.3, rate=16000):
    out = path_or_none or "pipe:1"
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency=200:duration={secs}:sample_rate={rate}", "-f", "wav", out],
        check=True, capture_output=True,
    )
    return r.stdout


class Ears(unittest.TestCase):
    NAMES = (
        ["p001/rainbow_%02d_%s.wav" % (n, s) for n in range(1, 9) for s in ears.STYLES]
        + ["p001/sentences_01_regular.wav", "p001/emo_anger_sentences.wav", "p001/freeform_speech_01.wav", "p001/vegetative_cough.wav",
           "p001/rainbow_09_regular.wav", "p001/rainbow_01_shouting.wav", "p001/rainbow_01_regular.txt", "__MACOSX/p001/rainbow_01_regular.wav", "p001/"]
    )

    def test_select_members(self):
        sel = ears.select_members(self.NAMES)
        self.assertEqual(len(sel), 56)
        self.assertEqual({t[1] for t in sel}, {"0%d" % i for i in range(1, 9)})
        self.assertEqual({t[2] for t in sel}, set(ears.STYLES))
        self.assertEqual(sel[0], ("p001/rainbow_01_regular.wav", "01", "regular"))
        # zips without a folder prefix work too
        self.assertEqual(len(ears.select_members([n.split("/")[-1] for n in self.NAMES if n.startswith("p001/rainbow")])), 56)

    def test_label_mapping(self):
        f = ears.label_meta({"gender": "female", "age": "36-45"})
        self.assertEqual((f["sex"], f["report"], f["age"]), ("F", "yes", "36-45"))
        m = ears.label_meta({"gender": "male", "age": "18-25"})
        self.assertEqual((m["sex"], m["report"]), ("M", "yes"))
        for g in ("non-binary / third gender", "prefer not to answer", ""):
            o = ears.label_meta({"gender": g, "age": "prefer not to answer"})
            self.assertEqual((o["sex"], o["report"], o["gender_ears"]), ("O", "no", g))
        self.assertEqual(ears.label_meta({"gender": "male"})["age"], "na")

    def test_shards_cover_once(self):
        ids = ["p%03d" % i for i in range(1, 108)]
        got = [ears_ for k in range(8) for ears_ in common.pick_speakers(ids, k, 8)]
        self.assertEqual(sorted(got), ids)
        self.assertEqual(common.pick_speakers(ids, 0, 107, 5), ["p001"])
        self.assertEqual(common.pick_speakers(ids, 2, 8, 3), ["p003", "p011", "p019"])

    def test_parse_styles(self):
        self.assertEqual(ears.parse_styles(""), ears.STYLES)
        self.assertEqual(ears.parse_styles("regular"), ("regular",))
        self.assertEqual(ears.parse_styles("lowpitch, regular"), ("regular", "lowpitch"))
        for bad in ("high-pitch", "regular,loudest"):
            with self.assertRaises(SystemExit):
                ears.parse_styles(bad)

    def test_style_filter_end_to_end(self):
        rows = self.run_root(["--styles", "regular"])
        self.assertEqual(len(rows), 4)  # 2 speakers x parts 01, 02 of regular; the whisper files are not read
        self.assertTrue(all("style=regular;" in r[5] and r[2].endswith("_regular") for r in rows))
        self.assertEqual(len(self.run_root(["--styles", "whisper"])), 4)
        self.assertEqual(len(self.run_root([])), 8)

    def test_end_to_end_root(self):
        rows = self.run_root([])
        self.assertEqual(len(rows), 8)
        self.assertEqual({r[1] for r in rows}, {"p001", "p002"})
        r = [r for r in rows if r[1] == "p002" and r[2] == "rainbow_02_whisper"][0]
        self.assertEqual(r[4], "text 2")
        self.assertIn("sex=O;report=no;gender_ears=prefer not to answer;age=26-35;style=whisper;part=02", r[5])

    def run_root(self, extra):
        root, work = tempfile.mkdtemp(), tempfile.mkdtemp()
        stats = {"p001": {"gender": "female", "age": "18-25"}, "p002": {"gender": "prefer not to answer", "age": "26-35"}}
        trans = {f"rainbow_0{n}_{s}": f"text {n}" for n in range(1, 9) for s in ears.STYLES}
        for name, obj in (("speaker_statistics.json", stats), ("transcripts.json", trans)):
            open(os.path.join(root, name), "w").write(json.dumps(obj))
        for spk in stats:
            os.makedirs(os.path.join(root, spk))
            for n in ears.select_members(Ears.NAMES):
                if n[1] in ("01", "02") and n[2] in ("regular", "whisper"):
                    open(os.path.join(root, spk, os.path.basename(n[0])), "wb").write(wav(None))
            open(os.path.join(root, spk, "emo_anger_sentences.wav"), "wb").write(b"not read")
        old = dict(ears.SHA256)
        import hashlib
        ears.SHA256.update({k: hashlib.sha256(open(os.path.join(root, k), "rb").read()).hexdigest() for k in old})
        sys.argv = ["ears.py", "--subset", "rainbow", "--shard", "0", "--shards", "1", "--work", work, "--root", root] + extra
        try:
            ears.main()
        finally:
            ears.SHA256.update(old)
        rows = [l.rstrip("\n").split("\t") for l in open(os.path.join(work, "manifest.tsv"))]
        self.assertTrue(all(os.path.exists(os.path.join(work, r[3])) for r in rows))
        return rows

    def test_pin_mismatch(self):
        root = tempfile.mkdtemp()
        open(os.path.join(root, "speaker_statistics.json"), "w").write("{}")
        with self.assertRaises(SystemExit):
            ears.load_json("speaker_statistics.json", root)


def xlsx(rows, head):
    """Minimal .xlsx with shared strings (the layout of speaker_information.xlsx)."""
    ss, cells = [], []
    cols = "ABCDEFGHIJKLMNOPQR"
    for ri, row in enumerate([head] + rows, 1):
        cs = []
        for ci, v in enumerate(row):
            if v is None:
                continue
            ss.append(str(v))
            cs.append(f'<c r="{cols[ci]}{ri}" t="s"><v>{len(ss) - 1}</v></c>')
        cells.append(f'<row r="{ri}">{"".join(cs)}</row>')
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("xl/sharedStrings.xml", f'<sst xmlns="{ns}">' + "".join(f"<si><t>{sx.escape(s)}</t></si>" for s in ss) + "</sst>")
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{ns}"><sheetData>{"".join(cells)}</sheetData></worksheet>')
    return b.getvalue()


HEAD = ["speakerid", "speaker", "native_language", "age", "gender", "speech_sample"]


class Saa(unittest.TestCase):
    ROWS = [
        [1, 1, "english", 30, "female", "english1.mp3"],  # kept, L1 English
        [2, 2, "english", 18, "male", "english2.mp3"],  # kept: 18 is enough
        [3, 3, "korean", 17, "male", "korean3.mp3"],  # under 18
        [4, 4, "korean", 40, "other", "korean4.mp3"],  # gender not f/m
        [5, 5, "korean", 40, " Female ", "korean5.mp3"],  # kept (case, spaces)
        [6, 6, "agni", 25, "male", "agni 1.mp3"],  # audio is misspelt (agni 1.flac absent -> no exact stem)
        [7, 7, "french", 25, "male", "french7.mp3"],  # no audio at all
        [8, 8, "thai", None, "male", "thai8.mp3"],  # age missing
        [9, 9, "thai", "x", "male", "thai9.mp3"],  # age unreadable
        [10, 10, "thai", 33, "male", "dup.mp3"],  # two rows share one file: both go
        [11, 11, "thai", 34, "female", "dup.mp3"],
        [12, 12, "thai", 34, "female", None],  # no sample cell
    ]
    FLAC = ["english1.flac", "english2.flac", "korean3.flac", "korean4.flac", "korean5.flac", "thai8.flac", "thai9.flac", "dup.flac",
            "agni1.flac", "extra_without_row.flac", "notes.txt"]

    def build(self):
        return saa.build_list(saa.read_xlsx(xlsx(self.ROWS, HEAD)), self.FLAC)

    def test_rule_counts(self):
        c = self.build()["counts"]
        self.assertEqual(c["metadata_rows"], 12)
        self.assertEqual(c["flac_files"], 10)
        self.assertEqual(c["flac_without_row"], 2)  # agni1, extra_without_row
        self.assertEqual((c["no_audio"], c["duplicate_audio"], c["age_missing"], c["under_18"], c["gender_not_f_m"]), (3, 2, 2, 1, 1))
        self.assertEqual((c["kept"], c["kept_female"], c["kept_male"], c["kept_english_l1"]), (3, 2, 1, 2))
        self.assertEqual(c["metadata_rows"], c["kept"] + sum(c[k] for k in ("no_audio", "duplicate_audio", "age_missing", "under_18", "gender_not_f_m")))

    def test_list_content_has_hashed_ids_only(self):
        lst = self.build()
        self.assertEqual(set(lst["speakers"]), {saa.hash_id(s) for s in ("english1", "english2", "korean5")})
        self.assertEqual(lst["speakers"][saa.hash_id("english2")], {"sex": "M", "age_band": "18-29", "l1": "english", "l1_english": "yes"})
        self.assertEqual(lst["speakers"][saa.hash_id("korean5")]["age_band"], "30-49")
        self.assertNotIn("english1", json.dumps(lst))
        self.assertTrue(all(len(k) == 16 for k in lst["speakers"]))

    def test_age_bands_and_rate(self):
        self.assertEqual([saa.age_band(a) for a in (18, 29.9, 30, 49, 50, 69, 70, 99)], ["18-29", "18-29", "30-49", "30-49", "50-69", "50-69", "70+", "70+"])
        hdr = bytearray(b"fLaC" + bytes([0, 0, 0, 34]) + bytes(34))
        hdr[18], hdr[19], hdr[20] = 0x0A, 0xC4, 0x42  # 44100 Hz = 0x0AC44
        self.assertEqual(saa.flac_rate(bytes(hdr)), 44100)
        self.assertIsNone(saa.flac_rate(b"RIFF" + bytes(40)))

    def test_adapter_reads_only_the_list(self):
        root, work = tempfile.mkdtemp(), tempfile.mkdtemp()
        lst = self.build()
        lp = os.path.join(work, "list.json")
        json.dump(lst, open(lp, "w"))
        for n in ("english1", "english2", "korean5", "korean3"):  # korean3 is under 18: present on disk, never read
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=200:duration=0.3:sample_rate=22050", os.path.join(root, n + ".flac")], check=True)
        sys.argv = ["saa.py", "--subset", "all", "--shard", "0", "--shards", "1", "--work", work + "/w", "--root", root, "--speaker-list", lp]
        out = io.StringIO()
        old, sys.stdout = sys.stdout, out
        try:
            saa.main()
        finally:
            sys.stdout = old
        rows = [l.split("\t") for l in open(work + "/w/manifest.tsv")]
        self.assertEqual(sorted(r[1] for r in rows), sorted(lst["speakers"]))
        self.assertIn("22050: 3", out.getvalue())
        self.assertNotIn(rows[0][1], out.getvalue())

    def test_missing_audio_is_an_error(self):
        work = tempfile.mkdtemp()
        lp = os.path.join(work, "list.json")
        json.dump(self.build(), open(lp, "w"))
        sys.argv = ["saa.py", "--subset", "all", "--work", work + "/w", "--root", work, "--speaker-list", lp]
        with self.assertRaises(SystemExit):
            saa.main()

    def test_shards(self):
        ids = sorted(self.build()["speakers"])
        got = [i for k in range(2) for i in saa.select_speakers(ids, k, 2)]
        self.assertEqual(sorted(got), ids)
        self.assertEqual(saa.select_speakers(ids, 0, 2, 1), ids[:1])


class Ptmv(unittest.TestCase):
    def test_grouping_rule(self):
        nb = ["Non-binary trans man", "Masculine leaning non binary", "Androgynous Trans Non-Binary", "Transmasculine non-binary",
              "Part gay man part badass dyke aka non-binary", "Non-binary, but with recognition of being assigned male and not full rejection of it.",
              "Nonbinary Man", "NON‑BINARY", "non–binary", "non binary", "Non  binary"]
        other = ["Cis man", "Trans masculine / transexual / butch", "Trans man on T for 5 months", "Male", "Male, transgender", "Cisgender man but idk",
                 "Binary man", "non", "", None, "enby"]
        self.assertTrue(all(ptmv.identity_group(t) == "nonbinary" for t in nb), [t for t in nb if ptmv.identity_group(t) != "nonbinary"])
        self.assertTrue(all(ptmv.identity_group(t) == "other" for t in other))

    README = "\n".join(
        ["intro", "Table 1. Demographics of the 20 Talkers in Objective 1.", "ID", "Gender", "Pronouns", "Age", "Race/Ethnicity"]
        + sum([[f"{i:03d}", "Nonbinary Man" if i in (1, 2) else "Male" if i % 2 else "Cis man", "He/him" if i % 3 else " ", "30", "White"] for i in range(1, 21)], [])
        + ["", "Of all 47 respondents", "Table 2. Sentence Stimuli", "", "Sentence ID", "Sentence"]
        + sum([[str(i), f"Sentence {i} isn’t long."] for i in range(1, 28)], [])
        + ["", "after"]
    )

    def test_parse_readme(self):
        ident, sent = ptmv.parse_readme(self.README)
        self.assertEqual(len(ident), 20)
        self.assertEqual(ident["001"], "Nonbinary Man")
        self.assertEqual(sorted(sent), list(range(1, 28)))
        self.assertEqual(sent[27], "Sentence 27 isn't long.")
        self.assertEqual(sum(ptmv.identity_group(v) == "nonbinary" for v in ident.values()), 2)

    def test_select_files(self):
        names = ["POV_001/POV_001_sent01.wav", "POV_001/POV_001_sent01.TextGrid", "POV_001/POV_001_cape01.wav", "POV_001/POV_001_rainXX.wav",
                 "x/POV_002/POV_002_sent27.wav", "POV_002/POV_001_sent02.wav", "__MACOSX/POV_001/POV_001_sent03.wav", "POV_003/POV_003_rain.wav"]
        got = [(t[1], t[2], t[3], t[4]) for t in ptmv.select_files(names)]
        self.assertEqual(got, [("POV_001", "rainbow", "rainbow", 0), ("POV_001", "sent01", "sentence", 1), ("POV_002", "sent27", "sentence", 27), ("POV_003", "rainbow", "rainbow", 0)])

    def test_hash_and_shards(self):
        self.assertEqual(len(ptmv.hash_id("POV_001")), 16)
        self.assertNotIn("001", ptmv.hash_id("POV_001"))
        f = [f"POV_{i:03d}" for i in range(1, 21)]
        self.assertEqual(sorted(x for k in range(3) for x in common.pick_speakers(f, k, 3)), f)

    def test_end_to_end_root_prints_only_counts(self):
        root, work = tempfile.mkdtemp(), tempfile.mkdtemp()
        with open(os.path.join(root, "ReadMe.rtf.txt"), "w", encoding="utf-8") as f:
            f.write(self.README)
        with zipfile.ZipFile(os.path.join(root, "PaletteOfVoices.zip"), "w") as z:
            w = wav(None)
            for i in (1, 3):
                for f in ("sent01", "sent28", "rainXX", "cape01"):
                    z.writestr(f"POV_{i:03d}/POV_{i:03d}_{f}.wav", w)
        import hashlib
        old = ptmv.README_SHA256
        ptmv.README_SHA256 = hashlib.sha256(open(os.path.join(root, "ReadMe.rtf.txt"), "rb").read()).hexdigest()
        sys.argv = ["ptmv.py", "--subset", "all", "--work", work, "--root", root]
        out, err, o, e = io.StringIO(), io.StringIO(), sys.stdout, sys.stderr
        sys.stdout, sys.stderr = out, err
        try:
            ptmv.main()
        finally:
            sys.stdout, sys.stderr = o, e
            ptmv.README_SHA256 = old
        rows = [l.rstrip("\n").split("\t") for l in open(os.path.join(work, "manifest.tsv"))]
        self.assertEqual(len(rows), 4)  # sent01 and rainbow of 2 talkers; sent28 and cape are not used
        self.assertEqual({r[5] for r in rows}, {"sex=?;group=nonbinary;kind=sentence", "sex=?;group=nonbinary;kind=rainbow", "sex=?;group=other;kind=sentence", "sex=?;group=other;kind=rainbow"})
        self.assertEqual(len({r[1] for r in rows}), 2)
        self.assertTrue(all(len(r[1]) == 16 and "POV" not in r[1] for r in rows))
        self.assertEqual(out.getvalue().strip().splitlines()[-1], "ptmv: 2 talkers (1 nonbinary, 1 other), 4 files")
        self.assertEqual(len(out.getvalue().strip().splitlines()), 2)  # manifest line and the counts line only
        self.assertNotIn("POV", out.getvalue() + err.getvalue())
        self.assertTrue(os.path.exists(os.path.join(root, "PaletteOfVoices.zip")))  # --root: input kept


if __name__ == "__main__":
    unittest.main()
