#!/bin/sh
# Fetch the two locked human-labelled corpora into DEST (default ./corpora) and check every sha256. Nothing is committed to git.
# usage: sh eval_human/fetch.sh DEST
# TIMIT sample (NLTK copy of LDC TIMIT, CC BY-NC-SA 3.0 per its README) and Hillenbrand et al. 1995 (pinned commit of the
# hosting repo; used for evaluation only, never redistributed).
set -e
D=${1:-corpora}
TIMIT_URL=https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/timit.zip
TIMIT_SHA=666c6650fb054001e2e1d9aa9b1889fc46629a0081ced7049686c2a598326668
HB_COMMIT=7fee5b548ad3898b1d0be3755253f1cb33ad083d
HB_URL=https://raw.githubusercontent.com/santiagobarreda/hillenbrand_et_al_1995/$HB_COMMIT/h95-alldata.zip
HB_SHA=2560548591e3a726c88549b6dc9d226995616c26874d601c69fee8b9eee9d730
mkdir -p "$D"
check() { echo "$2  $1" | sha256sum -c -; }
if [ ! -f "$D/timit/DONE" ]; then
  mkdir -p "$D/timit"
  curl -sSL --retry 5 --fail -o "$D/timit.zip" "$TIMIT_URL"
  check "$D/timit.zip" "$TIMIT_SHA"
  unzip -q -o "$D/timit.zip" -d "$D/timit"
  rm -f "$D/timit.zip"
  touch "$D/timit/DONE"
fi
if [ ! -f "$D/hillenbrand/DONE" ]; then
  mkdir -p "$D/hillenbrand/x"
  curl -sSL --retry 5 --fail -o "$D/hillenbrand/h95-alldata.zip" "$HB_URL"
  check "$D/hillenbrand/h95-alldata.zip" "$HB_SHA"
  unzip -q -o "$D/hillenbrand/h95-alldata.zip" -d "$D/hillenbrand/x"
  rm -f "$D/hillenbrand/h95-alldata.zip"
  cd "$D/hillenbrand/x"
  check men.zip bafe72aac7b1184fa440f4c14ad10421adb8223571fa7284b729dfde446b90a6
  check women.zip 5c81c7e1ace6ef01e997e40a35c5398a3d5391216ba657eafccfdf7889b9b7a6
  check kids.zip 11dcd73679997f689d7ed8f5281fd7ab8bf339036de018bd1c4dc2a5eef1be81
  check timedata.dat 466b3ae1c02d1e8507da6146b1a019a2227646488cab4605c1b00437053bd250
  check vowdata.dat 05a4a69e2c6b0f444077245b1427d12bc86f8d7a32ae7a4b63f7e06e5712e4b1
  for g in men women kids; do
    mkdir -p wav
    unzip -q -o "$g.zip" -d wav
  done
  cd - >/dev/null
  touch "$D/hillenbrand/DONE"
fi
echo fetched
