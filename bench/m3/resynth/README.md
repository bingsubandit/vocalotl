# Test 4 resynthesis tooling (M3 perception re-runs)

Qualitative checks only (decision 7, `bench/PREREGISTRATION_M3_DRAFT.md`; facts in `docs/research/m3-external-sets.md`, section 4). Nothing here scores a model. Built and verified on
**development** LibriSpeech speakers; the locked fold is not read. Generated audio is never committed; the workflow does not upload it unless `keep_audio=true` (dev speakers only, CC BY, 3 days).

## Tool choice: Praat `Change gender` through parselmouth
- Pitch: PSOLA (overlap-add on pitch marks), the standard clinical method, which leaves the spectral envelope alone. Formants: the same command resamples the signal and
  restores duration and pitch by PSOLA, so the whole envelope moves by one ratio. One call does both, so F0-alone, formants-alone and joint variants share one code path and the control (ratio 1, no pitch change) shows the path's own error.
- Available on the Actions runner with `pip install praat-parselmouth` (no system package). WORLD (pyworld) was the alternative: it separates F0, envelope and aperiodicity and so allows non-uniform formant warps, but needs a compiler on the runner and a hand-written envelope warp, which is more code than a qualitative check justifies. Praat's uniform shift is also what Hillenbrand & Clark and Gelfer & Bennett describe (their exact algorithms are not in the open abstracts; "digitally altered" is all that is stated).
- Pitch range per speaker: 0.75 x q1 to 2.5 x q3 of a first wide pass (de Looze and Hirst 2008). Output peak is rescaled to the input peak.
- F0 is set on the **median** (the cue is a median), the contour is kept in semitones: each file's median is multiplied by target / speaker median. Gelfer & Bennett state SFF (a mean); the median is our cue, so the "pitch set to 116 ... 207 Hz" variants target the speaker-level median.

## Variants (per base voice; `resynth.py make`)
| name | what | check |
|---|---|---|
| `control` | same path, no change | cues stay put (path error) |
| `hc_f0`, `hc_ff`, `hc_both` | Hillenbrand & Clark 2009 analogue: F0 alone, formants alone, both, toward the other sex by the difference of the **dev** sex means (`reference.json`: F0 in semitones, ln s) | direction only; the paper's shift sizes are not open |
| `gb_116`, `gb_145`, `gb_155`, `gb_165`, `gb_207` | Gelfer & Bennett 2013: median F0 set to the value, formants unchanged | F0 within 1 st; ln s unchanged |
| `ss_{f0,ff,full}_{0,50,100}` | Skuk & Schweinberger 2014 analogue at three levels (0, 50, 100%) | F0 and ln s increase with level |

**Skuk & Schweinberger 2014 stimuli are not usable directly.** The CC BY 4.0 supplement (doi 10.23641/asha.6170438, figshare API file list checked 2026-12-16) holds 11 PDFs, Tables A to F and Figures 1 to 5, and no audio. The
tool therefore builds an analogue from one base voice, not a morph between two speakers: F0 levels are Table B's Full-morph values (94, 149, 203 Hz); formant levels are ln s between the dev male and female means (`reference.json`),
reached by an absolute shift from the base voice's own pipeline ln s; F0 morphs keep the formants at the 50% level, formant morphs hold F0 at 140 Hz (Table B), the full morph moves both. Aperiodicity and spectrum level are not varied. Table B lists the second speaker pair (104, 158, 213 Hz) too; not built.

## Use
```
vocalotl-cues --manifest BASE.tsv --cmudict cmudict.dict --scale-method 2 --out base.jsonl
python3 make_reference.py reference.json            # dev folds of the v3 table only
python3 resynth.py make --manifest BASE.tsv --cues base.jsonl --reference reference.json --out-dir variants --out-manifest variants.tsv --out-plan plan.json
vocalotl-cues --manifest variants.tsv --cmudict cmudict.dict --scale-method 2 --out variants.jsonl
python3 resynth.py verify --plan plan.json --base base.jsonl --variants variants.jsonl --out verify.json
```
BASE.tsv is a `vocalotl-cues` manifest whose meta column carries `sex=F|M` (the H&C direction). The tool never reads a split or a label file; choosing base voices from the locked fold is a decision for the lead, made before the run.
`fetch_base.py` and the workflow `.github/workflows/resynth-dev.yml` do the dev run (LibriSpeech dev-clean speakers that sit in folds 0 to 4).
Tests: `python3 -m pytest bench/m3/resynth`.

## Limits
- Praat's formant shift is uniform in frequency; S&S's morphing allows non-uniform factors. Shifts above about 20% degrade quality (Praat's own guidance), so the H&C shift of about 18% sits near the edge.
- The pipeline's ln s moves by 70 to 95% of ln(ratio) in the checks (see the workflow report), so the achieved shift is what `verify` reports, not the nominal one.
- The aligner runs on resynthesised audio; artefacts can change vowel tokens. The control variant measures that.

## Dev verification (workflow `resynth-dev.yml`, run 49854237837, commit 29cd4f7; `results/dev_verify.txt`, `.json`)
6 dev LibriSpeech speakers from dev-clean (3 F, 3 M; ids in `results/dev_verify.json`), 10 utterances each, 18 variants. The pipeline (`vocalotl-cues --scale-method 2`) measured base and variants.
- F0 targets (G&B 116/145/155/165/207 Hz, S&S levels, joint H&C): all within 1 semitone, largest absolute error 0.42 st (`ss_f0_0`), 0.37 st for the G&B values; median errors 0.02 to 0.25 st.
- Formant shifts: ln s moves in the nominal direction for 6 of 6 speakers in every shifted variant; the measured shift is 0.90 to 1.14 of ln(ratio) (median per variant). F0-only variants and the control move ln s by at most 0.007 (median).
- S&S analogue: F0 and ln s increase with the level for 6 of 6 speakers in every applicable variant.
- Control (same path, no change): median F0 change 0.07 st, so the path itself adds no bias in this sample.
Small sample (6 speakers, one corpus, read speech); it checks the tool, not any perception result.

## Locked run (test 4; `bench/m3/results/locked/test4_perception.txt`)
Base voices: `bench/m3/test4_base_voices.json` (`test4_select.py`, committed before any resynthesis). Rehearsal on 2 dev speakers: workflow `resynth-locked.yml` mode `dry`, run 50154759217, scored with `python3 -m m3.test4 --dry-out` (report not kept). Locked run: mode `locked`, run 50155865104 (cue files only, no audio uploaded); scored once with `python3 -m m3.test4 --locked` (frozen core and voice-quality package; the challenger is not scored).
