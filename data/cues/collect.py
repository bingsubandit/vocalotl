#!/usr/bin/env python3
"""Downloads the JSONL shards of the successful extract-cues runs (workflow_dispatch, subset names given) into OUT/<corpus>/<name>/.
Usage: collect.py OUT [--since 2026-12-12T05:00:00Z] [--until 9999] [--cv]
LibriSpeech and VCTK: Actions artifacts of the public repository (`gh api`, GH_TOKEN). Names cues-<corpus>-<subset>-<k>of<n>[-tar][-m2].
Common Voice (--cv): per-clip lines never go to an artifact; extract-cues.yml uploads them to the private release `cv-shards` of vocalotl/vocalotl-data as assets
cues-commonvoice-<subset>-<k>of<n>[-m2].r<run id>.jsonl (+ .summary.txt). They are read with GH_TOKEN_CV (the DATA_REPO_TOKEN); the selection is the same as for artifacts
(since/until on the creation time, newest run wins for a repeated name). Artifacts named cues-commonvoice-* are ignored.
Smoke, test and -tar shards are skipped."""

import io, json, os, re, subprocess, sys, time, zipfile

CV_REPO, CV_TAG = "vocalotl/vocalotl-data", "cv-shards"
CV_ASSET = re.compile(r"^(cues-commonvoice-.+)\.r(\d+)\.jsonl$")


def gh(*a, token_env=None):
    env = dict(os.environ)
    if token_env:
        env["GH_TOKEN"] = os.environ[token_env]
    return subprocess.run(["gh", "api", *a], check=True, capture_output=True, env=env).stdout


def pick_artifacts(artifacts, since, until):
    """name -> newest matching artifact (LibriSpeech/VCTK; never Common Voice)."""
    seen = {}
    for a in artifacts:
        n = a["name"]
        if (
            not n.startswith("cues-")
            or n.startswith("cues-commonvoice-")
            or a["expired"]
            or n.endswith("-tar")
            or "smoke" in n
            or a["created_at"] < since
            or a["created_at"] >= until
        ):
            continue
        if n not in seen or a["created_at"] > seen[n]["created_at"]:
            seen[n] = a
    return seen


def pick_cv_assets(assets, since, until):
    """base name (cues-commonvoice-...) -> newest matching release asset."""
    seen = {}
    for a in assets:
        m = CV_ASSET.match(a["name"])
        if not m or a.get("state", "uploaded") != "uploaded":
            continue
        n = m.group(1)
        if (
            n.endswith("-tar")
            or "smoke" in n
            or a["created_at"] < since
            or a["created_at"] >= until
        ):
            continue
        if n not in seen or a["created_at"] > seen[n]["created_at"]:
            seen[n] = a
    return seen


def list_pages(path):
    page, items = 1, []
    while True:
        d = json.loads(gh(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}"))
        d = d["artifacts"] if isinstance(d, dict) else d
        items += d
        if len(d) < 100:
            return items
        page += 1


def retry(f):
    for _ in range(4):
        try:
            return f()
        except Exception:
            time.sleep(5)
    return None


def main():
    out = sys.argv[1]
    since = sys.argv[sys.argv.index("--since") + 1] if "--since" in sys.argv else ""
    until = sys.argv[sys.argv.index("--until") + 1] if "--until" in sys.argv else "9999"
    seen = pick_artifacts(list_pages("repos/vocalotl/vocalotl/actions/artifacts"), since, until)
    bad = []
    for n, a in sorted(seen.items()):
        corpus = n.split("-")[1]
        if os.path.isdir(f"{out}/{corpus}/{n}"):
            continue  # already collected: the script can be re-run

        def get():
            z = zipfile.ZipFile(io.BytesIO(gh(f"repos/vocalotl/vocalotl/actions/artifacts/{a['id']}/zip")))
            z.extractall(f"{out}/{corpus}/{n}")
            return True

        if not retry(get):
            bad.append(n)
    print(len(seen), "artifacts;", len(bad), "failed to download:", bad)
    if "--cv" in sys.argv:
        rel = json.loads(gh(f"repos/{CV_REPO}/releases/tags/{CV_TAG}", token_env="GH_TOKEN_CV"))
        pages, page = [], 1
        while True:
            d = json.loads(gh(f"repos/{CV_REPO}/releases/{rel['id']}/assets?per_page=100&page={page}", token_env="GH_TOKEN_CV"))
            pages += d
            if len(d) < 100:
                break
            page += 1
        cv = pick_cv_assets(pages, since, until)
        badcv = []
        for n, a in sorted(cv.items()):
            d = f"{out}/commonvoice/{n}"
            if os.path.isdir(d):
                continue

            def get():
                data = gh("-H", "Accept: application/octet-stream", f"repos/{CV_REPO}/releases/assets/{a['id']}", token_env="GH_TOKEN_CV")
                os.makedirs(d, exist_ok=True)
                open(f"{d}/{n}.jsonl", "wb").write(data)
                return True

            if not retry(get):
                badcv.append(n)
        print(len(cv), "Common Voice shards;", len(badcv), "failed to download:", badcv)  # names only: no clip or speaker ids
        bad += badcv
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
