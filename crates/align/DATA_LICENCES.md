# Data used by the aligner, and their licences

Checked on 2026-12-11 from the dataset pages / licence files named in the last column. Nothing here is redistributed in this repository:
the corpora are downloaded by `train/fetch_data.sh` at training time, and only the trained model (weights) and result tables are committed.

| data | used for | licence | source of the licence statement |
|---|---|---|---|
| LibriSpeech train-clean-100, dev-clean, test-clean (audio, OpenSLR 12) | training audio; dev / test evaluation audio | CC BY 4.0 | https://www.openslr.org/12/ ("License: CC BY 4.0") |
| anyspeech/librispeech_MFA_alignments (HF; Montreal Forced Aligner phone intervals for LibriSpeech) | frame labels; reference "truth" for evaluation | no licence stated on the dataset card. The labels are a derivative of CC BY 4.0 LibriSpeech transcripts and audio made with MFA (MIT). Only the trained weights leave this repository, not the labels. | https://huggingface.co/datasets/anyspeech/librispeech_MFA_alignments (README has no licence field) |
| RIRS_NOISES (OpenSLR 28): simulated RIRs, real RIRs (RWCP, REVERB 2014, AIR), point-source noises | room impulse responses; noise for training and dev | Apache 2.0 (the point-source noises are the MUSAN free-sound recordings, MUSAN is CC BY 4.0) | https://www.openslr.org/28/ ("License: Apache 2.0"); its README names the source databases; https://www.openslr.org/17/ (MUSAN, CC BY 4.0) |
| DEMAND (Zenodo 1227121), 16 kHz, channel 1 of 17 environments | held-out noise for the test evaluation only | CC BY 4.0 | https://zenodo.org/records/1227121 (API: license cc-by-4.0) |
| CMU Pronouncing Dictionary (`cmudict.dict`, cmusphinx/cmudict) | pronunciations (with alternatives) of the Rainbow Passage and of the robust-decoding evaluation | BSD-style (2-clause) licence of Carnegie Mellon University; the copyright notice must be kept with copies | https://github.com/cmusphinx/cmudict/blob/master/LICENSE |
| The Rainbow Passage (Fairbanks 1960), `data/rainbow.txt` | the passage text | public passage text widely reproduced in speech pathology; short text, no licence restriction found | Fairbanks, G. (1960), Voice and Articulation Drillbook, 2nd ed. |
| ffmpeg codecs (libmp3lame, libopus, libgsm, g722, mulaw; held-out: aac, libvorbis, libspeex) | codec augmentation | tools only; the coded audio is derived from the corpora above | |

Not used: MUSAN speech and music (mixed licences), Common Voice and FLEURS (see README for why no real phone recordings are scored).
