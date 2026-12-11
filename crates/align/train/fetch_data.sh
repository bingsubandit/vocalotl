#!/bin/sh
# Download the corpora into DEST (default ./data). Skips what is already there. About 7 GB for LibriSpeech, 1.3 GB RIRs, 1.8 GB DEMAND zips (kept: ch01 only).
# usage: sh fetch_data.sh DEST [what...]   what: libri evalsets rirs demand cmudict fleurs (default: all)
set -e
D=${1:-data}; shift || true
W=${*:-libri evalsets rirs demand cmudict fleurs}
M=https://openslr.elda.org/resources      # OpenSLR mirror (www.openslr.org is slower)
HF=https://huggingface.co/datasets/anyspeech/librispeech_MFA_alignments/resolve/main/data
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
  [ -f "$D/ref/train100.parquet" ] || curl -sSL --retry 5 -o "$D/ref/train100.parquet" $HF/train.clean.100-00000-of-00001-5b3234239fcb3b9d.parquet
fi
if have evalsets; then
  mkdir -p "$D/dev" "$D/test" "$D/ref"
  [ -d "$D/dev/LibriSpeech/dev-clean" ] || stream $M/12/dev-clean.tar.gz "$D/dev"
  [ -d "$D/test/LibriSpeech/test-clean" ] || stream $M/12/test-clean.tar.gz "$D/test"
  [ -f "$D/ref/dev.parquet" ] || curl -sSL --retry 5 -o "$D/ref/dev.parquet" $HF/dev.clean-00000-of-00001-2989bd68edb9ffdb.parquet
  [ -f "$D/ref/test.parquet" ] || curl -sSL --retry 5 -o "$D/ref/test.parquet" $HF/test.clean-00000-of-00001-35bbc6f2952efd6e.parquet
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
