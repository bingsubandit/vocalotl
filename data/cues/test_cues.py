#!/usr/bin/env python3
"""Offline tests of collect.py (selection) and merge.py (hum stripping, public Common Voice table). Run: python3 -I data/cues/test_cues.py"""

import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import collect, merge


class Collect(unittest.TestCase):
    def test_artifacts_skip_commonvoice_and_pick_newest(self):
        A = lambda n, t, **k: {"name": n, "created_at": t, "expired": False, "id": 1, **k}
        got = collect.pick_artifacts(
            [
                A("cues-vctk-all-0of8", "2026-12-13T00:00:00Z"),
                A("cues-vctk-all-0of8", "2026-12-14T00:00:00Z"),
                A("cues-commonvoice-cv26-0of8", "2026-12-14T00:00:00Z"),
                A("cues-vctk-all-1of8-tar", "2026-12-14T00:00:00Z"),
                A("cues-vctk-smoke", "2026-12-14T00:00:00Z"),
                A("cues-vctk-all-2of8", "2026-12-01T00:00:00Z"),
                A("cues-vctk-all-3of8", "2026-12-15T00:00:00Z"),
                A("other", "2026-12-14T00:00:00Z"),
            ],
            "2026-12-12T05:00:00Z",
            "2026-12-15T00:00:00Z",
        )
        self.assertEqual(sorted(got), ["cues-vctk-all-0of8"])
        self.assertEqual(got["cues-vctk-all-0of8"]["created_at"], "2026-12-14T00:00:00Z")

    def test_cv_assets_same_semantics(self):
        A = lambda n, t, **k: {"name": n, "created_at": t, "id": 1, "state": "uploaded", **k}
        got = collect.pick_cv_assets(
            [
                A("cues-commonvoice-cv26-0of8-m2.r11.jsonl", "2026-12-14T00:00:00Z"),
                A("cues-commonvoice-cv26-0of8-m2.r12.jsonl", "2026-12-14T06:00:00Z"),
                A("cues-commonvoice-cv26-0of8-m2.r13.jsonl", "2026-12-16T00:00:00Z"),  # after until
                A("cues-commonvoice-cv26-0of8-m2.r11.summary.txt", "2026-12-14T00:00:00Z"),
                A("cues-commonvoice-cv26-1of8.r5.jsonl", "2026-12-01T00:00:00Z"),  # before since
                A("cues-commonvoice-smoke-0of1.r6.jsonl", "2026-12-14T00:00:00Z"),
                A("cues-commonvoice-cv26-2of8.r7.jsonl", "2026-12-14T00:00:00Z", state="starter"),
            ],
            "2026-12-12T05:00:00Z",
            "2026-12-15T00:00:00Z",
        )
        self.assertEqual(sorted(got), ["cues-commonvoice-cv26-0of8-m2"])
        self.assertEqual(got["cues-commonvoice-cv26-0of8-m2"]["name"], "cues-commonvoice-cv26-0of8-m2.r12.jsonl")


class Hum(unittest.TestCase):
    ROW = {
        "kind": "speaker",
        "speaker": "abc",
        "status": "ok",
        "cues": {"f0g_hum_frac": 0.1, "hum_found_frac": 0, "hum_level_db": None, "hum_mains_hz": 50, "scale": 1.0, "f0_median_hz": 110},
        "dsp": {"hum": {"x": 1}, "f0": {"hum_frac": 0.2, "median_hz": 1}, "f0_variants": {"all_raw": {"hum_frac": 0, "n": 3}, "gated_clean": {"hum_frac": 0}}},
        "list": [{"hum_frac": 1, "keep": 2}],
        "human": 1,
    }

    def test_strip(self):
        s = merge.strip_hum(self.ROW)
        self.assertEqual(s["cues"], {"scale": 1.0, "f0_median_hz": 110})
        self.assertEqual(s["dsp"], {"f0": {"median_hz": 1}, "f0_variants": {"all_raw": {"n": 3}, "gated_clean": {}}})
        self.assertEqual(s["list"], [{"keep": 2}])
        self.assertEqual(s["human"], 1)  # `human` is not a hum key
        self.assertIn("hum_frac", self.ROW["dsp"]["f0"])  # input untouched

    def run_merge(self, corpus):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(f"{d}/in")
            utt = {"kind": "utterance", "speaker": "abc", "status": "ok", "version": {"v": 1}, "quality": {"duration_s": 3.6}, "utt": "common_voice_en_1"}
            spk = dict(self.ROW, version={"v": 1}, n_utterances_ok=1, quality={"duration_s": 3.6})
            open(f"{d}/in/s.jsonl", "w").write(json.dumps(utt) + "\n" + json.dumps(spk) + "\n")
            subprocess.run([sys.executable, "-I", f"{HERE}/merge.py", corpus, f"{d}/in", f"{d}/out", "v9"], check=True, capture_output=True)
            return sorted(os.listdir(f"{d}/out")), {f: open(f"{d}/out/{f}", "rb").read() for f in os.listdir(f"{d}/out") if f.endswith(".jsonl")}

    def test_merge_commonvoice_public_file(self):
        names, files = self.run_merge("commonvoice")
        self.assertIn("commonvoice.speakers.v9.public.jsonl", names)
        self.assertIn(b"hum_mains_hz", files["commonvoice.speakers.v9.jsonl"])
        self.assertNotIn(b"hum", files["commonvoice.speakers.v9.public.jsonl"].replace(b"human", b""))

    def test_merge_other_corpus_unchanged(self):
        names, _ = self.run_merge("vctk")
        self.assertEqual(names, ["vctk.speakers.v9.jsonl", "vctk.stats.v9.json", "vctk.utterances.v9.jsonl.gz"])


if __name__ == "__main__":
    unittest.main()
