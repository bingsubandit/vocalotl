"""Phone mappings of the human-label evaluation (pre-registered, see PREREGISTRATION.md).

TIMIT-61 -> the aligner's 39 classes (crates/align/train/classes.json minus 'sil'), as decided in
docs/research/alignment-human-reference.md:
  closure + release merge into one stop (interval = closure start .. release end); a closure with no release stands for its stop;
  q is dropped; h#, pau, epi are silence (dropped, they leave a gap in the phone chain);
  ix->ih, ax and ax-h->ah, axr->er, ux->uw, hv->hh, nx->n, eng->ng, em->m, en->n, el->l;
  dx is kept as 'dx' and matches a t or a d of the hypothesis (resolved to the CMUdict slot where an oracle string needs it).
"""

TIMIT_VOWELS = {
    "iy": "iy",
    "ih": "ih",
    "eh": "eh",
    "ey": "ey",
    "ae": "ae",
    "aa": "aa",
    "aw": "aw",
    "ay": "ay",
    "ah": "ah",
    "ao": "ao",
    "oy": "oy",
    "ow": "ow",
    "uh": "uh",
    "uw": "uw",
    "ux": "uw",
    "er": "er",
    "ax": "ah",
    "ix": "ih",
    "axr": "er",
    "ax-h": "ah",
}
TIMIT_CONS = {
    c: c for c in "b d g p t k jh ch s sh z zh f th v dh m n ng l r w y hh".split()
}
TIMIT_CONS.update(
    {"hv": "hh", "em": "m", "en": "n", "eng": "ng", "nx": "n", "el": "l", "dx": "dx"}
)
TIMIT_MAP = {**TIMIT_VOWELS, **TIMIT_CONS}
CLOSURES = {"bcl": "b", "dcl": "d", "gcl": "g", "pcl": "p", "tcl": "t", "kcl": "k"}
# a closure merges with the release that follows it when the release is one of these
RELEASES = {
    "bcl": {"b"},
    "dcl": {"d", "jh"},
    "gcl": {"g"},
    "pcl": {"p"},
    "tcl": {"t", "ch"},
    "kcl": {"k"},
}
TIMIT_SIL = {"h#", "pau", "epi"}
TIMIT_DROP = {"q"}

# Hillenbrand file code -> class (readme: ah = "hod" /a/, aw = "hawed" /open o/, oa = "hoed", oo = "hood", ei = "hayed")
HB_VOWEL = {
    "ae": "ae",
    "ah": "aa",
    "aw": "ao",
    "eh": "eh",
    "er": "er",
    "ei": "ey",
    "ih": "ih",
    "iy": "iy",
    "oa": "ow",
    "oo": "uh",
    "uh": "ah",
    "uw": "uw",
}
HB_WORD = {
    "ae": "had",
    "ah": "hod",
    "aw": "hawed",
    "eh": "head",
    "er": "heard",
    "ei": "hayed",
    "ih": "hid",
    "iy": "heed",
    "oa": "hoed",
    "oo": "hood",
    "uh": "hud",
    "uw": "who'd",
}

VOWELS = set("aa ae ah ao aw ay eh er ey ih iy ow oy uh uw".split())
STOPS = set("b d g p t k ch jh".split())
FRICS = set("f v th dh s z sh zh hh".split())
NASALS = {"m", "n", "ng"}
APPROX = set("l r w y".split())


def category(lab):
    """V vowel, S stop or affricate, F fricative, N nasal, L liquid or glide. 'dx' counts as a stop."""
    if lab in VOWELS:
        return "V"
    if lab in STOPS or lab == "dx":
        return "S"
    if lab in FRICS:
        return "F"
    if lab in NASALS:
        return "N"
    if lab in APPROX:
        return "L"
    raise KeyError(lab)


def compatible(ref, hyp):
    """Label match used by the edit distance: equal, or a reference flap dx against a hypothesis t or d."""
    return ref == hyp or (ref == "dx" and hyp in ("t", "d"))
