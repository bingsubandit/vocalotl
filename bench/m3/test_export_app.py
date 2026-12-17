"""The committed app model file equals a fresh export and holds aggregates only. Run: python3 -I bench/m3/test_export_app.py"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import export_app  # noqa: E402

fresh = export_app.build()
committed = json.load(open(export_app.CANON))
assert fresh == committed, "bench/m3/m3_model.json is stale: run python3 -I bench/m3/export_app.py"
keys = set(committed)
assert not keys & {"boots", "pooled", "delta", "speakers", "rows"}
assert os.path.getsize(export_app.CANON) < 20000
print("ok", os.path.getsize(export_app.CANON), "bytes")
