"""Tests for bench/m3/embed.py and data.load_embeddings. Run: python3 -I bench/m3/test_embed.py (or pytest bench/m3).
Synthetic data only; the model is replaced by a stub, so no torch and no download are needed."""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import wave

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import numpy as np  # noqa: E402

from m3 import data, embed  # noqa: E402
from m3.test_m3 import Env, make_tree  # noqa: E402


def test_selection_is_smallest_sha256_and_deterministic():
    utts = ["u%d" % i for i in range(50)]
    sel = embed.select_utts(utts, 20)
    want = sorted(utts, key=lambda u: hashlib.sha256(u.encode()).hexdigest())[:20]
    assert sel == want and len(sel) == 20
    assert embed.select_utts(list(reversed(utts)), 20) == sel  # independent of input order
    assert embed.select_utts(utts, 100) == sorted(utts, key=embed.utt_key)  # fewer than N: all
    assert embed.select_utts(utts + utts, 3) == sel[:3]  # duplicates collapse


def _manifest(root, speakers):
    """speakers: {(corpus, speaker): n utterances}; writes 1.2 s wavs, returns the manifest path."""
    os.makedirs(os.path.join(root, "wav"))
    lines = []
    for (c, s), n in speakers.items():
        for i in range(n):
            rel = "wav/%s_u%d.wav" % (s, i)
            w = wave.open(os.path.join(root, rel), "wb")
            w.setparams((1, 2, 16000, 0, "NONE", ""))
            w.writeframes((np.zeros(19200, dtype="<i2")).tobytes())
            w.close()
            lines.append("\t".join([c, s, "u%d" % i, rel, "a transcript that must not leak", "sex=F;age=teens"]))
    p = os.path.join(root, "manifest.tsv")
    open(p, "w").write("\n".join(lines) + "\n")
    return p


def test_run_schema_mean_and_privacy():
    root = tempfile.mkdtemp()
    try:
        m = _manifest(root, {("commonvoice", "000bb7d84e6aa46b"): 30, ("vctk", "s5"): 3})
        seen = []
        rng = np.random.default_rng(0)
        table = {}

        def stub(path):
            seen.append(os.path.basename(path))
            return table.setdefault(path, rng.standard_normal(embed.DIM) * (1 + len(table)))

        out = os.path.join(root, "o", "emb.jsonl")
        meta = embed.run(m, out, max_utts=20, embed=stub)
        recs = [json.loads(l) for l in open(out)]
        assert [r["speaker"] for r in recs] == ["000bb7d84e6aa46b", "s5"]
        assert set(recs[0]) == {"corpus", "speaker", "n_utts", "embedding"}  # nothing else: no audio, text, meta
        assert recs[0]["n_utts"] == 20 and recs[1]["n_utts"] == 3 and meta["utterances_embedded"] == 23
        assert all(len(r["embedding"]) == 192 for r in recs)
        raw = open(out).read()
        assert "transcript" not in raw and "teens" not in raw
        for x in recs[0]["embedding"]:
            assert round(x, 5) == x
        # the 20 chosen are the smallest sha256 of the utterance id, and the vector is the mean of the unit vectors
        chosen = embed.select_utts(["u%d" % i for i in range(30)], 20)
        files = ["000bb7d84e6aa46b_%s.wav" % u for u in chosen]
        assert sorted(seen[:20]) == sorted(files)
        v = np.stack([table[os.path.join(root, "wav", f)] for f in files])
        want = (v / np.linalg.norm(v, axis=1, keepdims=True)).mean(axis=0)
        assert np.allclose(recs[0]["embedding"], want, atol=6e-6)
        assert os.path.exists(out + ".meta.json") and "s5" not in open(out + ".meta.json").read() and "000bb7d8" not in open(out + ".meta.json").read()
    finally:
        shutil.rmtree(root)


def test_unreadable_utterance_is_replaced_by_the_next_in_hash_order():
    root = tempfile.mkdtemp()
    try:
        m = _manifest(root, {("vctk", "s5"): 6})
        first = embed.select_utts(["u%d" % i for i in range(6)], 0)[0]
        calls = []

        def stub(path):
            calls.append(path)
            return None if path.endswith("_%s.wav" % first) else np.ones(embed.DIM)

        out = os.path.join(root, "emb.jsonl")
        embed.run(m, out, max_utts=3, embed=stub)
        assert json.loads(open(out).readline())["n_utts"] == 3 and len(calls) == 4
    finally:
        shutil.rmtree(root)


def test_make_line_rejects_wrong_size():
    try:
        embed.make_line("vctk", "s5", 1, [0.0] * 191)
        raise AssertionError("accepted 191 values")
    except ValueError:
        pass


def test_load_embeddings_goes_through_the_guard():
    root = tempfile.mkdtemp()
    try:
        p = make_tree(root)
        ed = os.path.join(root, "emb")
        os.makedirs(ed)
        allk = {"librispeech": ["10", "11", "12", "13"], "vctk": ["p1", "p2"], "commonvoice": ["aa", "bb"]}  # cc has none
        for c, ids in allk.items():
            with open(os.path.join(ed, "%s.embeddings.vT.jsonl" % c), "w") as f:
                for s in ids:
                    f.write(embed.make_line(c, s, 20, np.full(192, 0.01)) + "\n")
        with Env(None):
            rows, missing = data.load_embeddings("vT", paths=p, emb_dir=ed)
            got = sorted((r["corpus"], r["speaker"]) for r in rows)
            # dev only: no test speaker (12, p2, bb), no excluded (13); cc is dev but has no embedding
            assert got == [("commonvoice", "aa"), ("librispeech", "10"), ("librispeech", "11"), ("vctk", "p1")], got
            assert missing == ["commonvoice/cc"]
            assert len(rows[0]["_embedding"]) == 192 and rows[0]["_n_emb_utts"] == 20 and "_blanks" in rows[0]
            for env in (None, "1"):  # locked: refused without the frozen path, before any embedding is read
                with Env(env):
                    try:
                        data.load_embeddings("vT", locked=True, paths=p, emb_dir=ed)
                        raise AssertionError("locked embeddings allowed")
                    except data.LockedDataError:
                        pass
        # wrong dimension
        with open(os.path.join(ed, "vctk.embeddings.vT.jsonl"), "w") as f:
            f.write(json.dumps({"corpus": "vctk", "speaker": "p1", "n_utts": 1, "embedding": [0.0] * 5}) + "\n")
        with Env(None):
            try:
                data.load_embeddings("vT", paths=p, emb_dir=ed)
                raise AssertionError("bad dimension accepted")
            except ValueError:
                pass
    finally:
        shutil.rmtree(root)


def test_external_adapter_manifests_are_accepted():
    """EARS, SAA and PTMV adapters write the same six-column manifest (corpus, speaker, utt, wav, transcript, meta) as the others."""
    d = tempfile.mkdtemp()
    try:
        rows = [("ears", "p001", "rainbow_01_regular"), ("ears", "p001", "rainbow_02_lowpitch"), ("saa", "a1b2c3", "u1"), ("ptmv", "0123456789abcdef", "sent01"), ("ptmv", "0123456789abcdef", "rainbow")]
        with open(os.path.join(d, "manifest.tsv"), "w", encoding="utf-8") as f:
            for c, s_, u in rows:
                w = os.path.join(d, "%s_%s_%s.wav" % (c, s_, u))
                with wave.open(w, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(16000)
                    wf.writeframes(b"\x01\x00" * 16000)
                f.write("\t".join([c, s_, u, os.path.basename(w), "text", "{}"]) + "\n")
        out = os.path.join(d, "o", "e.jsonl")
        meta = embed.run(os.path.join(d, "manifest.tsv"), out, 20, embed=lambda p: np.arange(1, 193, dtype="float64"))
        got = [json.loads(l) for l in open(out)]
        assert meta["speakers"] == 3 and sorted((g["corpus"], g["n_utts"]) for g in got) == [("ears", 2), ("ptmv", 2), ("saa", 1)]
    finally:
        shutil.rmtree(d)


def test_workflow_offers_external_corpora_and_keeps_ptmv_private():
    wf = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".github", "workflows", "extract-embeddings.yml"), encoding="utf-8").read()
    assert "options: [librispeech, vctk, commonvoice, ears, saa, ptmv]" in wf
    # PTMV: data token required, no public artifact, uploaded to the private release ext-ptmv
    assert "if: inputs.corpus == 'commonvoice' || inputs.corpus == 'ptmv'" in wf
    assert "if: inputs.corpus != 'commonvoice' && inputs.corpus != 'ptmv'" in wf
    assert "gh release upload ext-ptmv -R vocalotl/vocalotl-data" in wf
    assert "(inputs.corpus == 'commonvoice' || inputs.corpus == 'ptmv') && secrets.DATA_REPO_TOKEN || github.token" in wf
    assert wf.count("actions/upload-artifact") == 1


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("ok   ", name)
            except Exception:  # noqa: BLE001
                fails += 1
                import traceback

                print("FAIL ", name)
                traceback.print_exc()
    print("%d failed" % fails)
    sys.exit(1 if fails else 0)
