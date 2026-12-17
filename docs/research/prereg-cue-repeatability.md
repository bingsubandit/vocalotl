# Pre-registration: repeatability of the five other core cues

Registered by the lead 2026-12-17, before any value of these five cues was analysed across sessions (the lead registers this design now: the criteria are identical to an already-registered test). Thresholds, split and decision rule below are adopted as written; the usable-session limits are frozen at the end of the explore phase by an amendment before confirm is scored.

Parent test: `docs/research/prereg-voice-quality-comparison.md` (with Amendment 1) and its results `docs/research/voice-quality-comparison-results.md`. Same criteria, same data, same split, same statistics, same code base (`bench/voice_quality_compare.py`; the new cue definitions are in `bench/cue_repeatability.py`, which imports it).

Question: the M3 model has 7 core cues. Pitch (F0 median) and resonance (fuse scale) already have registered repeatability (`docs/research/pitch-sdc-dev-results.md`, `pitch-sdc-locked-results.md`). For the other five, do differences between speakers clearly exceed the change between one speaker's sessions? The answer decides how the cue is shown on screen: as a number with a "real change" band, or as a number with an Experimental label (as weight and breathiness).

## Cues (fixed now; the values the app and the pipeline compute, `crates/pipeline/src/process.rs`)
| Cue | Key in the session line | Analysis scale | Display unit |
|---|---|---|---|
| F0 p90 | `cues.f0g_p90_st_re100` | semitones re 100 Hz | st |
| F0 SD | `cues.f0g_sd_st` | semitones | st |
| Normalised F2 | `cues.f2_norm_median` | ln F2 minus ln of the vowel's norm, median over tokens (no unit; 0.01 is about 1% of F2) | f2n (ln units) |
| /s/ peak | `cues.s_peak_hz_median` | natural log of Hz | Hz |
| Vowel spread | `cues.vowel_dispersion` | RMS distance of vowel-category medians in (ln F1, ln F2) from their centroid (no unit) | dispersion |

The SDC of the /s/ peak is computed on ln Hz and reported as a ratio and as Hz at the median of the cue (the median of the confirm session values, per sex). Gated F0 columns (`f0g_*`: inside the aligner's speech, hum removed) are the ones of the app and of the pitch work.

## Data
- Common Voice 26.0 dev speakers (folds 0-3), sessions and per-speaker choice exactly as in the parent registration (the up to 3 largest sessions, each its first 12 usable clips, only complete sessions). Eligible 518 speakers (122 F, 396 M). Dev only; no locked set, no fold-4 speaker, no M3b test speaker is read.
- The per-session files are the re-run of the dev session pass with dsp commit fd837ef (release `cv-sessions`, 19 files, 2,068 session lines, all with `version.git` fd837ef). The first check, before analysis: each line carries the five cue keys (a non-computable value is `null`, per the pipeline README). If a cue were missing, it is reported and nothing is re-extracted.
- Look at data before this registration, disclosed: the distribution of each cue over all 1,634 complete dev sessions pooled (percentiles and null counts, to choose provisional usable limits) was read. No speaker-level, within-speaker or between-speaker statistic was.

## Usable session rule (provisional; frozen by amendment at the end of explore)
A session value is usable if the session is `status` ok and complete and:
- F0 p90, F0 SD: the value is finite and `f0g_uncensored_frames` is at least 200 (2 s, the app rule `MIN_F0_VOICED_S`);
- normalised F2: the value is finite;
- /s/ peak: the value is finite and `s_n_tokens` is at least 8 (provisional);
- vowel spread: the value is finite and `vowel_n_categories` is at least 5 (provisional).
Speakers with fewer than 2 usable sessions drop out of a cue's analysis; drops are counted per cue and sex.

## Split
As the parent registration: within each sex, order the dev speakers by sha256("20261217:voicequality:<speaker>"); the first 20% are explore, the rest confirm. Explore may be run repeatedly (distributions, suppressed shares, faults, amendment); its values never enter the confirm result. Confirm is scored once per cue, with the code frozen by commit before the run; if the code fails, the fix is made on explore and the failure reported. Nothing is re-tuned after scoring.

## Statistics and pass criterion
Identical to the parent registration, per cue, F and M separately: ICC(1,1) with 2,000-draw speaker bootstrap; between and within SD; SDC = 1.96 sd(d) from the two largest sessions, with bootstrap interval; SDC divided by the between-speaker 10th-to-90th percentile range; device-change split by native sample rate; F0-adjusted ICC and share of change explained by F0 (secondary; for the two F0 cues the adjusted ICC is by construction of little meaning and is reported only). The corpus-shift analysis is not part of this registration.
A cue passes if, for **both** sexes on confirm:
1. within-sex ICC point estimate at least 0.70, and
2. the lower end of the bootstrap 95% interval at least 0.60, and
3. SDC at most 0.70 times the between-speaker 10th-to-90th percentile range.
With fewer than 60 speakers with 2 usable sessions in a sex the cue is not scorable for that sex and does not pass. The device-change check applies as in the parent (at least 60 pairs, ICC at least 0.50; below that "not tested", labelled).

## Decision rule (how the cue is shown)
- **Pass**: the cue may be shown as a number with its SDC as the "real change" band (display units as in the table above).
- **Fail** (including not scorable, one sex only, device-change failure): the cue may be shown as a number with an Experimental label and its noise band (the SDC, labelled as noise), like weight and breathiness, never as a progress claim and never used for a gender or progress verdict.
- Each cue is judged on its own. Display of any of this still needs an approved mockup (`AGENTS.md`).
- The SDC is reported in display units for the app: F0 p90 and SD in st; normalised F2 in f2n; /s/ peak in Hz (and as a ratio); vowel spread in dispersion units. Both sexes are reported; the app band uses the larger of the two sexes' SDC (the lower interval end is not used).

## Predictions (priors; explore results are added by amendment before confirm)
- Pitch cues are the most stable: F0 p90 ICC 0.70-0.90 in both sexes (it mostly carries pitch level, which passed as median); F0 SD ICC 0.30-0.60 (spread depends on sentence and delivery). SDC: F0 p90 3-6 st, F0 SD 1.5-3 st.
- Normalised F2: ICC 0.45-0.75 (depends on the vowel mix of the sentences and the F2 tracker); SDC 0.06-0.12.
- /s/ peak: ICC 0.35-0.70 (MP3 coding and the microphone change the high band; the peak sits in 3-7 kHz and many speakers are at the band edge); SDC 0.20-0.40 in ln Hz (about 1,000-2,000 Hz).
- Vowel spread: ICC 0.15-0.50 (12 clips give few tokens per vowel category); SDC 0.08-0.16.
- Most likely only F0 p90 passes; at most two of the five pass. The F interval is wide (96 F speakers on confirm, about 25 on explore, so F is not scorable on explore).
- Suppressed shares below 10% for each cue.
- Device-change pairs fewer than 60 in each sex: "not tested".
A prediction that is missed is reported as missed.

## Reported
Aggregates only in `docs/research/cue-repeatability-results.md`, same table format as the parent results: counts, drops and suppressed shares, ICC with interval, between and within SD, SDC with interval, SDC / range, device-change split, verdict per cue, the display decision, SDC in display units, the predictions next to the outcomes. No speaker id, clip id or per-speaker value.

## Threats
As the parent registration (sessions are not days, devices unknown, sentences differ between sessions, 12 pooled clips, volunteers not training their voices). In addition: the cues are not independent of F0 (F2 and the /s/ peak shift with vocal tract and microphone); the F0 SD and the vowel spread are computed from a pooled 60 s that contains artificial 0.5 s gaps; usable limits for the /s/ and vowel cues are provisional until the amendment.

## Amendment 1 (2026-12-17, end of the explore phase, before confirm is scored)

Data: the 19 dev session files of the re-run with dsp commit fd837ef, 2,068 session lines, all with `version.git` fd837ef, for 518 speakers (122 F, 396 M). One line (status not ok) has no `cues` block and carries none of the five keys; every other line carries all five (null where not computable). Nothing is re-extracted. Code: `bench/cue_repeatability.py` (commit of this branch before this amendment; synthetic test `bench/test_cue_repeatability.py`), run once on explore (24 F, 79 M speakers by the hash rule). Nothing of the locked sets was read.

Explore result (aggregates; tables in `docs/research/cue-repeatability-results.md`). F has 24 explore speakers, so it is not scorable on explore (the rule applies to confirm). M within-sex ICC: F0 p90 0.69, F0 SD 0.62, normalised F2 0.68, /s/ peak 0.60, vowel spread 0.51; F: 0.68, 0.26, 0.72, 0.59, 0.45. No cue met the criterion on explore in M.

Changes:
1. **Usable limits frozen unchanged**: `bench/cue_repeatability_limits.json`: 200 uncensored F0 frames, 8 /s/ tokens, 5 vowel categories. Suppressed shares on explore: 0% for both F0 cues and normalised F2; /s/ peak 1 of 237 M sessions; vowel spread 2 of 65 F and 13 of 237 M sessions.
2. **Final predictions for confirm** (set from explore; they replace the priors above for scoring):
   - at most one cue meets the criterion in both sexes; normalised F2 is the only candidate (explore ICC 0.72 F, 0.68 M, lower bound in M 0.58, SDC/range 0.64 to 0.71);
   - F0 p90 fails (SDC/range above 0.70 in M); F0 SD fails (F ICC below 0.5); /s/ peak fails; vowel spread fails (SDC/range above 0.9);
   - within-sex ICC on confirm within 0.15 of the explore value in M for every cue;
   - SDC: F0 p90 4-6.5 st, F0 SD 1.8-2.5 st, normalised F2 0.065-0.095, /s/ peak 0.19-0.28 ln Hz (about 1,100-1,500 Hz), vowel spread 0.10-0.13;
   - suppressed share below 10% for every cue and sex;
   - device-change pairs fewer than 60 per sex, so "not tested".
Nothing else in the registration changes.
