#!/bin/bash
# Align every condition prepared by `run_eval.py prep` with MFA (run inside the mfa conda environment).
# usage: bash eval_human/run_mfa.sh WORK MODEL_ZIP DICT
# Layout: WORK/mfa_in/<corpus>/<cond>/<speaker>/<utt>.{wav,lab} -> WORK/mfa_out/<corpus>/<cond>/<speaker>/<utt>.TextGrid
# TIMIT: the english_us_arpa dictionary (words missing there become spn and are not scored). Hillenbrand: WORK/hvd.dict, the phone string
# "HH V D" of the aligner's own strict graph. MFA's default speaker adaptation per speaker folder, as when the training labels were made.
set -e
W=$1
MODEL=$2
DICT=$3
for d in "$W"/mfa_in/*/*/; do
  corpus=$(basename "$(dirname "$d")")
  cond=$(basename "$d")
  dict=$DICT
  [ "$corpus" = hillenbrand ] && dict=$W/hvd.dict
  echo "== mfa align $corpus $cond"
  mfa align "$d" "$dict" "$MODEL" "$W/mfa_out/$corpus/$cond" -j 4 --clean --output_format long_textgrid --use_mp
done
echo "TextGrids: $(find "$W/mfa_out" -name '*.TextGrid' | wc -l)"
