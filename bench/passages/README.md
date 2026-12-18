# Passages research (2026-12-18)

Scripts behind `docs/research/extra-passages.md` and `docs/research/passage-shift-results.md` (pre-registration `docs/research/prereg-passage-shift.md`). No audio here; VCTK 0.92 (CC BY 4.0) is read from its zip outside the checkout.

- `texts/`: candidate passages (Townsend 1867 and IPA 1912 wordings of *The North Wind and the Sun*, public domain as discussed in `extra-passages.md`; *Bakery* and *Storm*, written for Vocalotl). The Stella graph is built from the VCTK transcripts, not committed.
- `mkgraph.py CMUDICT TEXT OUT`: word graph of a text (as `crates/align/train/make_rainbow_graph.py`; one override, `wayfaring`).
- `aligntest.py AUDIO_DIR OUT`: every `<text>__<voice>.f32` (16 kHz) against every graph in the working directory, robust decoder; words found and garbage share (app definitions). Synthetic audio: espeak-ng 1.51, voices en-us+m3, en-us+f3, en-gb+m1, en-gb+f2, `-s 160`.
- `extract_vctk_texts.py SPLITS WORK ZIP`: manifest and 16-bit WAVs of the VCTK dev speakers for four texts (rainbow_app 006-011, stella 001-005, rainbow_rest 012-018, news 025 on until 98 words); speaker id `<spk>-<text>`.
- `vocalotl-cues --manifest WORK/manifest.tsv --cmudict cmudict.dict --scale-method 2 --threads 4 --out cues.jsonl` (crates/pipeline), then `score_shift.py cues.jsonl WORK/selection.json WORK/tw.json`.
- `realalign.py WORK OUT` (env `CMUDICT`, `GRAPHS`): each speaker's text joined into one take (0.3 s gaps), aligned to its own and to a wrong passage.
