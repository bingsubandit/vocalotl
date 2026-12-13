"""Mock test of the Common Voice adapter (no network, no key): python3 -I test_commonvoice.py (run from this folder)."""

import os, subprocess, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commonvoice as cv

HEAD = "client_id\tpath\tsentence\tage\tgender\taccents\n"


def wav(path, secs):
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=200:duration={secs}",
            path,
        ],
        check=True,
    )


class T(unittest.TestCase):
    def test_select_and_emit(self):
        d = tempfile.mkdtemp()
        os.makedirs(f"{d}/clips")
        spk = [
            ("a", "female_feminine", 5),
            ("b", "male_masculine", 5),
            ("c", "male_masculine", 1),
            ("d", "non-binary", 5),
            ("e", "", 5),
            ("f", "do_not_wish_to_say", 5),
        ]
        rows, dur = [], ["clip\tduration[ms]\n"]
        for cid, lab, n in spk:
            for i in range(n):
                p = f"{cid}_{i}.wav"
                wav(f"{d}/clips/{p}", 13 if cid != "c" else 5)
                rows.append(f"{cid}\t{p}\tHELLO WORLD\t20s\t{lab}\tus\n")
                dur.append(f"{p}\t{13000 if cid != 'c' else 5000}\n")
        # g changes its label between clips: dropped
        for i, lab in enumerate(["female_feminine", "male_masculine"]):
            p = f"g_{i}.wav"
            wav(f"{d}/clips/{p}", 70)
            rows.append(f"g\t{p}\tHI\t30s\t{lab}\t\n")
            dur.append(f"{p}\t70000\n")
        open(f"{d}/validated.tsv", "w").write(HEAD + "".join(rows))
        open(f"{d}/clip_durations.tsv", "w").write("".join(dur))
        info, drop = cv.select_speakers(
            cv.read_tsv(open(f"{d}/validated.tsv", "rb").read()),
            cv.read_durations(open(f"{d}/clip_durations.tsv", "rb").read()),
        )
        self.assertEqual(
            sorted(i["label"] for i in info.values()),
            ["female_feminine", "male_masculine", "non-binary"],
        )
        self.assertEqual(
            drop, {"undeclared": 2, "label_changes": 1, "under_min_seconds": 1}
        )
        out = tempfile.mkdtemp()
        subprocess.run(
            [
                sys.executable,
                "-I",
                os.path.join(
                    os.path.dirname(os.path.abspath(__file__)), "commonvoice.py"
                ),
                "--subset",
                "cv",
                "--root",
                d,
                "--extra-root",
                d,
                "--work",
                out,
            ],
            check=True,
        )
        lines = open(f"{out}/manifest.tsv").read().splitlines()
        self.assertEqual(
            len(lines), 15
        )  # the second --root (same speakers) is deduplicated
        self.assertEqual(
            {l.split("\t")[5].split(";")[0] for l in lines}, {"sex=F", "sex=M", "sex=O"}
        )
        self.assertNotIn("client_id", "".join(lines))
        self.assertTrue(all(len(l.split("\t")[1]) == 16 for l in lines))

    def test_stream_archive_with_split_tables_and_late_duration_rule(self):
        import argparse, io, tarfile

        d = tempfile.mkdtemp()
        os.makedirs(f"{d}/clips")
        head = "client_id\tpath\tsentence\tage\tgender\taccents\n"
        tsv = {"train.tsv": head, "dev.tsv": head}
        for cid, lab, n, secs, f in [
            ("a", "female_feminine", 5, 13, "train.tsv"),
            ("b", "male_masculine", 2, 5, "dev.tsv"),
        ]:
            for i in range(n):
                p = f"{cid}_{i}.wav"
                wav(f"{d}/clips/{p}", secs)
                tsv[f] += f"{cid}\t{p}\tHI\t20s\t{lab}\t\n"
        arc = f"{d}/a.tar.gz"
        with tarfile.open(arc, "w:gz") as tf:
            for k, v in tsv.items():
                b = v.encode()
                ti = tarfile.TarInfo(k)
                ti.size = len(b)
                tf.addfile(ti, io.BytesIO(b))
            for p in sorted(os.listdir(f"{d}/clips")):
                tf.add(f"{d}/clips/{p}", f"clips/{p}")
        cv.open_archive = lambda ds, args: open(arc, "rb")
        out = tempfile.mkdtemp()
        man = cv.common.Manifest(out)
        args = argparse.Namespace(
            cap_clips=0,
            cap_min=15,
            cap_max=60,
            clip_budget=0,
            shard=0,
            shards=1,
            limit_speakers=0,
            min_seconds=60.0,
            work=out,
        )
        cv.stream_dataset("ds", args, man, set())
        man.close()
        self.assertEqual(cv.drop_short(out, 60.0), 1)  # b has 10 s
        lines = open(f"{out}/manifest.tsv").read().splitlines()
        self.assertEqual(len(lines), 5)
        self.assertIn("cv_split=train", lines[0])

    def test_plan_caps_clips_and_speakers_deterministically(self):
        import argparse

        info = {
            f"c{k}": {"clips": [{"path": f"x{k}_{j}.mp3"} for j in range(100)]}
            for k in range(10)
        }
        a = argparse.Namespace(
            cap_clips=0,
            cap_min=15,
            cap_max=60,
            clip_budget=300,
            shard=0,
            shards=1,
            limit_speakers=0,
        )
        p1 = cv.plan_speakers(info, set(), a)
        p2 = cv.plan_speakers(info, set(), a)
        self.assertEqual(
            [(s, [r["path"] for r in c]) for s, _, c in p1],
            [(s, [r["path"] for r in c]) for s, _, c in p2],
        )
        self.assertEqual(len(p1), 10)  # 300 // 10 = 30 clips each
        self.assertTrue(all(len(c) == 30 for _, _, c in p1))
        a.clip_budget = 0
        a.cap_clips = 20
        self.assertEqual({len(c) for _, _, c in cv.plan_speakers(info, set(), a)}, {20})
        a.cap_clips = 0
        a.clip_budget = 60  # cap_min 15 -> 4 speakers
        p3 = cv.plan_speakers(info, set(), a)
        self.assertEqual((len(p3), len(p3[0][2])), (4, 15))

    def test_release_stream_verifies_and_reassembles(self):
        import hashlib, stat

        store = tempfile.mkdtemp()
        data = os.urandom(5000)
        parts = [data[:2000], data[2000:4000], data[4000:]]
        sums = ""
        for k, b in enumerate(parts):
            open(f"{store}/x.part-{k:03d}", "wb").write(b)
            sums += f"{hashlib.sha256(b).hexdigest()}  x.part-{k:03d}\n"
        sums += f"{hashlib.sha256(data).hexdigest()}  ALL 5000\n"
        open(f"{store}/SHA256SUMS", "w").write(sums)
        bindir = tempfile.mkdtemp()
        fake = (
            "#!/bin/bash\n"
            'name=""; out=""; dir="."\n'
            'while [ $# -gt 0 ]; do case "$1" in -p) name="$2"; shift;; -O) out="$2"; shift;; -D) dir="$2"; shift;; esac; shift; done\n'
            f'if [ "$out" = "-" ]; then cat "{store}/$name"; else cp "{store}/$name" "$dir/$name"; fi\n'
        )
        open(f"{bindir}/gh", "w").write(fake)
        os.chmod(f"{bindir}/gh", 0o755)
        old = os.environ["PATH"]
        os.environ["PATH"] = bindir + ":" + old
        try:
            tmp = tempfile.mkdtemp()
            r = cv.ReleaseStream("o/r", "tag", tmp)
            self.assertEqual(r.read(), data)
            self.assertEqual(os.listdir(tmp), [])  # parts deleted after use
            open(f"{store}/x.part-001", "wb").write(b"corrupt")
            with self.assertRaises(SystemExit):
                cv.ReleaseStream("o/r", "tag", tempfile.mkdtemp()).read()
        finally:
            os.environ["PATH"] = old


if __name__ == "__main__":
    unittest.main()
