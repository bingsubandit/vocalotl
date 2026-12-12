# Third-party data and attribution

This repository contains small excerpts of third-party data (test fixtures) and model weights trained on third-party data.

| What | Where | Source | Licence |
|---|---|---|---|
| LibriSpeech audio excerpts (test fixtures) | `crates/dsp/tests/fixtures/real_clip.f32`, `crates/align/tests/golden/audio.f32` and other fixtures | LibriSpeech ASR corpus, Panayotov et al. 2015, openslr.org/12 | CC BY 4.0 |
| Aligner model weights | `crates/align/models/`, `spikes/alignment/model_cnn/` | Trained on LibriSpeech, RIRS_NOISES, DEMAND and other sets; full list in `crates/align/DATA_LICENCES.md` | See that file |
| Pronunciations | aligner word graphs | CMUdict | BSD-style |
| Vowel norms | `crates/dsp/data/arpa_norms_m1v2.json` | Measured on VCTK (CC BY 4.0, CSTR, University of Edinburgh) and LibriSpeech (CC BY 4.0) dev speakers | Derived data |

The benchmark in `bench/` uses VocalTractLab (GPL-3.0) as an external Python dependency. It is not shipped in the app.

Datasets with non-commercial licences (EARS, Speech Accent Archive, GTSinger, the Palette of Transmasculine Voices) are used for evaluation or training under their terms. They are not redistributed here. See `docs/research/datasets.md`.
