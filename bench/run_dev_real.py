"""Stage 1b: vowel norms for the real-voice domain, fitted per method on the real DEV speakers only (M0 spike speakers: VCTK 12+28,
LibriSpeech test-clean 32) with the tuned synthetic parameters (c_ref, kappa_v mapped to ARPA vowels, tau).  Writes dev_real_norms.json.
python3 run_dev_real.py real_dev.pkl dev_tuned.json OUT.json"""
import json, sys
import numpy as np
import methods as M, pipeline as P, real_data as R

dev_pkl, tuned_p, outp = sys.argv[1:4]
tn = json.load(open(tuned_p))
bys, meta = R.load(dev_pkl)
keys = sorted(bys)
units = [M.Unit([t for t in bys[k] if t["var"] == "orig"], R.RIDX) for k in keys]
spk = [k[1] for k in keys]
kap = R.kappa_real(tn["kappa"], tn["vowels"])
meths = P.make_methods(dict(cref=tn["cref"], kappa=kap, tau=tn["tau"]))
out = dict(kappa=kap.tolist(), mu={})
mu0 = P.fit_norms(units, meths["fixed5000"], len(R.ARPA), spk_of=spk)
for name, fn in meths.items():
    out["mu"][name] = P.fit_norms(units, fn, len(R.ARPA), spk_of=spk, mu0=mu0).tolist()
    print("real norms", name, flush=True)
json.dump(out, open(outp, "w"), indent=1)
