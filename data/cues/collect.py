#!/usr/bin/env python3
"""Downloads the JSONL artifacts of the successful extract-cues runs (workflow_dispatch, subset names given) into OUT/<corpus>/ with `gh api`.
Usage: collect.py OUT [--since 2026-12-12T05:00:00Z]. Artifact names are cues-<corpus>-<subset>-<k>of<n>[-tar]; smoke, test and -tar artifacts are skipped."""

import io, json, subprocess, sys, zipfile


def gh(*a):
    return subprocess.run(["gh", "api", *a], check=True, capture_output=True).stdout


def main():
    out = sys.argv[1]
    since = sys.argv[sys.argv.index("--since") + 1] if "--since" in sys.argv else ""
    page, seen = 1, {}
    while True:
        d = json.loads(gh(f"repos/bingsubandit/vocalotl/actions/artifacts?per_page=100&page={page}"))
        for a in d["artifacts"]:
            n = a["name"]
            if not n.startswith("cues-") or a["expired"] or n.endswith("-tar") or "smoke" in n or a["created_at"] < since:
                continue
            # newest artifact wins for a repeated name (re-runs)
            if n not in seen or a["created_at"] > seen[n]["created_at"]:
                seen[n] = a
        if len(d["artifacts"]) < 100:
            break
        page += 1
    for n, a in sorted(seen.items()):
        z = zipfile.ZipFile(io.BytesIO(gh(f"repos/bingsubandit/vocalotl/actions/artifacts/{a['id']}/zip")))
        corpus = n.split("-")[1]
        z.extractall(f"{out}/{corpus}/{n}")
    print(len(seen), "artifacts")


if __name__ == "__main__":
    main()
