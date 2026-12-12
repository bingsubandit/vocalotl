# Third-party data and attribution

This repository contains small excerpts of third-party data (test fixtures) and model weights trained on third-party data.

| What | Where | Source | Licence |
|---|---|---|---|
| LibriSpeech audio excerpts (test fixtures) | `crates/dsp/tests/fixtures/real_clip.f32`, `crates/align/tests/golden/audio.f32` and other fixtures | LibriSpeech ASR corpus, Panayotov et al. 2015, openslr.org/12 | CC BY 4.0 |
| Aligner model weights | `crates/align/models/`, `spikes/alignment/model_cnn/` | Trained on LibriSpeech, RIRS_NOISES, DEMAND and other sets; full list in `crates/align/DATA_LICENCES.md` | See that file |
| Pronunciations | aligner word graphs | CMUdict | BSD-style |
| Vowel norms | `crates/dsp/data/arpa_norms_m1v2.json` | Measured on VCTK (CC BY 4.0, CSTR, University of Edinburgh) and LibriSpeech (CC BY 4.0) dev speakers | Derived data |
| Reference voice clips on the app's map (not in git; built by `.github/workflows/clips.yml`, published as release `clips-v1`, deployed with the site) | `app/public/clips/` at build time; rules in `data/clips/README.md` | LibriSpeech ASR corpus, Panayotov, Chen, Povey, Khudanpur 2015, openslr.org/12; CSTR VCTK Corpus 0.92, Yamagishi, Veaux, MacDonald 2019, University of Edinburgh, doi.org/10.7488/ds/2645 | CC BY 4.0. Changes: one utterance per speaker, loudness-normalised (EBU R128, -18 LUFS), mono, re-encoded to Opus (WebM) and AAC (MP4) at 24 kbit/s. Common Voice is never redistributed |
| Outfit Variable (heading typeface, latin subset, self-hosted) | `app/src/assets/fonts/outfit-latin-wght-normal.woff2`, licence text `app/src/assets/fonts/OFL-Outfit.txt` | Outfit, The Outfit Project Authors (github.com/Outfitio/Outfit-Fonts), via the Fontsource build `@fontsource-variable/outfit` | SIL Open Font License 1.1 |
| Lucide icons (`@lucide/svelte`, bundled by npm) | app build | Lucide Contributors, lucide.dev | ISC (with the MIT-licensed Feather parts) |

The benchmark in `bench/` uses VocalTractLab (GPL-3.0) as an external Python dependency. It is not shipped in the app.

Datasets with non-commercial licences (EARS, Speech Accent Archive, GTSinger, the Palette of Transmasculine Voices) are used for evaluation or training under their terms. They are not redistributed here. See `docs/research/datasets.md`.
