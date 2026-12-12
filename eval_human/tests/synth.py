"""Synthetic stand-ins for the locked corpora (tests only): a miniature TIMIT-format folder with made-up speech-like audio,
MFA-style TextGrids and a tiny CMUdict. Nothing here is real speech or real TIMIT."""

import os
import sys

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "..", "crates", "align", "train"))

SR = 16000
# word -> (CMUdict phones, TIMIT-style phones with closures); times are made up
WORDS = {
    "she": ("sh iy", "sh iy"),
    "had": ("hh ae d", "hv ae dcl d"),
    "dark": ("d aa r k", "dcl d aa r kcl k"),
    "water": ("w ao t er", "w ao dx axr"),
    "suit": ("s uw t", "s ux tcl t"),
}
DUR = {
    "sh": 0.09,
    "iy": 0.10,
    "hv": 0.05,
    "ae": 0.12,
    "dcl": 0.04,
    "d": 0.02,
    "aa": 0.11,
    "r": 0.07,
    "kcl": 0.05,
    "k": 0.03,
    "w": 0.06,
    "ao": 0.12,
    "dx": 0.03,
    "axr": 0.08,
    "s": 0.1,
    "ux": 0.1,
    "tcl": 0.04,
    "t": 0.03,
}


def write_cmudict(path):
    with open(path, "w") as f:
        for w, (c, _) in WORDS.items():
            f.write("%s %s\n" % (w, " ".join(p.upper() for p in c.split())))
        f.write("water(2) W AO D ER\n")


def make_timit(
    root, speakers=("dr1-fabc0", "dr2-mxyz0"), sents=("sa1", "sx12"), seed=0
):
    """Writes <root>/<spk>/<sent>.{phn,wrd,wav,txt}; returns the list of (spk, sent)."""
    rng = np.random.default_rng(seed)
    out = []
    for spk in speakers:
        os.makedirs(f"{root}/{spk}", exist_ok=True)
        for si, sent in enumerate(sents):
            words = list(WORDS)[si:] + list(WORDS)[:si]
            t = 0.1
            ph, wr = [(0, int(0.1 * SR), "h#")], []
            x = [np.zeros(int(0.1 * SR))]
            for w in words[:4]:
                w0 = t
                for p in WORDS[w][1].split():
                    d = DUR[p] * rng.uniform(0.8, 1.2)
                    n = int(d * SR)
                    a = int(round(t * SR))
                    ph.append((a, a + n, p))
                    tt = np.arange(n) / SR
                    if p in ("iy", "ae", "aa", "ao", "ux", "axr", "er", "w", "r"):
                        f0 = 120 if spk[4] == "m" else 210
                        x.append(
                            sum(
                                np.sin(2 * np.pi * f0 * k * tt) / k
                                for k in range(1, 12)
                            )
                            * 0.2
                        )
                    elif p in ("sh", "s", "hv"):
                        x.append(rng.standard_normal(n) * 0.08)
                    else:
                        x.append(np.zeros(n) + 1e-4)
                    t = (a + n) / SR
                wr.append((int(round(w0 * SR)), int(round(t * SR)), w))
            a = int(round(t * SR))
            ph.append((a, a + int(0.1 * SR), "h#"))
            x.append(np.zeros(int(0.1 * SR)))
            audio = np.concatenate(x)
            open(f"{root}/{spk}/{sent}.phn", "w").write(
                "".join("%d %d %s\n" % p for p in ph)
            )
            open(f"{root}/{spk}/{sent}.wrd", "w").write(
                "".join("%d %d %s\n" % p for p in wr)
            )
            open(f"{root}/{spk}/{sent}.txt", "w").write(
                "0 %d %s\n" % (len(audio), " ".join(w for _, _, w in wr))
            )
            sf.write(
                f"{root}/{spk}/{sent}.wav",
                audio.astype(np.float32),
                SR,
                subtype="PCM_16",
            )
            out.append((spk, sent))
    return out


def write_textgrid(path, utt, shift=0.0):
    """MFA-style long TextGrid (tiers 'words' and 'phones') of an Utt, every time moved by `shift` s; gaps become empty intervals."""

    def tier(name, ivs):
        xmax = ivs[-1][1]
        s = [
            "    item [%d]:" % (1 if name == "words" else 2),
            '        class = "IntervalTier"',
            '        name = "%s"' % name,
            "        xmin = 0",
            "        xmax = %.6f" % xmax,
            "        intervals: size = %d" % len(ivs),
        ]
        for i, (a, b, x) in enumerate(ivs, 1):
            s += [
                "        intervals [%d]:" % i,
                "            xmin = %.6f" % a,
                "            xmax = %.6f" % b,
                '            text = "%s"' % x,
            ]
        return s

    w, p = [], []
    end = 0.0
    for wd in utt.words:
        for ph in wd.phones:
            p.append(
                (
                    ph.t0 + shift,
                    ph.t1 + shift,
                    ph.lab.upper() + "1"
                    if ph.lab in ("iy", "ae", "aa", "ao", "er", "uw")
                    else ph.lab.upper(),
                )
            )
        if wd.phones:
            w.append((wd.phones[0].t0 + shift, wd.phones[-1].t1 + shift, wd.text))

    def fill(ivs):
        out, t = [], 0.0
        for a, b, x in ivs:
            if a > t + 1e-9:
                out.append((t, a, ""))
            out.append((a, b, x))
            t = b
        return out

    w, p = fill(w), fill(p)
    lines = (
        [
            'File type = "ooTextFile"',
            'Object class = "TextGrid"',
            "",
            "xmin = 0",
            "xmax = %.6f" % p[-1][1],
            "tiers? <exists>",
            "size = 2",
            "item []:",
        ]
        + tier("words", w)
        + tier("phones", p)
    )
    open(path, "w").write("\n".join(lines) + "\n")


def make_hillenbrand(root, names=("m01iy", "m02ae", "w03er", "b04uw", "g05ah"), seed=1):
    """Writes <root>/{timedata.dat,vowdata.dat,wav/*.wav} of made-up /hVd/ tokens (vowel buzz between 0.15 and 0.45 s)."""
    rng = np.random.default_rng(seed)
    os.makedirs(f"{root}/wav", exist_ok=True)
    td, vd = ["File   Start    End   Center1  Center2"], []
    for n in names:
        f0 = {"m": 120, "w": 210, "b": 260, "g": 270}[n[0]]
        x = np.zeros(int(0.7 * SR))
        a, b = int(0.15 * SR), int(0.45 * SR)
        tt = np.arange(b - a) / SR
        x[a:b] = sum(np.sin(2 * np.pi * f0 * k * tt) / k for k in range(1, 12)) * 0.2
        x += rng.standard_normal(len(x)) * 1e-3
        sf.write(f"{root}/wav/{n}.wav", x.astype(np.float32), SR, subtype="PCM_16")
        td.append("%s %.1f %.1f 300.0 300.0" % (n, 1000 * a / SR, 1000 * b / SR))
        vd.append("%s 300 %d 500 1500 2500 3500" % (n, f0))
    open(f"{root}/timedata.dat", "w").write("\n".join(td) + "\n")
    open(f"{root}/vowdata.dat", "w").write("\n".join(vd) + "\n")
    return names


if __name__ == "__main__":
    # smoke data for the workflow: python3 synth.py DATA  (made-up speech-like audio in the layout of the locked corpora)
    d = sys.argv[1]
    make_timit(f"{d}/timit/timit")
    make_hillenbrand(f"{d}/hillenbrand/x")
    print("synthetic smoke corpora in", d)
