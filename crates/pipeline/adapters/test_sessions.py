"""Tests of the per-session mode (sessions.py, commonvoice.py --sessions / --sessions-table) on synthetic clips: python3 -I test_sessions.py (run from this folder).
No network, no Common Voice data: clips are sine tones in mp3 under made-up client ids."""

import io, os, random, subprocess, sys, tarfile, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import commonvoice as cv
import sessions as S

sys.path.insert(0, os.path.join(HERE, "../../../bench/real"))
import cv_m3b_test as C  # the implementation used for the v3 draw

HEAD = "client_id\tpath\tsentence\tage\tgender\taccents\n"


def p(n):
    return f"common_voice_en_{n}.mp3"


def mp3(path, secs=0.3):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency=200:duration={secs}", path], check=True
    )


class Rule(unittest.TestCase):
    def test_gap_boundary_and_order(self):
        self.assertEqual(len(S.split_sessions([p(1), p(50001)])), 1)  # a gap of exactly 50,000 stays
        self.assertEqual(len(S.split_sessions([p(1), p(50002)])), 2)  # more than 50,000 starts a new session
        s = S.split_sessions([p(n) for n in (9, 3, 50003, 100004, 100005, 200006)])
        self.assertEqual([[n for n, _ in x] for x in s], [[3, 9, 50003], [100004, 100005], [200006]])
        self.assertEqual(S.split_sessions([p(1), p(1)]), [[(1, p(1))]])
        with self.assertRaises(SystemExit):
            S.split_sessions(["x.mp3"])

    def test_same_sessions_as_the_v3_draw(self):
        rng = random.Random(7)
        for _ in range(200):
            ns = [rng.choice([1, 10, 500, 49_999, 50_000, 50_001, 120_000]) + rng.randrange(0, 400_000) for _ in range(rng.randrange(0, 40))]
            ps = [p(n) for n in ns]
            self.assertEqual(S.split_sessions(ps), C.split_sessions(ps))
        self.assertEqual((S.GAP, S.TARGET), (C.GAP, C.MIN_CLIPS))


def info_of(cid, nums):
    return {"label": "female_feminine", "age": "", "accents": "", "clips": [{"path": p(n), "sentence": "HI"} for n in nums]}


class Plan(unittest.TestCase):
    def test_first_clips_per_session_in_clip_order(self):
        nums = list(range(1000, 1030)) + [900_000 + k for k in range(5)]
        rows = info_of("a", nums)
        rows["clips"].reverse()  # table order does not matter
        out = S.plan_sessions({"a": rows}, {cv.sid("a"): None}, "ds-x", set(), 0, 1, cv.sid, take=20)
        self.assertEqual([(k, n) for _, _, k, n, _ in out], [(0, 30), (1, 5)])
        self.assertEqual([r["path"] for r in out[0][4]], [p(n) for n in range(1000, 1020)])
        self.assertEqual(len(out[1][4]), 5)

    def test_listed_speakers_shard_and_subset(self):
        info = {c: info_of(c, range(1, 4)) for c in "abcd"}
        ids = {c: cv.sid(c) for c in "abcd"}
        wanted = {ids["a"]: None, ids["b"]: "x1", ids["c"]: "other"}
        seen = set()
        got = S.plan_sessions(info, wanted, "common-x1", seen, 0, 1, cv.sid)
        self.assertEqual(sorted(s for s, *_ in got), sorted([ids["a"], ids["b"]]))  # c is for another subset, d is not listed
        self.assertEqual(seen, {ids["a"], ids["b"]})
        self.assertEqual(S.plan_sessions(info, wanted, "common-x1", seen, 0, 1, cv.sid), [])  # taken once
        shards = [S.plan_sessions(info, wanted, "common-x1", set(), k, 2, cv.sid) for k in range(2)]
        self.assertEqual(sorted(s for sh in shards for s, *_ in sh), sorted([ids["a"], ids["b"]]))

    def test_list_file(self):
        f = tempfile.mktemp()
        open(f, "w").write("# c\n0123456789abcdef\tamerica-1\nfedcba9876543210\n\n")
        self.assertEqual(S.read_speaker_list(f), {"0123456789abcdef": "america-1", "fedcba9876543210": None})
        open(f, "w").write("not-a-hash\n")
        with self.assertRaises(SystemExit):
            S.read_speaker_list(f)


class Adapter(unittest.TestCase):
    def make_root(self):
        d = tempfile.mkdtemp()
        os.makedirs(f"{d}/clips")
        rows = ""
        plan = {"listed": [*range(100, 125), *range(400_000, 400_003)], "other": list(range(1, 15))}
        for cid, nums in plan.items():
            for n in nums:
                mp3(f"{d}/clips/{p(n)}")
                rows += f"{cid}\t{p(n)}\tHELLO\t20s\tfemale_feminine\tus\n"
        open(f"{d}/validated.tsv", "w").write(HEAD + rows)
        open(f"{d}/clip_durations.tsv", "w").write("clip\tduration[ms]\n" + "".join(f"{p(n)}\t300\n" for v in plan.values() for n in v))
        return d

    def test_sessions_mode_manifest(self):
        d = self.make_root()
        lst = tempfile.mktemp()
        open(lst, "w").write(f"{cv.sid('listed')}\n")
        out = tempfile.mkdtemp()
        subprocess.run(
            [sys.executable, "-I", os.path.join(HERE, "commonvoice.py"), "--subset", "cv", "--root", d, "--work", out, "--sessions", "--speaker-list", lst],
            check=True,
        )
        lines = [l.split("\t") for l in open(f"{out}/manifest.tsv").read().splitlines()]
        by = {}
        for f in lines:
            by.setdefault(f[5].split("session=")[1].split(";")[0], []).append(f)
        self.assertEqual({k: len(v) for k, v in by.items()}, {"0": 20, "1": 3})  # 12 + 8 spare of 25; the whole second session of 3
        self.assertEqual({f[1] for f in lines}, {cv.sid("listed")})  # the unlisted speaker is absent, ids are hashed
        self.assertTrue(all("session_clips=25" in f[5] for f in by["0"]) and all("session_clips=3" in f[5] for f in by["1"]))
        self.assertEqual(sorted(f[2] for f in by["0"]), sorted(os.path.splitext(p(n))[0] for n in range(100, 120)))
        self.assertNotIn("client_id", "".join("\t".join(f) for f in lines))
        self.assertNotIn("age=", lines[0][5])  # minimal meta

    def test_needs_speaker_list(self):
        r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "commonvoice.py"), "--subset", "cv", "--root", "/nonexistent", "--work", tempfile.mkdtemp(), "--sessions"])
        self.assertNotEqual(r.returncode, 0)

    def test_session_table_from_archive_tables_only(self):
        tsv = HEAD
        for cid, lab, nums in [("a", "female_feminine", [1, 2, 60_000, 60_001]), ("b", "male_masculine", [5]), ("c", "non-binary", [1, 2])]:
            tsv += "".join(f"{cid}\t{p(n)}\tHI\t20s\t{lab}\t\n" for n in nums)
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tf:
            for name, b in [("train.tsv", tsv.encode())]:
                ti = tarfile.TarInfo(name)
                ti.size = len(b)
                tf.addfile(ti, io.BytesIO(b))
            ti = tarfile.TarInfo("x/clips/" + p(1))
            ti.size = 4
            tf.addfile(ti, io.BytesIO(b"junk"))
        cv.open_archive = lambda ds, args: io.BytesIO(buf.getvalue())
        out = io.StringIO()
        cv.session_table("slug-x", None, out)
        rows = sorted(l.split("\t") for l in out.getvalue().splitlines())
        want = sorted([[cv.sid("a"), "slug-x", "F", "0", "2"], [cv.sid("a"), "slug-x", "F", "1", "2"], [cv.sid("b"), "slug-x", "M", "0", "1"]])
        self.assertEqual(rows, want)  # label O is not tabled; no clip path or client id


if __name__ == "__main__":
    unittest.main()
