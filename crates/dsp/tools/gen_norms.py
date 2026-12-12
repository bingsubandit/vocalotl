"""Write data/arpa_norms_m1v2.json: the vowel norms of the M1 v2 estimator for real voices.

usage: python3 tools/gen_norms.py BENCH_DIR OUT.json
Source: BENCH_DIR/m1v2_frozen_params.json, entry mu_real["all|m0avg"] (log Hz, rows in the order of
real_data.ARPA, columns F1 F2 F3), fitted by bench/m1v2_freeze_params.py on the real DEV speakers only
(72 speakers of the bench-real dev artifact, run 48898000873; mean dev log s = 0). Test speakers are never used.
"""
import sys, json, hashlib
import numpy as np

bench, out = sys.argv[1], sys.argv[2]
raw = open(f"{bench}/m1v2_frozen_params.json", "rb").read()
P = json.loads(raw)
ARPA = ["AA", "AE", "AH", "AO", "EH", "ER", "IH", "IY", "UH", "UW"]  # bench/real_data.py ARPA
mu = np.array(P["mu_real"]["all|m0avg"])
assert mu.shape == (10, 3)
doc = dict(
    provenance=(
        "ARPA vowel norms (Hz) of the M1 v2 estimator for real voices: bench/m1v2_frozen_params.json "
        "mu_real['all|m0avg'] (bench commit e713b62, sha256 of the params file in params_sha256); fitted on the "
        "real DEV speakers only (bench-real run 48898000873, 72 speakers, mean dev log s = 0); no test speaker"
    ),
    params_sha256=hashlib.sha256(raw).hexdigest(),
    bench_commit="e713b62",
    source_key="mu_real[all|m0avg]",
    unit="Hz of the dev-average speaker (s = 1); exp of the log-Hz values in the params file",
    hz={v: [float(np.exp(x)) for x in row] for v, row in zip(ARPA, mu)},
)
json.dump(doc, open(out, "w"), indent=1)
print(doc["params_sha256"])
