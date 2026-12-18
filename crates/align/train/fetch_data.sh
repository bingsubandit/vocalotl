#!/bin/sh
# Download the corpora into DEST (default ./data). Skips what is already there. About 7 GB for LibriSpeech, 1.3 GB RIRs, 1.8 GB DEMAND zips (kept: ch01 only).
# usage: sh fetch_data.sh DEST [what...]   what: libri evalsets rirs demand cmudict fleurs (default: all)
set -e
D=${1:-data}; shift || true
W=${*:-libri evalsets rirs demand cmudict fleurs}
M=https://openslr.elda.org/resources      # OpenSLR mirror (www.openslr.org is slower)
L=https://github.com/vocalotl/vocalotl/releases/download/mfa-labels-v1   # our MFA phone labels (CC BY 4.0), made by .github/workflows/mfa-labels.yml
# sha256 of the release assets (PROVENANCE.json of mfa-labels-v1); LABELS_UNCHECKED=1 skips the check (mfa-labels.yml trains on a fresh run's labels)
SHA_TRAIN=d5e4de393498fe2d520a6571f635419cd63ba4cf1bd0e7c7e9a0b70df9ca4f44
SHA_DEV=f7d3dea0ab1afe1affaf7b6b1fca1ed7a34dee3e3c82606bfb8a23440e28a4af
SHA_TEST=12ac03df48d11c2e4a236a83d320f052e47bb349a6dfa30cb4880df4afcd056a
mkdir -p "$D"
have() { case " $W " in *" $1 "*) return 0;; esac; return 1; }
stream() {   # stream URL DIR : download + extract, retry the whole transfer
  for try in 1 2 3 4; do
    if curl -sSL --fail "$1" | tar xz -C "$2"; then return 0; fi
    echo "retry $try for $1" >&2; sleep 10
  done; return 1
}
if have libri; then
  mkdir -p "$D/train" "$D/ref"
  [ -d "$D/train/LibriSpeech/train-clean-100" ] || stream $M/12/train-clean-100.tar.gz "$D/train"
  [ -f "$D/ref/train100.parquet" ] || curl -sSL --retry 5 --fail -L -o "$D/ref/train100.parquet" $L/train100.parquet
  [ -n "$LABELS_UNCHECKED" ] || (cd "$D/ref" && echo "$SHA_TRAIN  train100.parquet" | sha256sum -c -)
fi
if have evalsets; then
  mkdir -p "$D/dev" "$D/test" "$D/ref"
  [ -d "$D/dev/LibriSpeech/dev-clean" ] || stream $M/12/dev-clean.tar.gz "$D/dev"
  [ -d "$D/test/LibriSpeech/test-clean" ] || stream $M/12/test-clean.tar.gz "$D/test"
  [ -f "$D/ref/dev.parquet" ] || curl -sSL --retry 5 --fail -L -o "$D/ref/dev.parquet" $L/dev.parquet
  [ -f "$D/ref/test.parquet" ] || curl -sSL --retry 5 --fail -L -o "$D/ref/test.parquet" $L/test.parquet
  [ -n "$LABELS_UNCHECKED" ] || (cd "$D/ref" && printf '%s  dev.parquet\n%s  test.parquet\n' "$SHA_DEV" "$SHA_TEST" | sha256sum -c -)
fi
if have cmudict; then
  mkdir -p "$D/cmudict"
  [ -f "$D/cmudict/cmudict.dict" ] || curl -sSL --retry 5 -o "$D/cmudict/cmudict.dict" https://raw.githubusercontent.com/cmusphinx/cmudict/master/cmudict.dict
  [ -f "$D/cmudict/LICENSE" ] || curl -sSL --retry 5 -o "$D/cmudict/LICENSE" https://raw.githubusercontent.com/cmusphinx/cmudict/master/LICENSE
fi
if have rirs && [ ! -d "$D/rirs/RIRS_NOISES/pointsource_noises" ]; then
  mkdir -p "$D/rirs"
  curl -sSL --retry 8 --retry-all-errors -o "$D/rirs.zip" $M/28/rirs_noises.zip
  # 5 RIRs per simulated room (the pools use at most 5), all real RIRs, the point-source noises
  unzip -q -o "$D/rirs.zip" 'RIRS_NOISES/real_rirs_isotropic_noises/*' 'RIRS_NOISES/pointsource_noises/*' \
     'RIRS_NOISES/simulated_rirs/*/Room*/Room*-0000[1-5].wav' 'RIRS_NOISES/README*' -d "$D/rirs"
  rm -f "$D/rirs.zip"
fi
if have demand && [ ! -f "$D/demand/DONE" ]; then
  mkdir -p "$D/demand"
  for n in DKITCHEN DLIVING DWASHING NFIELD NPARK NRIVER OHALLWAY OMEETING OOFFICE PCAFETER PRESTO PSTATION SPSQUARE STRAFFIC TBUS TCAR TMETRO; do
    [ -f "$D/demand/$n/ch01.wav" ] && continue
    curl -sSL --retry 8 --retry-all-errors -o "$D/demand/$n.zip" https://zenodo.org/records/1227121/files/${n}_16k.zip
    mkdir -p "$D/demand/$n"; unzip -q -o -j "$D/demand/$n.zip" '*ch01.wav' -d "$D/demand/$n"; rm -f "$D/demand/$n.zip"
  done
  touch "$D/demand/DONE"
fi
if have fleurs && [ ! -f "$D/fleurs/DONE" ]; then
  mkdir -p "$D/fleurs"
  curl -sSL --retry 5 -o "$D/fleurs/test.tsv" https://huggingface.co/datasets/google/fleurs/resolve/main/data/en_us/test.tsv
  curl -sSL --retry 5 -o "$D/fleurs/test.tar.gz" https://huggingface.co/datasets/google/fleurs/resolve/main/data/en_us/audio/test.tar.gz
  tar xzf "$D/fleurs/test.tar.gz" -C "$D/fleurs"; rm -f "$D/fleurs/test.tar.gz"; touch "$D/fleurs/DONE"
fi
echo fetched
