#!/usr/bin/env python3
"""Score the blinded listening audit: test-retest reliability, agreement with the corpus labels, proposed exclusions.

usage: score.py ITEMS.json RATINGS.json [RATINGS.json ...] [--out proposed.json]
ITEMS.json is data/validation/listening/items.v1.json; RATINGS.json the Export of the #/listen page (several sittings may be exported
separately; for an item rated in more than one file the latest rating wins). A rating is -3 (very masculine) to +3 (very feminine), 0 =
gender-neutral (the midpoint), or "unsure" (can't tell, noise) or "multi" (more than one voice).

Reported:
  - Test-retest ICC(2,1) (Shrout and Fleiss 1979: two-way random effects, absolute agreement, single rating) over the repeated items
    rated numerically twice. Two occasions of one rater are treated as k = 2 random "raters". The consistency form ICC(3,1) is printed beside it.
  - Agreement with the corpus labels on the control items (the unbiased sample, not cue-selected): per speaker the mean numeric rating,
    side of the midpoint against the label (F = positive), with a Wilson 95% interval, and the area under the ROC curve of rating against label.
  - Proposed exclusions (the pre-registered rule, docs/research/label-and-hum-plan.md Amendment 1, identical for every rated item): a speaker
    is proposed when every numeric rating of its item(s) is on the opposite side of the midpoint from the corpus label and the item was
    rated numerically twice if it was repeated (both ratings of a repeated item, the single rating otherwise), or when any rating is
    "multi" (more than one voice). "unsure" never excludes: a repeated item with one "unsure" and one opposite rating is not proposed
    (it has no second numeric rating). A rating of exactly 0 is on the midpoint, on neither side.
The lead reviews the proposal; nothing is applied here.
"""

import json, math, sys


def side(v):
    return (v > 0) - (v < 0)


def latest(rating_files):
    best = {}
    for f in rating_files:
        for r in json.load(open(f))["ratings"]:
            if r["item"] not in best or r["at"] >= best[r["item"]]["at"]:
                best[r["item"]] = r
    return best


def icc(pairs):
    """(ICC(2,1), ICC(3,1)) of n pairs (k = 2) from the two-way ANOVA mean squares; None for fewer than 3 pairs or no variance."""
    n, k = len(pairs), 2
    if n < 3:
        return None, None
    grand = sum(a + b for a, b in pairs) / (n * k)
    rows = [(a + b) / 2 for a, b in pairs]
    cols = [sum(p[j] for p in pairs) / n for j in range(k)]
    msr = k * sum((m - grand) ** 2 for m in rows) / (n - 1)
    msc = n * sum((m - grand) ** 2 for m in cols) / (k - 1)
    sse = sum(
        (pairs[i][j] - rows[i] - cols[j] + grand) ** 2
        for i in range(n)
        for j in range(k)
    )
    mse = sse / ((n - 1) * (k - 1))
    d2 = msr + (k - 1) * mse + k * (msc - mse) / n
    d3 = msr + (k - 1) * mse
    return (
        (msr - mse) / d2 if d2 > 0 else None,
        (msr - mse) / d3 if d3 > 0 else None,
    )


def wilson(x, n, z=1.959964):
    if not n:
        return [None, None]
    p = x / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 3), round(c + h, 3)]


def auc(pos, neg):
    """Mann-Whitney area under the ROC curve (ties 1/2): P(rating of an F speaker > rating of an M speaker)."""
    if not pos or not neg:
        return None
    s = sum((a > b) + 0.5 * (a == b) for a in pos for b in neg)
    return s / (len(pos) * len(neg))


def score(items, ratings):
    """items: the items.v1.json dict; ratings: {item id: rating dict}. Returns the report dict."""
    by_spk = {}
    for it in items["items"]:
        by_spk.setdefault(it["speaker"], []).append(it)
    spk_ratings = {}
    for spk, its in by_spk.items():
        rs = [ratings[i["id"]]["rating"] for i in its if i["id"] in ratings]
        if rs:
            spk_ratings[spk] = rs
    label = {i["speaker"]: i["label"] for i in items["items"]}
    group = {i["speaker"]: i["groups"] for i in items["items"]}

    pairs = []
    for spk, its in by_spk.items():
        if len(its) == 2:
            r = [ratings.get(i["id"], {}).get("rating") for i in its]
            if all(isinstance(x, (int, float)) for x in r):
                pairs.append((r[0], r[1]))
    i21, i31 = icc(pairs)
    n_rep = sum(1 for its in by_spk.values() if len(its) == 2)

    ctrl = {
        s: [r for r in rs if isinstance(r, (int, float))]
        for s, rs in spk_ratings.items()
        if "control" in group[s]
    }
    mean = {s: sum(v) / len(v) for s, v in ctrl.items() if v}
    n_ctrl = len(mean)
    agree = sum(1 for s, m in mean.items() if side(m) == (1 if label[s] == "F" else -1))
    opposite = sum(
        1 for s, m in mean.items() if side(m) == (-1 if label[s] == "F" else 1)
    )
    neutral = sum(1 for s, m in mean.items() if side(m) == 0)
    a = auc(
        [m for s, m in mean.items() if label[s] == "F"],
        [m for s, m in mean.items() if label[s] == "M"],
    )

    proposed = {}
    for spk, rs in spk_ratings.items():
        want = 1 if label[spk] == "F" else -1
        its = by_spk[spk]
        if any(r == "multi" for r in rs):
            proposed[spk] = {"why": "more than one voice", "ratings": rs}
            continue
        need = len(its)  # both ratings of a repeated item, the single one otherwise
        if len(rs) == need and all(
            isinstance(r, (int, float)) and side(r) == -want for r in rs
        ):
            proposed[spk] = {
                "why": "opposite side of the midpoint on "
                + ("both ratings" if need == 2 else "the single rating"),
                "ratings": rs,
            }
    return {
        "schema": "vocalotl-listening-score/1",
        "items_rated": len(ratings),
        "speakers_rated": len(spk_ratings),
        "unsure": sum(1 for r in ratings.values() if r["rating"] == "unsure"),
        "multi": sum(1 for r in ratings.values() if r["rating"] == "multi"),
        "test_retest": {
            "repeated_items": n_rep,
            "numeric_pairs": len(pairs),
            "icc_2_1": None if i21 is None else round(i21, 3),
            "icc_3_1": None if i31 is None else round(i31, 3),
        },
        "controls": {
            "n": n_ctrl,
            "agree": agree,
            "opposite": opposite,
            "neutral": neutral,
            "agreement": None if not n_ctrl else round(agree / n_ctrl, 3),
            "wilson95": wilson(agree, n_ctrl),
            "auc": None if a is None else round(a, 3),
        },
        "proposed_exclusions": {
            s: {"speaker": s, "label": label[s], "groups": group[s], **v}
            for s, v in sorted(proposed.items())
        },
    }


def main(argv):
    out = None
    if "--out" in argv:
        i = argv.index("--out")
        out = argv[i + 1]
        argv = argv[:i] + argv[i + 2 :]
    items = json.load(open(argv[0]))
    res = score(items, latest(argv[1:]))
    text = json.dumps(res, indent=1)
    if out:
        open(out, "w").write(text + "\n")
    print(text)


if __name__ == "__main__":
    main(sys.argv[1:])
