"""CPPS: crate vs Praat (parselmouth) on LibriSpeech dev-clean utterances. Args: DIR_OF_FLAC MAXFILES PER_SPEAKER"""

import sys, glob, os, subprocess, numpy as np, soundfile as sf, parselmouth, time, json
from parselmouth.praat import call

root = sys.argv[1]
per = int(sys.argv[2])
cap = float(sys.argv[3])
out = sys.argv[4] if len(sys.argv) > 4 else "val_cpps.json"
cli = "/tmp/vl-weight/crates/dsp/target/release/examples/cpps_cli"
rows = []
spk = sorted(glob.glob(root + "/*"))
for sp in spk:
    files = sorted(glob.glob(sp + "/*/*.flac"))
    step = max(1, len(files) // per)
    for f in files[::step][:per]:
        x, fs = sf.read(f)
        x = x[: int(cap * fs)].astype("float32")
        tmp = "/tmp/claude-0/s/910273453402/scratchpad/v.f32"
        x.tofile(tmp)
        s = parselmouth.Sound(x.astype(float), fs)
        pc = call(s, "To PowerCepstrogram", 60, 0.002, 5000, 50)
        r = {"file": os.path.basename(f), "dur": len(x) / fs}
        for fit, name in (
            ("robust", "Robust"),
            ("slow", "Robust slow"),
            ("ls", "Least squares"),
        ):
            pr = call(
                pc,
                "Get CPPS",
                "yes",
                0.02,
                0.0005,
                60,
                330,
                0.05,
                "Parabolic",
                0.001,
                0.05,
                "Exponential decay",
                name,
            )
            mine = float(subprocess.check_output([cli, tmp, str(fs), fit]).decode())
            r[fit] = (pr, mine)
        rows.append(r)
        print(
            r["file"],
            {
                k: (round(v[0], 3), round(v[1], 3))
                for k, v in r.items()
                if k in ("robust", "slow", "ls")
            },
            flush=True,
        )
for fit in ("robust", "slow", "ls"):
    d = np.array([r[fit][1] - r[fit][0] for r in rows])
    print(
        fit,
        "n",
        len(d),
        "median diff %.3f  mean %.3f  median|diff| %.3f  max|diff| %.3f  r=%.4f"
        % (
            np.median(d),
            d.mean(),
            np.median(abs(d)),
            abs(d).max(),
            np.corrcoef([r[fit][0] for r in rows], [r[fit][1] for r in rows])[0, 1],
        ),
    )
json.dump(rows, open(out, "w"))
