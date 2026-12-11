"""Adapters for real-voice feature pickles (bench/real/real_features.py)."""
import pickle
import numpy as np
import methods as M

ARPA = ["AA", "AE", "AH", "AO", "EH", "ER", "IH", "IY", "UH", "UW"]
RIDX = {v: i for i, v in enumerate(ARPA)}
# ARPA vowel -> nearest JD3 vowel(s) whose kappa_v is used (geometric mean when two)
KMAP = {"IY": ["i"], "IH": ["I"], "EH": ["E"], "AE": ["E", "a"], "AA": ["a"], "AO": ["O"], "UH": ["U"], "UW": ["u"], "AH": ["@"], "ER": ["@"]}


def kappa_real(kappa_syn, syn_vowels):
    k = dict(zip(syn_vowels, kappa_syn))
    return np.array([np.exp(np.mean([np.log(k[x]) for x in KMAP[v]])) for v in ARPA])


def load(path):
    d = pickle.load(open(path, "rb"))
    bys = {}
    for t in d["tokens"]:
        corp, spk, utt, ph, var, j = t["key"]
        bys.setdefault((corp, spk), []).append(dict(vowel=ph, f0=t["f0"], res=t["res"], utt=utt, var=var))
    return bys, d["meta"]
