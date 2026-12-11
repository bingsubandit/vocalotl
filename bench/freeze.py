"""Writes bench/FROZEN.json: sha256 of the generator, truth code, feature code, metric script and the design manifest.
Run before generating; commit.  Verify later with `python3 bench/freeze.py --check`."""
import hashlib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ["vtlgen/gen.py", "vtlgen/truth.py", "vtlgen/truth_tds.py", "vtlgen/shard.py", "vtlgen/make_manifest.py", "features.py", "metrics.py", "vtlgen/manifest.json"]
cur = {f: hashlib.sha256(open(os.path.join(HERE, f), "rb").read()).hexdigest() for f in FILES}
mf = json.load(open(os.path.join(HERE, "vtlgen/manifest.json")))
cur["manifest_canonical_sha256"] = hashlib.sha256(json.dumps(mf, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
p = os.path.join(HERE, "FROZEN.json")
if "--check" in sys.argv:
    old = json.load(open(p)); bad = [k for k in cur if old.get(k) != cur[k]]
    print("FROZEN OK" if not bad else f"CHANGED: {bad}"); sys.exit(1 if bad else 0)
json.dump(cur, open(p, "w"), indent=1); print(json.dumps(cur, indent=1))
