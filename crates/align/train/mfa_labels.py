"""Our own MFA phone labels of LibriSpeech (plan M7 item 7; pre-registration docs/research/prereg-mfa-labels.md). Workflow: .github/workflows/mfa-labels.yml.

  mfa_labels.py prep    --libri DIR/<subset> --out CORPUS --shard K --shards N [--limit-speakers M]
      MFA corpus: CORPUS/<speaker>/<utt>.flac (symlink) + <utt>.lab (lower-case transcript). Speakers sorted numerically, shard = index mod N.
  mfa_labels.py convert --libri DIR/<subset> --corpus CORPUS --textgrids MFA_OUT --out SHARD.parquet
      long TextGrids -> rows (identifier, duration, phones, start, end): ARPAbet without stress, upper case; silence and gaps '[SIL]',
      MFA's spoken-noise / OOV phone 'spn' '[UNK]'; intervals tile [0, duration] (a leading / trailing gap becomes '[SIL]').
      Utterances of the corpus without a TextGrid are listed in SHARD.missing.txt.
  mfa_labels.py merge   --shard-dir DIR --out DIR --provenance JSON_IN
      All shard parquets of a subset -> train100.parquet, dev.parquet, test.parquet (the names train/fetch_data.sh uses), sorted by identifier,
      plus PROVENANCE.json (counts, missing utterances, sha256 of every file) and SHA256SUMS.
"""
import argparse, glob, hashlib, json, os, re
import numpy as np

SUBSET_FILE = {'train-clean-100': 'train100.parquet', 'dev-clean': 'dev.parquet', 'test-clean': 'test.parquet'}


def transcripts(libri):
    out = {}
    for f in sorted(glob.glob(f'{libri}/*/*/*.trans.txt')):
        d = os.path.dirname(f)
        for line in open(f, encoding='utf-8'):
            uid, _, text = line.strip().partition(' ')
            if uid:
                out[uid] = (os.path.join(d, uid + '.flac'), text)
    return out


def speakers_of(libri, shard, shards, limit=0):
    spk = sorted((s for s in os.listdir(libri) if s.isdigit()), key=int)
    mine = [s for i, s in enumerate(spk) if i % shards == shard]
    return mine[:limit] if limit else mine


def prep(a):
    tr = transcripts(a.libri)
    keep = set(speakers_of(a.libri, a.shard, a.shards, a.limit_speakers))
    n = 0
    for uid, (flac, text) in tr.items():
        spk = uid.split('-')[0]
        if spk not in keep:
            continue
        d = os.path.join(a.out, spk)
        os.makedirs(d, exist_ok=True)
        dst = os.path.join(d, uid + '.flac')
        if not os.path.exists(dst):
            os.symlink(os.path.abspath(flac), dst)
        open(os.path.join(d, uid + '.lab'), 'w', encoding='utf-8').write(text.lower() + '\n')
        n += 1
    print('prep: %d speakers, %d utterances' % (len(keep), n))


def parse_textgrid(path):
    """Long-format TextGrid -> {tier name: [(xmin, xmax, text)]} (same reader as eval_human/labels.py)."""
    t = open(path, encoding='utf-8').read().split('\n')
    tiers, cur, i = {}, None, 0
    while i < len(t):
        l = t[i].strip()
        if l.startswith('name ='):
            cur = l.split('"')[1]
            tiers[cur] = []
        elif l.startswith('intervals [') and cur is not None:
            a = float(t[i + 1].split('=')[1]); b = float(t[i + 2].split('=')[1])
            x = t[i + 3].split('"')[1] if '"' in t[i + 3] else ''
            tiers[cur].append((a, b, x))
            i += 3
        i += 1
    return tiers


def label(p):
    p = p.strip()
    if p in ('', 'sil', 'sp', '<eps>'):
        return '[SIL]'
    if p in ('spn', '<unk>', 'oov'):
        return '[UNK]'
    q = re.sub(r'[012]$', '', p).upper()
    if not re.fullmatch(r'[A-Z]{1,2}', q):
        raise ValueError('unexpected phone label %r' % p)
    return q


def row_of(path, uid, duration):
    tiers = parse_textgrid(path)
    pt = [v for k, v in tiers.items() if k == 'phones' or k.endswith('phones')]
    if not pt:
        return None
    ph, st, en = [], [], []
    def add(lab, a, b):
        if b - a <= 1e-9:
            return
        if ph and ph[-1] == lab == '[SIL]':
            en[-1] = b
            return
        ph.append(lab); st.append(a); en.append(b)
    t = 0.0
    for a, b, x in sorted(pt[0]):
        a = round(a, 4); b = round(min(b, duration), 4)
        if a > t + 1e-6:
            add('[SIL]', t, a)
        if b > a:
            add(label(x), max(a, t), b)
            t = b
    if duration > t + 1e-6:
        add('[SIL]', t, round(duration, 4))
    return dict(identifier=uid, duration=float(duration), phones=ph, start=[float(v) for v in st], end=[float(v) for v in en])


def convert(a):
    import pandas as pd, soundfile as sf
    rows, missing = [], []
    for lab in sorted(glob.glob(f'{a.corpus}/*/*.lab')):
        spk = os.path.basename(os.path.dirname(lab)); uid = os.path.basename(lab)[:-4]
        flac = lab[:-4] + '.flac'
        info = sf.info(flac)
        dur = info.frames / info.samplerate
        tg = os.path.join(a.textgrids, spk, uid + '.TextGrid')
        r = row_of(tg, uid, dur) if os.path.exists(tg) else None
        if r is None or not any(p not in ('[SIL]', '[UNK]') for p in r['phones']):
            missing.append(uid)
            continue
        rows.append(r)
    pd.DataFrame(rows, columns=['identifier', 'duration', 'phones', 'start', 'end']).to_parquet(a.out, index=False)
    open(a.out[:-len('.parquet')] + '.missing.txt', 'w').write(''.join(u + '\n' for u in missing))
    print('convert: %d rows, %d without alignment' % (len(rows), len(missing)))


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def merge(a):
    import pandas as pd
    prov = json.load(open(a.provenance)) if a.provenance else {}
    os.makedirs(a.out, exist_ok=True)
    counts = {}
    for subset, name in SUBSET_FILE.items():
        parts = sorted(glob.glob(f'{a.shard_dir}/**/{subset}.*.parquet', recursive=True))
        if not parts:
            continue
        df = pd.concat([pd.read_parquet(p) for p in parts]).sort_values('identifier').reset_index(drop=True)
        assert df.identifier.is_unique, subset
        miss = sorted(u for p in parts for u in open(p[:-len('.parquet')] + '.missing.txt').read().split())
        df.to_parquet(os.path.join(a.out, name), index=False)
        dur = df.duration.to_numpy()
        n_ph = int(sum(len(p) for p in df.phones))
        counts[subset] = dict(file=name, shards=len(parts), utterances=int(len(df)), without_alignment=len(miss), missing=miss,
                              hours=round(float(dur.sum()) / 3600, 3), utterances_4s_or_longer=int((dur >= 4.0).sum()), intervals=n_ph,
                              unk_intervals=int(sum(int(np.sum(np.asarray(p) == '[UNK]')) for p in df.phones)))
    prov['subsets'] = counts
    files = sorted(c['file'] for c in counts.values())
    prov['sha256'] = {f: sha256(os.path.join(a.out, f)) for f in files}
    json.dump(prov, open(os.path.join(a.out, 'PROVENANCE.json'), 'w'), indent=1)
    open(os.path.join(a.out, 'SHA256SUMS'), 'w').write(''.join('%s  %s\n' % (prov['sha256'][f], f) for f in files))
    print(json.dumps({k: {x: y for x, y in v.items() if x != 'missing'} for k, v in counts.items()}, indent=1))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['prep', 'convert', 'merge'])
    ap.add_argument('--libri'); ap.add_argument('--out'); ap.add_argument('--corpus'); ap.add_argument('--textgrids')
    ap.add_argument('--shard', type=int, default=0); ap.add_argument('--shards', type=int, default=1); ap.add_argument('--limit-speakers', type=int, default=0)
    ap.add_argument('--provenance'); ap.add_argument('--shard-dir')
    a = ap.parse_args()
    {'prep': prep, 'convert': convert, 'merge': merge}[a.cmd](a)
