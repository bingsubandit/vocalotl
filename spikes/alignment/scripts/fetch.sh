#!/bin/sh
# Fetch everything that is too big to commit into ./data (LibriSpeech audio, MFA reference) and ./model_w2v.
# usage: sh scripts/fetch.sh   (run from spikes/alignment). ~700 MB download, ~1 GB unpacked.
set -e
mkdir -p data/test data/dev data/ref model_w2v
curl -L -o data/test-clean.tar.gz https://www.openslr.org/resources/12/test-clean.tar.gz
curl -L -o data/dev-clean.tar.gz  https://www.openslr.org/resources/12/dev-clean.tar.gz
tar xzf data/test-clean.tar.gz -C data/test; tar xzf data/dev-clean.tar.gz -C data/dev
B=https://huggingface.co/datasets/anyspeech/librispeech_MFA_alignments/resolve/main/data   # MFA phone alignments of LibriSpeech
curl -L -o data/ref/test.parquet $B/test.clean-00000-of-00001-35bbc6f2952efd6e.parquet
curl -L -o data/ref/dev.parquet  $B/dev.clean-00000-of-00001-2989bd68edb9ffdb.parquet
M=https://huggingface.co/mostafaashahin/wav2vec2-base-timit-phoneme-arpa-39/resolve/main
for f in config.json preprocessor_config.json vocab.json pytorch_model.bin; do curl -L -o model_w2v/$f $M/$f; done
echo 'next: pip install onnxruntime transformers torch onnx pyarrow pandas soundfile scipy'
echo '      python3 scripts/export_w2v.py model_w2v   (-> model_w2v/w2v_int8.onnx, 122 MB)'
echo '      python3 scripts/prep_eval.py data/test/LibriSpeech/test-clean data/test/LibriSpeech/SPEAKERS.TXT data/ref/test.parquet test-clean data/eval_test 5 8'
echo '      python3 scripts/prep_eval.py data/dev/LibriSpeech/dev-clean data/dev/LibriSpeech/SPEAKERS.TXT data/ref/dev.parquet dev-clean data/eval_dev 3 8'
