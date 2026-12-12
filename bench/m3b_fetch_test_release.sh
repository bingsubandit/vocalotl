#!/bin/bash
# Fetch and verify the M3b v3 test release, then extract tokens of the synthetic audio.   usage: m3b_fetch_test_release.sh DIR
# Then:  m3b extract-synth DIR/audio/a0 ... --out DIR/syn_test_tokens.jsonl ; gunzip -k DIR/m3b-tokens-v3test-*.jsonl.gz
#        M3B_MIN_DUR=0.04 m3b apply --models data/m3b/models_syn_dev.json --domain syn --tokens DIR/syn_test_tokens.jsonl --out syn.csv
#        M3B_MIN_DUR=0.04 m3b apply --models data/m3b/models_real_dev.json --domain real --tokens DIR/m3b-tokens-v3test-train-clean-360-0.jsonl,DIR/m3b-tokens-v3test-train-other-500-0.jsonl --out real.csv
#        python3 -I bench/m3b_report.py ...   (the report drops the excluded speakers of data/validation/exclusions.json by itself)
set -e
D=${1:?dir}
mkdir -p "$D" && cd "$D"
B=https://github.com/bingsubandit/vocalotl/releases/download/m3b-test-v3  # public; `gh release download` needs GraphQL, which agent sessions lack
curl -sSL -O $B/SHA256SUMS
for f in $(awk '{print $2}' SHA256SUMS); do curl -sSL --fail --retry 3 -O $B/$f; done
sha256sum -c SHA256SUMS
mkdir -p audio truth
for i in 0 1 2 3 4 5 6 7; do mkdir -p audio/a$i && tar xzf audio-v3test-$i.tgz -C audio/a$i; done
tar xzf m3b-v3-truth.tgz -C truth
