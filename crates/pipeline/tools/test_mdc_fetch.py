"""Mock test of the resumable download (no network): python3 -I test_mdc_fetch.py (run from this folder)."""

import io, os, sys, time, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mdc_fetch as M

DATA = os.urandom(10000)


class Flaky(io.RawIOBase):
    def __init__(self, start, fail_after, early_end):
        self.b, self.fail, self.early = io.BytesIO(DATA[start:]), fail_after, early_end
        self.n = 0

    def read(self, n=-1):
        if self.fail is not None and self.n >= self.fail:
            if self.early:
                return b""  # the server closes without an error
            raise ConnectionResetError("reset")
        d = self.b.read(n if self.fail is None else min(n, self.fail - self.n))
        self.n += len(d)
        return d


class T(unittest.TestCase):
    def run_case(self, early):
        calls = []

        def fake(req, timeout=0):
            rng = req.headers.get("Range")
            start = int(rng.split("=")[1].rstrip("-")) if rng else 0
            calls.append(start)
            return Flaky(start, 3000 if len(calls) == 1 else None, early)

        M.urllib.request.urlopen = fake
        M.time.sleep = lambda s: None
        s = M.ResumableStream("http://x", len(DATA))
        out = b""
        while True:
            b = s.read(1024)
            if not b:
                break
            out += b
        self.assertEqual(out, DATA)
        self.assertEqual(calls, [0, 3000])

    def test_reset(self):
        self.run_case(False)

    def test_early_end(self):
        self.run_case(True)

    def test_sums_complete(self):
        txt = "aa  x.part-000\nbb  x.part-001\ncc  ALL 2226585600\n"
        names = {"x.part-000", "x.part-001", "SHA256SUMS"}
        self.assertFalse(
            M.sums_complete(txt, names, 10394299015)
        )  # the truncated American male archive
        self.assertTrue(M.sums_complete(txt, names, 2226585600))
        self.assertFalse(
            M.sums_complete(txt, {"x.part-000"}, 2226585600)
        )  # a part is missing
        self.assertFalse(M.sums_complete("", names, 0))


if __name__ == "__main__":
    unittest.main()
