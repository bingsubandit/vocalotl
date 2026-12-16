#!/usr/bin/env python3
"""Test 4 resynthesis tool (bench/PREREGISTRATION_M3_DRAFT.md section 6, test 4; lead decision 7). README.md has the method and its limits.
Praat (parselmouth) `Change gender`: PSOLA pitch change plus a formant shift ratio, in one call, so every variant goes through the same path.

  resynth.py make --manifest BASE.tsv --cues BASE.speakers.jsonl --reference reference.json --out-dir D --out-manifest V.tsv --out-plan plan.json
      BASE.tsv: the vocalotl-cues manifest of the base voices (corpus, speaker, utt, wav, transcript, meta with sex=F|M);
      BASE.speakers.jsonl: vocalotl-cues output (`--scale-method 2`) on the same manifest (the base voice's ln s is needed for absolute formant targets).
      Writes D/<variant>/<speaker>_<utt>.wav, a manifest V.tsv of the variants (speaker id `<speaker>~<variant>`), and plan.json (targets).
  resynth.py verify --plan plan.json --base BASE.speakers.jsonl --variants VAR.speakers.jsonl --out report.json
      measures nothing itself: reads the vocalotl-cues speaker lines of base and variants and checks F0 targets (1 semitone) and ln s directions.

Variants: control (no change, same path); hc_f0, hc_ff, hc_both (Hillenbrand & Clark 2009 analogue: shift toward the other sex by the dev difference
of the sex means; direction check only); gb_116 ... gb_207 (Gelfer & Bennett 2013: median F0 set to the value, formants unchanged);
ss_{f0,ff,full}_{0,50,100} (Skuk & Schweinberger 2014 analogue, three levels, Table B of the supplement for F0).
No model scores anything here. Base voices: development speakers only (the caller's duty; the tool never reads a split or a label file)."""

import argparse, collections, json, math, os, sys

import numpy as np

GB_TARGETS = [116, 145, 155, 165, 207]
SS_LEVELS = [0, 50, 100]
SS_F0_HZ = {0: 94.0, 50: 149.0, 100: 203.0}  # Table B of the supplement (doi 10.23641/asha.6170438), Full morph, pair 1 (/aba/)
SS_FF_F0_HZ = 140.0  # Table B: F0 of the formant-only morphs
F0_TOL_ST = 1.0


def st(a, b):
    return 12 * math.log2(a / b)


# ---- Praat ----------------------------------------------------------------------------------------------------------------------------
def f0_frames(snd, floor=60.0, ceil=600.0):
    p = snd.to_pitch_ac(time_step=0.01, pitch_floor=floor, pitch_ceiling=ceil)
    f = p.selected_array["frequency"]
    return f[f > 0]


def speaker_f0_range(sounds):
    """Pooled median and the pitch range of the speaker (de Looze and Hirst 2008: 0.75 q1 to 2.5 q3), from a first wide pass."""
    f = np.concatenate([f0_frames(s) for s in sounds])
    q1, q3 = np.percentile(f, [25, 75])
    return float(np.median(f)), float(np.clip(0.75 * q1, 50, 400)), float(np.clip(2.5 * q3, 200, 900))


def change(snd, formant_ratio, f0_factor, floor, ceil):
    """Praat `Change gender` (formant shift ratio, new pitch median, pitch range factor 1, duration factor 1). f0_factor 1 keeps the pitch.
    The new median is the file's own median times f0_factor, so the speaker-level shift is the same factor in every file."""
    from parselmouth.praat import call

    new_med = 0.0
    if f0_factor != 1.0:
        new_med = float(np.median(f0_frames(snd, floor, ceil))) * f0_factor
    out = call(snd, "Change gender", floor, ceil, float(formant_ratio), new_med, 1.0, 1.0)
    peak_in, peak_out = np.abs(snd.values).max(), np.abs(out.values).max()
    if peak_out > 0:
        out.values = out.values * (peak_in / peak_out)  # same peak as the base file
    return out


# ---- recipes --------------------------------------------------------------------------------------------------------------------------
def recipes(sex, f0_hz, ln_s, ref):
    """{variant: (f0_target_hz or None, formant_ratio)} for one base voice: sex F|M, its pooled median F0 (Hz) and ln s (pipeline)."""
    other = "M" if sex == "F" else "F"
    d_st = ref["f0_st_re100"][other] - ref["f0_st_re100"][sex]
    d_lns = ref["ln_s"][other] - ref["ln_s"][sex]
    hc_f0 = f0_hz * 2 ** (d_st / 12)
    hc_r = math.exp(d_lns)
    rc = {"control": (None, 1.0), "hc_f0": (hc_f0, 1.0), "hc_ff": (None, hc_r), "hc_both": (hc_f0, hc_r)}
    for t in GB_TARGETS:
        rc[f"gb_{t}"] = (float(t), 1.0)
    lns = lambda lvl: ref["ln_s"]["M"] + lvl / 100 * (ref["ln_s"]["F"] - ref["ln_s"]["M"])
    mid = lns(50)
    for lvl in SS_LEVELS:
        rc[f"ss_f0_{lvl}"] = (SS_F0_HZ[lvl], math.exp(mid - ln_s))  # F0 morph: formants at the 50% (androgynous) level
        rc[f"ss_ff_{lvl}"] = (SS_FF_F0_HZ, math.exp(lns(lvl) - ln_s))  # formant morph: F0 held at 140 Hz
        rc[f"ss_full_{lvl}"] = (SS_F0_HZ[lvl], math.exp(lns(lvl) - ln_s))
    return rc


def read_manifest(path):
    rows = []
    for l in open(path, encoding="utf-8"):
        f = l.rstrip("\n").split("\t")
        meta = dict(kv.split("=", 1) for kv in (f[5] if len(f) > 5 else "").split(";") if "=" in kv)
        rows.append({"corpus": f[0], "speaker": f[1], "utt": f[2], "wav": f[3], "text": f[4], "meta": meta})
    return rows


def speaker_cues(path):
    out = {}
    for l in open(path):
        d = json.loads(l)
        if d.get("kind") == "speaker" and d.get("status") == "ok":
            out[d["speaker"]] = d["cues"]
    return out


def make(a):
    import parselmouth

    ref = json.load(open(a.reference))
    base = speaker_cues(a.cues)
    root = os.path.dirname(os.path.abspath(a.manifest))
    by = collections.defaultdict(list)
    for r in read_manifest(a.manifest):
        by[r["speaker"]].append(r)
    plan, lines = {}, []
    os.makedirs(a.out_dir, exist_ok=True)
    for spk, rows in sorted(by.items()):
        sex = rows[0]["meta"].get("sex")
        if sex not in ("F", "M") or spk not in base:
            print(f"skip {spk}: no sex label or no base cues")
            continue
        snds = [parselmouth.Sound(os.path.join(root, r["wav"])) for r in rows]
        med, floor, ceil = speaker_f0_range(snds)
        ln_s = math.log(base[spk]["scale"])
        rc = recipes(sex, med, ln_s, ref)
        plan[spk] = {"sex": sex, "praat_f0_median_hz": med, "floor": floor, "ceil": ceil, "base_ln_s": ln_s, "variants": {}}
        for name, (f0t, ratio) in rc.items():
            plan[spk]["variants"][name] = {"f0_target_hz": f0t, "formant_ratio": ratio}
            os.makedirs(os.path.join(a.out_dir, name), exist_ok=True)
            for r, snd in zip(rows, snds):
                out = change(snd, ratio, 1.0 if f0t is None else f0t / med, floor, ceil)
                rel = os.path.join(name, f"{spk}_{r['utt']}.wav")
                out.save(os.path.join(a.out_dir, rel), "WAV")
                lines.append(
                    "\t".join([r["corpus"], f"{spk}~{name}", r["utt"], os.path.relpath(os.path.join(a.out_dir, rel), os.path.dirname(os.path.abspath(a.out_manifest))), r["text"], f"sex={sex};variant={name};base={spk}"])
                    + "\n"
                )
    open(a.out_manifest, "w", encoding="utf-8").writelines(lines)
    json.dump(plan, open(a.out_plan, "w"), indent=1)
    print(f"{len(plan)} base voices, {len(lines)} files")


def verify(a):
    plan = json.load(open(a.plan))
    base, var = speaker_cues(a.base), speaker_cues(a.variants)
    rows = []
    for spk, p in plan.items():
        b = base[spk]
        for name, v in p["variants"].items():
            c = var.get(f"{spk}~{name}")
            if c is None:
                rows.append({"speaker": spk, "variant": name, "missing": True})
                continue
            f_meas = c["f0g_median_hz"]
            row = {
                "speaker": spk,
                "sex": p["sex"],
                "variant": name,
                "f0_base_hz": b["f0g_median_hz"],
                "f0_meas_hz": f_meas,
                "f0_change_st": st(f_meas, b["f0g_median_hz"]),
                "d_ln_s": math.log(c["scale"]) - math.log(b["scale"]),
                "ln_ratio": math.log(v["formant_ratio"]),
            }
            if v["f0_target_hz"] is not None:
                row["f0_target_hz"] = v["f0_target_hz"]
                row["f0_err_st"] = st(f_meas, v["f0_target_hz"])
            rows.append(row)
    ctrl = {r["speaker"]: r for r in rows if r["variant"] == "control" and not r.get("missing")}
    summ = {}
    for name in sorted({r["variant"] for r in rows}):
        rs = [r for r in rows if r["variant"] == name and not r.get("missing")]
        s = {"n": len(rs), "missing": sum(1 for r in rows if r["variant"] == name and r.get("missing"))}
        if rs and "f0_err_st" in rs[0]:
            e = np.array([r["f0_err_st"] for r in rs])
            s["f0_err_st_median"], s["f0_err_st_max_abs"] = float(np.median(e)), float(np.abs(e).max())
            s["f0_within_1st"] = int((np.abs(e) <= F0_TOL_ST).sum())
        if rs:
            s["f0_change_st_median"] = float(np.median([r["f0_change_st"] for r in rs]))
            d = np.array([r["d_ln_s"] - ctrl.get(r["speaker"], {"d_ln_s": 0.0})["d_ln_s"] for r in rs])  # relative to the control path
            s["d_ln_s_vs_control_median"] = float(np.median(d))
            lr = np.array([r["ln_ratio"] for r in rs])
            s["ln_ratio_median"] = float(np.median(lr))
            moved = np.abs(lr) > 0.02  # ratios under 2% (a base voice already at the target) carry no direction
            if moved.any():
                s["d_ln_s_right_direction"] = int((np.sign(d[moved]) == np.sign(lr[moved])).sum())
                s["d_ln_s_over_ln_ratio_median"] = float(np.median(d[moved] / lr[moved]))
        summ[name] = s
    # levels of the S&S analogue must be ordered: F0 (f0 and full) and ln s (ff and full) rise from level 0 to 50 to 100
    for kind, key in (("f0", "f0_meas_hz"), ("ff", "d_ln_s"), ("full", "f0_meas_hz"), ("full", "d_ln_s")):
        ok = tot = 0
        for spk in plan:
            v = [next((r for r in rows if r["speaker"] == spk and r["variant"] == f"ss_{kind}_{l}" and not r.get("missing")), None) for l in SS_LEVELS]
            if all(v):
                tot += 1
                ok += int(v[0][key] < v[1][key] < v[2][key])
        if tot and not (kind == "f0" and key == "d_ln_s"):
            summ.setdefault("ss_level_order", {})[f"{kind}:{key}"] = f"{ok}/{tot} speakers increasing"
    json.dump({"tolerance_st": F0_TOL_ST, "summary": summ, "rows": rows}, open(a.out, "w"), indent=1)
    for name, s in summ.items():
        print(name, json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items()}))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    for k in ("manifest", "cues", "reference", "out-dir", "out-manifest", "out-plan"):
        m.add_argument("--" + k, required=True)
    v = sub.add_parser("verify")
    for k in ("plan", "base", "variants", "out"):
        v.add_argument("--" + k, required=True)
    a = ap.parse_args()
    {"make": make, "verify": verify}[a.cmd](a)


if __name__ == "__main__":
    main()
