"""Edit-distance matching of phone strings and the per-utterance comparison of a hypothesis against a reference.

Pre-registered rules (PREREGISTRATION.md):
 * Within each word the reference phones are aligned to the hypothesis phones by label edit distance (unit costs for substitution,
   insertion and deletion, 0 for compatible labels; a reference dx is compatible with t and d). Ties: diagonal, then deletion, then insertion.
 * A reference phone is matched when its label is compatible with the hypothesis phone it is aligned to. Words that are unscored
   (not in CMUdict, or MFA gave no phones) are left out of everything.
 * Internal boundary: two consecutive reference phones (also across a word boundary) that touch in time. It is scored when both are matched;
   the reference boundary is the common time, the hypothesis boundary the midpoint between the end of the first and the start of the second
   hypothesis phone (the two coincide when the hypothesis phones touch).
 * Edge: a phone edge next to a gap in the reference (silence, a dropped q, utterance start or end). It is scored when the phone is matched.
   Edges are reported separately from internal boundaries.
 * Old convention (crates/align/train/score.py): the start and the end of every matched phone, so a shared boundary counts twice.
 * Vowel slot (PRIMARY): the alignment is repeated with all vowels collapsed to one symbol; a reference vowel aligned to a hypothesis vowel is a slot
   even if the labels differ. Slot midpoint in = midpoint of the hypothesis vowel inside the reference vowel of the slot. Label agreement = share of slots with equal labels.
 * Vowel midpoint in (secondary, label-matched vowels only): the midpoint of the hypothesis vowel lies inside [start, end] of the matched reference vowel (inclusive).
 * Purity of a phone class: sum over matched hypothesis phones of the overlap with the reference phone, over the sum of their durations.
"""

from dataclasses import dataclass, field

import phones as PH

TOUCH = 1e-5  # s; two phones touch if the gap is below this


def _cost(r, h):
    return 0 if PH.compatible(r, h) else 1


def _table(ref, hyp):
    n, m = len(ref), len(hyp)
    d = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        d[i][0] = i
    for j in range(1, m + 1):
        d[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            d[i][j] = min(
                d[i - 1][j - 1] + _cost(ref[i - 1], hyp[j - 1]),
                d[i - 1][j] + 1,
                d[i][j - 1] + 1,
            )
    return d


def edit_cost(ref, hyp):
    return _table(ref, hyp)[len(ref)][len(hyp)]


def match(ref, hyp):
    """Matched index pairs [(i, j)] of two label lists (compatible labels on the optimal alignment)."""
    d = _table(ref, hyp)
    i, j, out = len(ref), len(hyp), []
    while i > 0 and j > 0:
        c = _cost(ref[i - 1], hyp[j - 1])
        if d[i][j] == d[i - 1][j - 1] + c:
            if c == 0:
                out.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif d[i][j] == d[i - 1][j] + 1:
            i -= 1
        else:
            j -= 1
    return out[::-1]


@dataclass
class Rec:
    id: str
    spk: str
    sex: str
    f0: float
    n_ref_int: int = 0  # reference internal boundaries between scored phones
    bd: list = field(
        default_factory=list
    )  # (class like 'V-S', |error| s) of the scored internal boundaries
    n_ref_edge: int = 0
    edges: list = field(default_factory=list)  # (class like 'gap-V', |error| s)
    old: list = field(
        default_factory=list
    )  # |error| s, start and end of every matched phone
    n_vow_ref: int = 0  # reference vowels
    vow: list = field(
        default_factory=list
    )  # (label, midpoint inside, overlap s, hypothesis duration s) of the matched vowels
    slot: list = field(
        default_factory=list
    )  # (same label, midpoint inside, overlap s, hypothesis duration s) of the slot-matched vowels
    n_s_ref: int = 0
    sph: list = field(
        default_factory=list
    )  # (overlap s, hypothesis duration s) of the matched /s/


def compare(ref, hyp):
    """Compare hypothesis utterance `hyp` with reference utterance `ref` (same word list). Returns a Rec."""
    if len(ref.words) != len(hyp.words):
        raise ValueError(
            "%s: %d reference words, %d hypothesis words"
            % (ref.id, len(ref.words), len(hyp.words))
        )
    rec = Rec(ref.id, ref.spk, ref.sex, ref.f0)
    flat = []  # (reference Ph, matched hypothesis Ph or None, word scored)
    for rw, hw in zip(ref.words, hyp.words):
        if not rw.scored or not hw.scored:
            for p in rw.phones:
                flat.append((p, None, False))
            continue
        pairs = dict(match([p.lab for p in rw.phones], [p.lab for p in hw.phones]))
        # vowel slots: the same alignment with every vowel collapsed to one symbol, so a reference vowel aligned to a hypothesis vowel
        # counts as a slot even when the labels differ (TIMIT ix -> ih against CMUdict AH0)
        col = lambda ps: ["V" if p.lab in PH.VOWELS else p.lab for p in ps]
        for i, j in match(col(rw.phones), col(hw.phones)):
            p, h = rw.phones[i], hw.phones[j]
            if p.lab in PH.VOWELS:
                mid = 0.5 * (h.t0 + h.t1)
                ov = max(0.0, min(h.t1, p.t1) - max(h.t0, p.t0))
                rec.slot.append(
                    (p.lab == h.lab, bool(p.t0 <= mid <= p.t1), ov, h.t1 - h.t0)
                )
        for i, p in enumerate(rw.phones):
            flat.append((p, hw.phones[pairs[i]] if i in pairs else None, True))
    for p, h, sc in flat:
        if not sc:
            continue
        if p.lab in PH.VOWELS:
            rec.n_vow_ref += 1
        if p.lab == "s":
            rec.n_s_ref += 1
        if h is None:
            continue
        rec.old += [abs(h.t0 - p.t0), abs(h.t1 - p.t1)]
        ov = max(0.0, min(h.t1, p.t1) - max(h.t0, p.t0))
        dur = h.t1 - h.t0
        if p.lab in PH.VOWELS:
            mid = 0.5 * (h.t0 + h.t1)
            rec.vow.append((p.lab, bool(p.t0 <= mid <= p.t1), ov, dur))
        if p.lab == "s":
            rec.sph.append((ov, dur))
    # boundaries and edges over the flat reference chain
    n = len(flat)
    cat = lambda p: PH.category(p.lab)
    for k in range(n):
        p, h, sc = flat[k]
        prev = flat[k - 1] if k > 0 else None
        nxt = flat[k + 1] if k + 1 < n else None
        # left edge of p: a gap before it
        if prev is None or p.t0 - prev[0].t1 > TOUCH:
            if sc:
                rec.n_ref_edge += 1
                if h is not None:
                    rec.edges.append(("gap-" + cat(p), abs(h.t0 - p.t0)))
        # right edge, or the internal boundary with the next phone
        if nxt is None or nxt[0].t0 - p.t1 > TOUCH:
            if sc:
                rec.n_ref_edge += 1
                if h is not None:
                    rec.edges.append((cat(p) + "-gap", abs(h.t1 - p.t1)))
        elif sc and nxt[2]:
            rec.n_ref_int += 1
            if h is not None and nxt[1] is not None:
                hb = 0.5 * (h.t1 + nxt[1].t0)
                rec.bd.append((cat(p) + "-" + cat(nxt[0]), abs(hb - p.t1)))
    return rec
