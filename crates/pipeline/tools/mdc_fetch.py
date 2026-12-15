#!/usr/bin/env python3
"""ONE Mozilla Data Collective download of a dataset, stored as a release of the private repo bingsubandit/vocalotl-data (workflow cv-fetch.yml).
Usage: mdc_fetch.py SLUG WORKDIR     env: MDC_API_KEY (never printed), GH_TOKEN (the DATA_REPO_TOKEN secret, never printed).
The archive is streamed from the MDC download URL into parts of PART_BYTES (< 2 GiB, the release asset limit), each part is uploaded to the release
tagged SLUG as soon as it is complete and deleted (about 2 GiB of disk), and SHA256SUMS (sha256 of every part plus `ALL` = sha256 of the whole archive and
its size) is uploaded last: a release without SHA256SUMS is incomplete. Skips everything (no MDC call) when the release already has a SHA256SUMS whose parts
all exist: the quota guard (7 downloads a day on the Free plan). Audio never goes to a public place."""

import hashlib, json, os, subprocess, sys, time, urllib.error, urllib.request

REPO = "bingsubandit/vocalotl-data"
API = "https://mozilladatacollective.com/api"
PART_BYTES = 2000 * 1024 * 1024


class ResumableStream:
    """GET of the presigned archive URL that survives connection resets: on an error it reopens the same URL with a Range header from the bytes
    already read (a reset at 2 GiB of the 7.5 GB British set cost a whole MDC download of the daily quota)."""

    def __init__(self, url, size):
        self.url, self.pos, self.r, self.size = url, 0, None, size

    def _open(self):
        h = {"User-Agent": "vocalotl-extract"}
        if self.pos:
            h["Range"] = f"bytes={self.pos}-"
        self.r = urllib.request.urlopen(
            urllib.request.Request(self.url, headers=h), timeout=300
        )

    def read(self, n):
        for attempt in range(12):
            try:
                if self.r is None:
                    self._open()
                b = self.r.read(n)
                if not b and self.pos < self.size:  # the server closed early without an error: the 10.4 GB American male set stopped at 2.2 GB this way
                    raise EOFError("early end of stream")
                self.pos += len(b)
                return b
            except Exception as e:
                print(
                    f"read error at byte {self.pos}: {type(e).__name__}; resuming (attempt {attempt + 1})"
                )
                self.r = None
                time.sleep(min(60, 2**attempt))
        raise SystemExit(f"download failed at byte {self.pos} after 12 resumes")


def gh(*a, check=True):
    return subprocess.run(["gh", *a], check=check, capture_output=True, text=True)


def complete():
    r = gh("release", "view", sys.argv[1], "-R", REPO, "--json", "assets", check=False)
    if r.returncode:
        return False
    names = {a["name"] for a in json.loads(r.stdout)["assets"]}
    if "SHA256SUMS" not in names:
        return False
    d = gh(
        "release",
        "download",
        sys.argv[1],
        "-R",
        REPO,
        "-p",
        "SHA256SUMS",
        "-O",
        "-",
        check=False,
    )
    return sums_complete(d.stdout, names, published_size(sys.argv[1]))


def published_size(slug):
    meta = json.load(
        urllib.request.urlopen(
            urllib.request.Request(
                f"{API}/datasets/{slug}", headers={"User-Agent": "vocalotl-extract"}
            ),
            timeout=120,
        )
    )
    return int(meta["sizeBytes"])


def sums_complete(text, names, size):
    """SHA256SUMS text is complete: every listed part is a release asset and the ALL line's byte count is the dataset's published size
    (a truncated archive that was uploaded 'successfully' has a smaller ALL)."""
    rows = [l.split() for l in text.splitlines() if len(l.split()) >= 2]
    parts = [r[1] for r in rows if r[1] != "ALL"]
    alls = [int(r[2]) for r in rows if r[1] == "ALL" and len(r) >= 3]
    return bool(parts) and all(p in names for p in parts) and alls == [size]


def main():
    slug, work = sys.argv[1:3]
    os.makedirs(work, exist_ok=True)
    if not os.environ.get("MDC_API_KEY"):
        raise SystemExit("MDC_API_KEY not set")
    if complete():
        print(f"{slug}: release already complete in {REPO}, no MDC download")
        return
    gh("release", "view", slug, "-R", REPO, check=False)
    if gh("release", "view", slug, "-R", REPO, check=False).returncode:
        gh(
            "release",
            "create",
            slug,
            "-R",
            REPO,
            "--title",
            slug,
            "--notes",
            f"Mozilla Data Collective archive of {slug}, split in parts (concatenate in order). Private; do not redistribute.",
        )
    meta = json.load(
        urllib.request.urlopen(
            urllib.request.Request(
                f"{API}/datasets/{slug}", headers={"User-Agent": "vocalotl-extract"}
            ),
            timeout=120,
        )
    )
    ds, size = meta["id"], int(meta["sizeBytes"])
    req = urllib.request.Request(
        f"{API}/datasets/{ds}/download",
        method="POST",
        headers={
            "Authorization": f"Bearer {os.environ['MDC_API_KEY']}",
            "User-Agent": "vocalotl-extract",
        },
    )
    try:
        url = json.load(urllib.request.urlopen(req, timeout=120))["downloadUrl"]
    except urllib.error.HTTPError as e:
        try:
            msg = str(json.load(e).get("error", ""))[:200]
        except Exception:
            msg = ""
        rl = {
            k: v
            for k, v in e.headers.items()
            if any(w in k.lower() for w in ("retry", "ratelimit", "reset"))
        }
        raise SystemExit(
            f"MDC API download request failed: HTTP {e.code} {msg} {rl if rl else ''}"
        )
    except Exception as e:
        raise SystemExit(f"MDC API download request failed: {type(e).__name__}")
    resp = ResumableStream(url, size)
    allh, sums, k, total = hashlib.sha256(), [], 0, 0
    done = False
    while not done:
        name = f"{slug}.tar.gz.part-{k:03d}"
        path = os.path.join(work, name)
        h, n = hashlib.sha256(), 0
        with open(path, "wb") as f:
            while n < PART_BYTES:
                b = resp.read(min(1 << 22, PART_BYTES - n))
                if not b:
                    done = True
                    break
                f.write(b)
                h.update(b)
                allh.update(b)
                n += len(b)
        if n:
            gh("release", "upload", slug, path, "-R", REPO, "--clobber")
            sums.append(f"{h.hexdigest()}  {name}\n")
            total += n
            k += 1
        os.remove(path)
    if total != size:
        raise SystemExit(
            f"{slug}: got {total} bytes, the dataset is {size}: not marking the release complete"
        )
    sums.append(f"{allh.hexdigest()}  ALL {total}\n")
    sp = os.path.join(work, "SHA256SUMS")
    open(sp, "w").write("".join(sums))
    gh("release", "upload", slug, sp, "-R", REPO, "--clobber")
    print(f"{slug}: {k} parts, {total} bytes uploaded to {REPO}")


if __name__ == "__main__":
    main()
