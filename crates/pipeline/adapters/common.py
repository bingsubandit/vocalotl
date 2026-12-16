"""Shared helpers of the corpus adapters. An adapter turns one corpus subset (or one shard of it) into
WORK/manifest.tsv plus WORK/wav/*.wav, which `vocalotl-cues --manifest` reads. Standard library only; needs ffmpeg.

To add a corpus: write adapters/<name>.py with `main()` that (1) lists speakers, (2) picks this shard's with `pick_speakers`,
(3) fetches only their audio and transcripts, (4) calls `Manifest.add(corpus, speaker, utt, audio_bytes_or_path, ext, text, meta)`,
and (5) `Manifest.close()`. Then add the name to the `corpus` choices in .github/workflows/extract-cues.yml.
"""

import argparse, collections, concurrent.futures, io, os, subprocess, sys, time, urllib.error, urllib.request


def add_common_args(ap):
    ap.add_argument("--subset", required=True)
    ap.add_argument("--shard", type=int, default=0, help="shard index, 0-based")
    ap.add_argument("--shards", type=int, default=1, help="number of shards")
    ap.add_argument(
        "--limit-speakers",
        type=int,
        default=0,
        help="keep only the first N speakers of the shard (0 = all)",
    )
    ap.add_argument(
        "--work", required=True, help="output folder (manifest.tsv and wav/)"
    )
    ap.add_argument(
        "--root",
        default="",
        help="already downloaded and extracted corpus (skips the download)",
    )
    return ap


def pick_speakers(speakers, shard, shards, limit=0):
    """Deterministic split by sorted speaker id: speaker k goes to shard k mod shards, so shards never share a speaker."""
    s = sorted(set(speakers))
    s = [x for i, x in enumerate(s) if i % shards == shard]
    return s[:limit] if limit else s


def clean(v):
    return (
        str(v)
        .replace("\t", " ")
        .replace("\n", " ")
        .replace(";", ",")
        .replace("=", ":")
        .strip()
    )


class Manifest:
    """Converts each utterance with ffmpeg on a thread pool (the conversion was the serial bottleneck of big subsets) and writes
    the manifest lines in submission order, so the output is deterministic."""

    def __init__(self, work, workers=None, max_pending=64):
        self.work = work
        os.makedirs(os.path.join(work, "wav"), exist_ok=True)
        self.f = open(os.path.join(work, "manifest.tsv"), "w", encoding="utf-8")
        self.n = 0
        self.pool = concurrent.futures.ThreadPoolExecutor(
            workers or os.cpu_count() or 4
        )
        self.pending = collections.deque()
        self.max_pending = max_pending

    def _convert(self, rel, audio, ext, utt):
        r = subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-f",
                ext,
                "-i",
                "pipe:0",
                "-ac",
                "1",
                "-c:a",
                "pcm_s16le",
                os.path.join(self.work, rel),
            ],
            input=audio,
            capture_output=True,
        )
        if r.returncode:
            # no clip id, path or ffmpeg message in the (public) log: Common Voice clip ids must not appear there
            print(f"ffmpeg failed for one clip (exit code {r.returncode})", file=sys.stderr)
            return False
        return True

    def _drain(self, keep):
        while len(self.pending) > keep:
            fut, line = self.pending.popleft()
            if fut.result():
                self.f.write(line)
                self.n += 1

    def add(self, corpus, speaker, utt, audio, ext, text, meta):
        """audio: bytes of the original file (flac, wav, ...); converted to mono 16-bit WAV at its own sampling rate."""
        rel = os.path.join("wav", f"{clean(speaker)}_{clean(utt)}.wav")
        m = ";".join(f"{k}={clean(v)}" for k, v in meta.items())
        line = (
            "\t".join([corpus, clean(speaker), clean(utt), rel, clean(text), m]) + "\n"
        )
        self.pending.append(
            (self.pool.submit(self._convert, rel, audio, ext, utt), line)
        )
        self._drain(self.max_pending)

    def close(self):
        self._drain(0)
        self.pool.shutdown()
        self.f.close()
        print(f"manifest: {self.n} utterances in {self.work}/manifest.tsv")


RETRY_BUDGET = 2400  # seconds of waiting a single fetch may spend riding out throttling (OSF has throttled one runner for over 18 min)


def retry_delay(e, t):
    """Seconds to wait after failure t (0-based) of a fetch, or None when it must not be retried. 429, 5xx and redirect-loop errors are retryable and a Retry-After header
    is honoured; other 4xx answers fail at once; network errors and short reads retry with the backoff 1, 2, 4, ... 60 s."""
    if isinstance(e, urllib.error.HTTPError):
        if e.code != 429 and e.code < 500 and not 300 <= e.code < 400:  # 3xx here is urllib giving up on a redirect loop (throttled server)
            return None
        try:
            ra = float(e.headers.get("Retry-After", ""))
        except (TypeError, ValueError):
            ra = None
        if ra is not None:
            return max(1.0, min(60.0, ra))
    return float(min(60, 2**t))


def urlopen_retry(req, timeout=120, check=None, budget=None):
    """Open the request and return the response (or check(response) when given, e.g. the body bytes), retrying throttling (429), 5xx answers and
    network errors for up to `budget` seconds of waiting (40 min by default)."""
    left = RETRY_BUDGET if budget is None else budget
    t = 0
    while True:
        try:
            resp = urllib.request.urlopen(req, timeout=timeout)
            return resp if check is None else check(resp)
        except Exception as e:
            d = retry_delay(e, t)
            if d is None or d > left:
                raise
            t += 1
            print(f"fetch retry {t}: {type(e).__name__} {getattr(e, 'code', '')}, waiting {d:.0f} s", file=sys.stderr)
            time.sleep(d)
            left -= d


def open_url(url):
    return urlopen_retry(urllib.request.Request(url, headers={"User-Agent": "vocalotl-extract"}))


class RangeFile(io.RawIOBase):
    """Seekable read-only file over an HTTP URL that supports Range requests (lets zipfile read single members of a huge zip)."""

    BLOCK = 1 << 20

    def __init__(self, url):
        # The datashare server sometimes answers without Content-Range (throttling under many parallel jobs); retry with backoff, then fall back to
        # the Content-Length of a plain request (never read, only the header).
        self.url, self.size = url, None
        r = urllib.request.Request(url, headers={"Range": "bytes=0-0", "User-Agent": "vocalotl-extract"})
        for t in range(8):
            resp = urlopen_retry(r)
            self.url = resp.geturl()
            cr = resp.headers.get("Content-Range")
            if cr:
                self.size = int(cr.split("/")[1])
                break
            cl = resp.headers.get("Content-Length")
            if cl and resp.status == 200:  # the server ignored Range and sends the whole file: its length is the size
                self.size = int(cl)
                break
            print(f"RangeFile open attempt {t + 1}: no length", file=sys.stderr)
            time.sleep(min(60, 2**t))
        if self.size is None:
            raise RuntimeError("no Content-Range or Content-Length after 8 tries")
        self.pos = 0
        self.cache = {}

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = {0: off, 1: self.pos + off, 2: self.size + off}[whence]
        return self.pos

    def _block(self, b):
        if b not in self.cache:
            if len(self.cache) > 64:
                self.cache.pop(next(iter(self.cache)))
            a = b * self.BLOCK
            req = urllib.request.Request(
                self.url,
                headers={
                    "Range": f"bytes={a}-{min(a + self.BLOCK, self.size) - 1}",
                    "User-Agent": "vocalotl-extract",
                },
            )
            want = min(a + self.BLOCK, self.size) - a
            # The datashare server stalls, throttles (429) or answers short or with a non-range body under load: check the length, retry for up to about 15 min.
            def check(resp):
                data = resp.read()
                if len(data) != want:
                    raise IOError(f"block {b}: got {len(data)} bytes, want {want}")
                return data

            self.cache[b] = urlopen_retry(req, check=check)
        return self.cache[b]

    def read(self, n=-1):
        n = self.size - self.pos if n is None or n < 0 else min(n, self.size - self.pos)
        out = bytearray()
        while n > 0:
            b, o = divmod(self.pos, self.BLOCK)
            chunk = self._block(b)[o : o + n]
            out += chunk
            self.pos += len(chunk)
            n -= len(chunk)
        return bytes(out)

    def readinto(self, buf):
        d = self.read(len(buf))
        buf[: len(d)] = d
        return len(d)
