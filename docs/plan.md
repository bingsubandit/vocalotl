# vocalotl: project plan

Status: agreed with the owner on 2026-12-11. Nothing is built yet.

## Goal

A free, public voice-training web app for feminization and masculinization. It does four things:

- measures pitch, resonance and weight more accurately than existing apps, with an uncertainty for every reading;
- predicts perceived voice gender with a transparent, validated model;
- places the user on a map among real reference voices;
- gives guidance that says what to change next.

Recordings stay on the user's device.

## Why existing apps fall short (survey, Dec 2026)

Existing apps fall into three families:

- **Pitch only:** Voice Tools, Voice Pitch Analyzer, Vocal Pitch Monitor, EVA.
- **Hand-built resonance scores:** Acoustic Gender, Simple Voice Tool, TruVox, Braat, InFormant.
  - All use LPC formant tracking with one fixed order and ceiling, then compare against cis male/female vowel norms.
  - Acoustic Gender uses a 5000 Hz ceiling for everyone (Praat's value for male voices).
  - Its weights were tuned on the same data they are scored on: F1 0.73, F2 0.27, F3 0.
- **Black-box machine-learning gender scores:** Genderfluent, TransVoice.App, Voice Whiz.
  - These are binary classifiers trained on cis-labelled data, with no published evaluation on trans voices.

Shared failures:

- LPC formant estimates are pulled towards harmonics at high F0 (Shadle et al. 2016; Alku et al. 2013), so raising pitch can change the resonance reading by itself.
- Vowel choice gets mixed up with vocal-tract size.
- Nothing corrects for the device or the room.
- No reading shows its uncertainty.
- TruVox's own authors report that their F2 readout is unstable (Interspeech 2025).

## Scope of v1

- English only, read speech. The user records a fixed passage (the Rainbow Passage) plus a few vowels.
- Feminization and masculinization share the same measures and map; the exercises and targets point in opposite directions.
- No server. The app is a static site on GitHub Pages.
  - Recordings and history live in IndexedDB, with file export and import.
  - Optional sync to Google Drive, Dropbox or similar, signed in from the browser (OAuth in the browser, Drive app-data folder).
- No collection of listener ratings and no user-contributed voices in v1.

## 1. Measurement core

Every measure carries an uncertainty.

### Pitch (F0)
- Tracker from the YIN/pYIN family, or a small neural tracker.
- Reported: median, upper range (90th percentile, in semitones) and variability.
- Reason: Gelfer & Schofield 2000 found the upper F0 limit predicted femininity ratings.

### Resonance
- One speaker-level vocal-tract scale `s`, pooled over every aligned vowel of the passage.
- Model: `log F_ijv = log s + log mu_i(v) + e`, fitted over F1 to F3, where `mu_i(v)` is the norm for formant `i` in vowel `v`.
  - Robust (Huber) weights come from the per-frame variances of a Kalman tracker (KARMA, Mehta et al. 2012).
  - Under uniform scaling of formants, `s` is the maximum-likelihood speaker parameter. It is equivalent to ΔF, i.e. apparent vocal-tract length (Reby & McComb 2003; Nearey log-mean).
  - Reported with a bootstrap confidence interval over vowel tokens.
- F2 is also reported on its own, normalised per vowel. Leung et al. 2021 and Kawitzky & McAllister 2020 single out F2.
- Forced alignment against the known text gives vowel identity, so vowel choice is not read as size.
- The formant ceiling is chosen per speaker from a grid (4500 to 6500 Hz) by how smooth the tracks are and how well the model fits (Fast Track, Barreda 2021). It is never chosen from an assumed gender.
- Frames above 200 Hz F0 use estimators suited to high pitch: weighted LP (Alku 2013) or discrete all-pole modelling.
- Pooling across intonation means the harmonics sample the vocal-tract envelope at different frequencies, which reduces the high-F0 bias.

### Weight
- Measures: H1\*–H2\* (with Iseli/Alwan corrections), CPPS and H1–A3.
- Shown only as change against the user's own baseline on the same device. Phones bias these measures (Jannetts et al. 2019), and a fixed device response cancels in a difference.

### Articulation and intonation cues
- Spectral peak of /s/, vowel-space spread, and the pitch range and variability above.

### Input quality
- Ask the browser for unprocessed audio: `getUserMedia` with echoCancellation, noiseSuppression and autoGainControl all set to false.
- Estimate signal-to-noise ratio and reverberation from pauses and sound decay.
- Flag poor input or refuse it; never report a confident number from bad audio.

### Live mode
- Downsample to about 11 kHz; LPC of order 12–14; 25 ms frames with a 10 ms hop; processing in an AudioWorklet with WASM.
- Live displays: F0 and per-vowel F2. Speaker-level scores come from each finished utterance.

## 2. Gender prediction (the most important part)

The design was chosen with the owner on 2026-12-11. It uses no listener-rated data of our own.

### Core model: Bayesian ideal listener
- Fit the joint distribution of the cues for each self-reported gender, on thousands of speakers from open read-speech datasets (LibriSpeech, VCTK, Common Voice), measured with our own pipeline.
- Cues: F0 median, upper range and variability; `s`; normalised F2; the /s/ spectral peak; vowel-space spread.
  - Voice quality (weight, breathiness, creak) is left out of the v1 posterior (`docs/research/voice-quality.md`). Two reasons:
    - Its perceptual effect is weak: in Zhang et al. 2022, the F0 coefficient was 0.753 against 0.114 for H1–H2.
    - Devices distort it in ways a same-device baseline does not cancel.
  - Voice quality enters the posterior only if a pre-registered ablation lowers held-out log loss without hurting calibration.
- Prediction: the posterior P(female | cues) and P(male | cues), with an uncertainty range.
- The model also reports how typical the voice is (its density under each gender's distribution). If a voice is unusual for both genders, it shows "less certain" instead of a confident number.
- Why this method:
  - Studies suggest listeners judge a voice against learned population statistics, so the pitch × resonance interaction they found should come out of the model without being added by hand. Pernet & Belin 2012 found formants matter most when F0 is ambiguous; Gelfer & Bennett 2013 located that ambiguous zone at 145 to 165 Hz.
  - Every input is a cue the user can train, and the map can draw the same distributions the model uses.

### Challenger: neural model
- A neural model trained on the same data and labels, using speaker embeddings or a small fine-tuned wav2vec-class model.
- It can capture cues the core leaves out, but it risks learning cues that are imperceptible, untrainable or tied to one dataset. It also extrapolates unpredictably on trans voices (Netzorg et al. 2024; Doukhan et al. 2023).
- It ships only if it clearly beats the core on the tests below. Even then the core's cues still drive the feedback.

### Evaluation (honest: never score on data used to fit or select)
1. **Holdout of the training data.**
   - Speakers are disjoint from training, and one whole dataset is held out, which also tests a change of device and room.
   - Metrics: calibration (reliability, interval coverage), log loss and per-group error.
2. **Re-runs of published perception experiments.**
   - Resynthesise open-dataset voices as each paper describes and compare the predictions with the published listener results:
     - Hillenbrand & Clark 2009: joint F0 and formant shifts changed perceived sex in about 82% of cases; single shifts mostly failed.
     - Gelfer & Bennett 2013: the ambiguous zone and the asymmetry between male and female speakers.
     - Skuk & Schweinberger 2014: the cue ranking F0 > formants > spectrum level.
   - Both models are scored on these.
3. **Published per-speaker trans voice data.**
   - Gelfer & Schofield 2000 and Dahl & Mahler 2020 tabulate acoustic measures next to ratings.
   - Only the core model can be scored here, since the papers give measures, not audio. Their measurement methods differ from ours, so this is noted as a caveat.

Rules:
- Model choices and settings are made on the development split only. Tests 2 and 3 are never used for tuning.
- Every test is scored once per model change and reported as it comes out.
- The test expectations are written down (pre-registered) before the tests are run.

The full texts of these studies have not been retrieved yet. Extracting their tables is part of milestone M3.

### Datasets and splits (decided 2026-12-12)
Source: `docs/research/datasets.md`.

- **Fit pool** (5 speaker-disjoint dev folds, plus one locked 15% test fold per corpus):
  - LibriSpeech, except train-clean-100, which trained the aligner;
  - VCTK;
  - Common Voice English: speakers who chose female_feminine or male_masculine, with at least 60 s of speech.
- **The 172 speakers already used** to choose the measurement method stay in the fit pool and are excluded from every locked test.
- **Label noise:** LibriSpeech gender labels were assigned by the corpus authors, and about 1.5% disagree with the LibriTTS-P listeners. A per-corpus label-flip term models this. A sensitivity fit without the disputed speakers is reported.
- **Locked whole-dataset tests, untouched so far:**
  - EARS: 107 speakers reading the Rainbow Passage.
  - The Speech Accent Archive: test use only.
  - The LibriTTS-P listener scores give a graded perception check on the locked LibriSpeech fold.
- **Trans and non-binary speakers** (PTMV, the Common Voice categories, EARS):
  - They are left out of the female and male class densities, and included in the all-speaker typicality density.
  - Evaluation is descriptive and pre-registered, reported only for groups of at least 5 speakers.
- **Licences:** non-commercial licences are accepted because the project is non-commercial (owner decision of 2026-12-12 on GTSinger).
  - EARS clips may appear as reference voices only after its test has been scored.
  - The Speech Accent Archive and PTMV are used for evaluation only.
- **Neural challenger:** frozen speaker embeddings plus a small head, because free runners have no GPU.

## 3. Map and reference voices

- A 2D map (pitch × resonance scale) showing the user, the predicted perception range, and reference voices from the open datasets (self-reported gender, licences checked).
- "Voices similar to yours" are the user's nearest neighbours on the map, and can be played.
- The map can show each gender's distribution as the core model sees it.

## 4. Guidance

- **Hear-it-shifted demos:** the user's own recording with pitch only, resonance only, or both shifted, using a vocoder (WORLD or similar, compiled to WASM).
- **Next-step suggestion:** comes from the model: which cue moves the prediction most for the least change ("pitch is in range; resonance is the gap"). Each suggestion links to an exercise.
- **Exercise library:** pitch glides, F2/resonance vowel drills and weight drills, with live meters and targets the user sets. Exercises are mirrored for masculinization.
- **Progress history:** sessions on the same device, compared with the user's own baseline.

### Targets and progress: what training can achieve
Source: `docs/research/resonance-trainability.md`.
- **Realistic magnitudes:**
  - The adult male/female gap in formant spacing is 15–18%.
  - Untrained voluntary shifts are 2–5% in each direction.
  - About 10 weeks of training gives roughly +5% in read speech, kept at 1 year.
  - Testosterone changes formants a little and inconsistently.
  - Targets are therefore personal and relative, not a cis female or male band.
- **Show what a change is worth:** how much a given change in `s` (for example +3%) would move the prediction at the user's current pitch.
- **Keep F2 per vowel next to `s`:** training moves open and back vowels far more than /i/, which the speaker-level scale hides.
- **Range exercise ("smallest to largest"):**
  - Words heed, who'd, hod and had, each in neutral, small and large versions.
  - Every token at one fixed pitch; tokens more than 1 semitone off are rejected.
  - Repeated on a second day.
  - No validated protocol exists, so the exercise is validated on fresh data.
- **Progress display:**
  - Show a change only when it is larger than the smallest change detectable between repeat recordings.
  - Show F0 on the same timeline.
  - Flag sessions where F0 rose by more than about 2 semitones. Formant estimates read high at higher F0, so a pitch rise can masquerade as a resonance gain.
- **Framing:**
  - Progress is the share of the user's own range they use in everyday speech.
  - Say plainly that anatomy sets part of the gap, and that pitch carries more weight in perception.
- **Strain:** warn when raised-larynx effort is sustained. A high larynx is associated with muscle tension dysphonia; this is an association only, with no injury data.

### Voice quality: weight, falsetto, roughness
Source: `docs/research/voice-quality.md`.

**Measures**
- **Weight:**
  - Main measure: H1\*–H2\* with the Iseli–Alwan correction.
  - Second tilt measure: H2\*–H4\*.
  - Noise and periodicity: CPPS.
  - One tilt number cannot separate heavy versus light (fold thickness) from pressed versus breathy (adduction).
  - Glottal-flow measures (IAIF, NAQ) stay research-only.
- **What makes a voice sound unnatural ("falsetto-like"), not falsetto itself:**
  - Owner, 2026-12-12: being near the break is not a problem. Training often works in the in-between voice near the break on purpose, so the app never warns about proximity to it.
  - The target is the qualities that make falsetto sound odd in speech:
    - a thin sound, with a steep tilt and weak upper harmonics (H1\*–H2\*, H2\*–H4\*);
    - breathiness from incomplete closure (CPPS);
    - a high pitch over a dark resonance (pitch–resonance mismatch);
    - flat intonation and weak dynamics (F0 variability, level range);
    - instability.
  - Approach: an **atypicality score**, the joint density of these cues under the distribution of natural speech from all speakers, extending the core model's "unusual for both genders" flag.
    - Each cue's contribution is shown, so the user sees which one makes the voice sound odd.
    - Atypical is not the same as wrong, so it is shown as information, never as a warning.
    - The quality cues are compared at matched F0 against the user's baseline.
  - Deferred to a later version unless found useful:
    - a dedicated speech-range falsetto detector;
    - the register-map glide. It could find the break and train a per-user discriminant from change points in F0 and tilt; if built, it only shows where the break is.
- **Creak and roughness:**
  - A creak detector: Kane–Drugman plus Ishi features in a small MLP.
  - Creak frames are masked out of the F0 and weight statistics. Today creak pulls the F0 median down: the tracker floor is 60 Hz.
  - CPPS, the subharmonic-to-harmonic ratio and F0 irregularity replace jitter and shimmer.

**Status of the weight measures (2026-12-12, `crates/dsp`, commit 8b66802)**
- The Iseli–Alwan correction is accurate with true formants: worst error 0.18 dB, against 24 dB uncorrected.
- With the crate's own formant tracker it meets 1 dB only at F0 100 Hz. Worst errors are 4–10 dB at 150–300 Hz, from spurious wide poles and biased LP bandwidths.
- Decision:
  - Keep the measure.
  - Attach an empirical uncertainty per F0 band, measured on a fresh synthetic set.
  - Revisit together with formant-tracker improvements.
  - Weight is feedback only and is not in the gender model, so this is lower priority.
- CPPS matches Praat within 0.03 dB median.
  - Default fit: Praat's fast "Robust" (about 0.5 s per 15 s of audio). It sits about 0.6 dB below Praat's slower default, which does not matter for same-device baseline comparisons.
  - Comparisons with published clinical CPPS values need the slow fit (`cpps_fit: "slow"`).

**Comparisons**
- Each measure is compared only against the user's own baseline, at matched F0 and loudness.
- Device differences are mostly signal-dependent slopes (Penney et al. 2021), so a same-device baseline alone does not cancel them.
- Fit a per-session regression of each measure on F0, level and vowel, and compare at matched F0. This remedy still needs validating.

**In the app**
- Live meters:
  - F0;
  - weight at matched F0;
  - a creak light.
- Per-utterance readouts with confidence intervals.
- Warnings:
  - They come from a fixed "voice check" plus self-report.
  - They key on irregularity, never on CPPS alone, so deliberate breathiness raises no alarm.
  - Changes that persist for 4 weeks lead to "see a voice professional" (AAO-HNS guideline, Stachler 2018). The app never diagnoses.

**Data**
- Training and development: VocalSet and the Saarbrücken Voice Database (both CC BY 4.0).
- Locked test: PVQD (CC BY 4.0, clinician ratings).
- GTSinger (falsetto labels; CC BY-NC-SA) is approved by the owner (2026-12-12) because vocalotl will not be commercialised.
  - Any model trained on GTSinger is attributed, and released under CC BY-NC-SA in case it counts as an adaptation.
  - Keep such models in a separate, clearly licensed file, so the rest of the app is unaffected.
- No openly licensed creak-labelled English speech corpus exists, so we annotate a fresh one.

## 5. Validation of the measurements (no listener data needed)

- **Synthetic vowels:** vowels with known vocal-tract length, generated with an articulatory synthesiser (VocalTractLab), with F0 from 100 to 350 Hz. Estimator error and bias are measured per F0 band.
- **Hand-labelled data:** the VTR-Formants database, plus a small hand-labelled set of high-F0 voices.
- **Baselines:** Praat defaults and Acoustic Gender's method, run on the same inputs.
- **Device tests:** the same speech recorded on several phones and laptops, to measure how far readings shift between devices.

## Milestones

- **M0, spikes:**
  - forced alignment in the browser (the main technical risk);
  - a benchmark of formant estimators on synthetic vowels;
  - a check of which browsers really give unprocessed audio.
- **M0 results (2026-12-11):**
  - **Alignment:** a custom Rust WASM aligner (0.49M-parameter CNN plus HMM Viterbi; 0.55 MB download) beat wav2vec2 run through ONNX.
    - Accuracy: 87.5% of boundaries within 20 ms and 97.9% of vowel midpoints in the right vowel, against 68.4% and 94.9%.
    - Speed: about 0.6 s to align 60 s of speech, against about 40 s.
    - The reference is MFA, not hand labels, and it favours the custom model, which was trained on MFA labels. Only clean audiobook speech was tested.
    - Code and results: `spikes/alignment/`.
  - **Formants, synthetic:** a per-speaker ceiling beats fixed 5000/5500 Hz ceilings (scale RMSE 1.4–1.7% against 3.2–5.4%). Per-frame error grows with F0. The ranking among SWLP, AME, DAP and Burg with a selected ceiling is within noise. See `spikes/formants/`.
  - **Formants, real voices** (VCTK, LibriSpeech; consistency checks):
    - DAP (order 10) with a selected ceiling is the weak favourite: test-retest ICC 0.97 on VCTK and 0.93 on LibriSpeech.
    - The two microphones agree within about 1% for every estimator.
    - On LibriSpeech the scale estimate rises slightly with F0 (log-log slope 0.05–0.07).
    - Fixed ceilings were as consistent as the selected ones, or more. Consistency cannot detect a consistent bias, but the current ceiling-selection criterion is noisy.
    - VTR-Formants is unusable: it needs the licensed TIMIT audio. See `spikes/formants-real/`.
  - **Unprocessed audio:** desktop Chromium honours the constraints. A test page is live at https://bingsubandit.github.io/scratch-pages/vocalotl/mic-test/. Device results so far (2026-12-12, `spikes/raw-audio/device-results/`):
    - **Raw capture is honoured** on Mac Chrome 158, Mac Safari 26.6 and iPhone Safari (iOS 18.7, Mic Mode Standard): full band, no gating, no flattening. The browser defaults process the audio in every case: Chrome low-passes at about 12 kHz and suppresses noise; Safari's echo-cancel path changes the gain.
    - **iPhone Mic Mode Voice Isolation processes even the raw capture,** invisibly to the page. Its signature: digital zero above about 15 kHz and a floor about 20 dB lower. The app must detect it and ask for Standard. Wide Spectrum is greyed out for Safari.
    - **macOS Mic Mode does not reach a raw Chrome capture** (assumption accepted by the owner).
    - **Raw iPhone levels are low** (voice peak about -41 dBFS), so the app needs a level check.
    - **Still to test:** Bluetooth earbuds, Android.
  - **Decision (owner, 2026-12-12): check every recording, never trust a device list.** What reaches the app depends on the mic, the room, the OS mode and the browser, so the device results above are evidence for the checks, not a support list.
    - **Before the first reading of each session, a short audio check:** a few seconds of silence plus a sustained vowel.
    - **The same checks run on every recording afterwards:**
      - level and clipping;
      - noise floor and signal-to-noise ratio;
      - gating, where the silence drops out;
      - automatic gain, where loudness is flattened or the floor pumps;
      - band limits and low-pass;
      - the Voice Isolation signature.
    - **Each problem gets a plain-language fix,** for example "hold the phone closer", "switch Mic Mode to Standard", "a quieter room would help" or "this headset limits the sound".
    - **Each check's effect on the measurements is stated,** and readings from a flagged recording carry that warning or wider uncertainty.
    - The detectors start from the mic test page's code and move into `crates/dsp` with tests. The thresholds are derived from how much each problem shifts resonance, pitch and weight in the benchmark, not hand-picked.
- **M1:** measurement core plus the measurement validation report (section 5).
  - Provisional estimator: DAP with a per-speaker ceiling.
  - **M1 estimator result (2026-12-12).** See `bench/RESULTS_v2.md`; it was pre-registered in `bench/PREREGISTRATION_v2.md` before scoring.
    - Chosen by the pre-registered rule:
      - DAP order 10;
      - the M0 fit criterion, averaged over the ceiling grid with pseudo-likelihood weights;
      - all vowels;
      - the bootstrap interval inflated by a factor of 1.95, fitted on dev.
    - Synthetic test (VocalTractLab, 120 speakers):
      - slope 0.92 (ideal 1), RMSE 0.037 in log scale;
      - inflated 95% interval coverage 0.94.
      - Fixed ceilings, as in Praat and Acoustic Gender: slope 0.11–0.37, RMSE 0.076–0.098.
    - Real test (LibriSpeech test-other, 30 speakers): within-sex ICC 0.96.
    - WORLD envelope warps are recovered (0.90 reads as 0.913, 1.10 as 1.099). F0 shifts move the estimate by at most 1.8%.
    - **Product constraint:**
      - The smallest detectable change is about 3.0% for one Rainbow reading and about 2.1% for two.
      - The mean training effect is about 5% over 10 weeks (trainability research).
      - So sessions record two readings, or progress is shown as a trend across sessions.
    - Methods not chosen:
      - Method A (ceiling proportional to s) is dropped: its fixed-point iteration is unstable under intonation and voice-quality variation.
      - "Drop close vowels" was more accurate on test (RMSE 0.019) but missed the pre-registered consistency margin on dev. It can compete again only on fresh test data.
  - M1 starts with three tasks:
    1. a sound ceiling-selection method, and a realistic (articulatory-synthesiser) benchmark that measures bias and consistency together;
    2. the Rust/WASM measurement-core crate;
    3. hardening the aligner for noise, devices, the Rainbow Passage and per-phone confidence.
- **M2:** cue extraction over the open datasets; licence review; reference voice set.
- **M2 data validation (added 2026-12-12; runs after extraction, before any fitting, on training folds only):**
  - **Alignment:**
    1. agreement with MFA on 200 random utterances per corpus;
    2. an acoustic vowel-label check on every token: does a token's formant pattern, scaled by the speaker's s, match its label better than the other vowels'? This gives a mismatch rate per corpus and per speaker;
    3. split-half reliability of every cue per corpus;
    4. a locked human-labelled aligner test. The research is running; candidates are Buckeye and the L2-ARCTIC annotated subset.
  - **Pitch:**
    - octave-jump and creak rates per speaker;
    - a second pitch tracker on a sample, to compare F0 median and p90.
  - **Resonance:**
    - plausible range of s and width of its likely range, per corpus;
    - a second formant method on a sample.
  - **Failure bias:** whether utterances that fail or are dropped differ by gender label, pitch or corpus. Losing high voices more often would bias the model.
  - **Channel and corpus shift:**
    - a band-limit detector on every file, catching upsampled phone audio and MP3 low-passes;
    - per-corpus noise, clipping and /s/ edge fraction;
    - how far each cue's distribution, within a gender label, shifts between corpora. A large shift is a channel effect the model must absorb, for example with a corpus term.
  - **Labels:**
    - Common Voice client_ids with conflicting gender values;
    - LibriSpeech against LibriTTS-P listener judgements, inside the training fold only;
    - the label-noise rate per corpus as an input to the model's flip term.
  - **Leakage:** duplicate speakers within and across corpora, found by speaker-embedding similarity, must not straddle a train/test split. Common Voice users may hold several client_ids.
  - **Wrong or multiple speakers:** speaker-embedding consistency within each speaker id.
  - **Coverage:** speakers and speech minutes by label, pitch band, accent and age where known.
  - **Outcome:** a report in `data/validation/`. Exclusions and down-weights are decided by stated rules before M3 and reported with their counts.
- **M2 data validation result, LibriSpeech and VCTK (2026-12-12, `data/validation/README.md`):**
  - Alignment against MFA: 95.0% and 94.5% of vowel midpoints agree.
  - Split-half reliability of s: 0.991 and 0.998.
  - Gross pitch errors against Praat: 2.4%.
  - s is the same across corpora; the /s/ cues, voiced fraction and hull area are not.
  - Label flips: about 1%.
  - ECAPA finds 33 duplicate-speaker pairs; 14 straddle dev and test. 11 speakers hold more than one voice.
  - **Lead decisions** (made without reading any test-fold cue):
    1. **Duplicates:** pairs at ECAPA cosine 0.758 or above (the equal-prior Bayes point) form duplicate groups.
       - A group that straddles dev and test goes wholly to dev; test loses at most 14 speakers.
       - Within dev, a group goes wholly into its lowest fold.
       - Any moved speaker leaves the M3b v3 test draw.
       - The splits are regenerated by script with the grouping file; the change is disclosed.
    2. **Wrong or multiple speakers:** all 11 flagged speakers (8 dev, 3 test) are excluded everywhere, including the map.
    3. **/s/ cues** are blanked for band-limited speakers (from the per-speaker sample).
    4. **Vowel-label mismatch:** no hand-set down-weight, because the 0.14 rate is an upper bound inflated by natural vowel overlap. It is kept as a reported covariate.
    5. **Label noise:** a flip prior of about 1% in the model. No manual review of low-posterior speakers, since that would select on the outcome.
    6. **Quality:** no exclusion by quality; inverse-variance weights from the s interval instead.
    7. **Corpus terms** for the /s/ cues, voiced fraction, hull area and F0 SD; none for s.
- **M3:** core prediction model and challenger; build and register the evaluation suite; score both once.
- **M3b, formant and resonance improvement round (queued 2026-12-12, owner's request; starts after the M3 core fit):**
  - **Research first, by the researcher agent:** a conclusion and a plan, no code. It covers two kinds of change.
  - **Methods that need no ceiling guess,** or a better design of our own. Candidates to assess, not decisions:
    - **Estimating the scale s directly from the whole spectral envelope.** Scaling the tract is a shift on a log-frequency axis, so s can be found by matching the envelope to vowel templates. Vocal tract length normalisation in speech recognition (maximum-likelihood warp factors) is the established version of this, and it never picks formant peaks.
    - **Envelope methods that use only the harmonics,** a better fit at high pitch: true-envelope, cepstral smoothing, harmonic-sampled fits.
    - **Formant trackers that follow tracks over time** (Kalman or HMM state-space trackers) instead of re-picking peaks frame by frame.
    - **Neural formant trackers.**
    - **Analysis by synthesis** with a vocal tract model.
  - **The weak links we know about:**
    - close vowels ("ee", "oo");
    - high pitch (sparse harmonics);
    - breathy and nasal voices;
    - phone channels and noise;
    - the formant correction behind the weight measures (H1*-H2* is 4-10 dB off at 150-300 Hz with tracked formants);
    - a personal baseline across sessions.
  - **Evaluation:**
    - the same VocalTractLab benchmark, plus the real-voice consistency and warp tests;
    - selection on dev data only;
    - pre-registration before scoring;
    - fresh test seeds, scored once.
  - The "drop close vowels" result (RMSE 0.019 on the v2 test) counts as a lead only. It needs fresh data to be adopted.
  - **Research result and lead decisions (2026-12-12, `docs/research/m3b-formant-plan.md`):**
    - **Shortlist:**
      1. HSTW (harmonic sliding-template warp): a maximum-likelihood log-frequency warp of harmonic amplitudes against per-vowel templates, with no ceiling and no peak picking;
      2. precision-weighted fusion of HSTW and m0avg;
      3. token weighting by stress, aligner confidence and consonant context;
      4. multi-frame DAP as a fallback.
    - **Rejected:** Kalman trackers, neural trackers, tube analysis-by-synthesis, true-envelope peak picking.
    - **Selection rule (lead decision):** a method qualifies if (i) its real within-sex ICC is non-inferior to m0avg, (ii) the upper bound of its SDC difference is at most +0.5 points, (iii) its WORLD warp slope is within 0.03 of 1, and (iv) its synthetic dev RMSE is non-inferior to m0avg (upper bound at most +0.005). Among qualifiers, choose the lowest detectable true change, SDC / slope, on dev.
      - Why: SDC / slope is the change the product can actually detect, and it combines the bias-versus-repeatability trade.
    - **Versioning (lead decision):** every stored reading records its method version. Recordings stay on the device, so a method change recomputes old sessions. Where audio is gone, the trend shows a marked break.
    - **Dev result (2026-12-12, `bench/DEV_M3B.md`, pre-registered in `bench/PREREGISTRATION_v3.md`):**
      - HSTW halves the synthetic RMSE (0.0155 against 0.0337) and the per-vowel error for close vowels, and removes the F0 bias (+0.003 against +0.037).
      - Fusion of HSTW and m0avg gives the best real SDC (1.98% against 3.35%) and cross-session SDC (4.27% against 5.65%).
      - Token weights add nothing. A minimum vowel length of 40 ms beats 80 ms.
    - **Lead decision on criterion (iii), 2026-12-12, made on dev only, before any test data was generated:**
      - The absolute band "WORLD warp slope within 0.03 of 1" fails for every method, the baseline included (m0avg 0.899, HSTW 0.960, fuse 0.924), so it cannot separate methods.
      - WORLD's envelope warp is also not an exact tract scaling, so an absolute band on it was not well founded.
      - (iii) becomes non-inferiority to m0avg: the lower bound of the warp-slope difference must be at least -0.03.
      - Result on dev: fuse and HSTW are carried to the test; the selection quantity SDC/slope is 2.21 for fuse and 3.08 for HSTW.
      - The minimum token length becomes 40 ms for every method.
    - **Fresh test, drawn and committed before any computation:**
      - synthetic v3: a new seed, plus a stress arm for phone channel, breathiness and nasal voice;
      - real: about 40 LibriSpeech speakers with at least 2 chapters, and about 30 Common Voice speakers with clips from at least 2 dates, all from M3 dev fold 4 and not among the 172 speakers already used.
- **Aligner against human labels (locked, scored once 2026-12-12, `eval_human/RESULTS.md`):**
  - **Primary result:** vowel midpoint inside the right vowel slot on clean TIMIT, 94.3% [93.4, 95.3]. That's below the pre-registered 95% bar, so decision rule 1 applies: vowel-interval work on non-locked data, folded into M3b.
  - **Breakdowns:**
    - MFA scores 95.7% against the same human labels.
    - The MFA-based figures were optimistic by 2.5 points on vowel midpoints and 8 points on boundaries within 20 ms.
    - By F0 band: 94.4% (0-150 Hz), 95.2% (150-200 Hz), 92.7% (200 Hz and up).
    - Pitch-shifted TIMIT shows no drop at +8 semitones (93.9%).
    - Simulated phone chain: 91.2%.
    - Hillenbrand /hVd/ words: 100% for men, women and children.
  - **Weakest vowels:** reduced ih, ah and er.
  - **Lead to test in M3b, on dev data only:** leave unstressed and reduced vowels (CMUdict stress 0) out of the resonance pooling, or down-weight them.
- **M4:** web app with map, recording flow and live exercises.
  - **Stack and design system (lead decision, 2026-12-12):**
    - Vite + TypeScript (strict) + Svelte 5, built as a static site for GitHub Pages.
    - AudioWorklet for capture and live meters; the Rust crates run as WASM in a Web Worker.
    - The map is drawn in SVG with d3-scale; storage is IndexedDB via `idb`; tests are Vitest and Playwright.
    - The design system is our own, in `app/src/design/`:
      - tokens for colour, type, spacing and radius, in light and dark;
      - WCAG AA contrast, mobile-first, touch targets of at least 44 px;
      - no pink/blue gender coding: map groups are told apart by marker shape and labels;
      - headless Bits UI primitives styled with our tokens;
      - short copy (owner, 2026-12-12): each result is its value with its range plus at most one sentence; explanations go behind a "How are these measured?" disclosure.
      - charts follow the dataviz procedure: colour plus shape for groups (no pink/blue), a legend, hover or tap tooltips, and both uncertainties shown for the user's point.
    - Why: small bundle and cheap reactivity for live meters on phones; the custom pieces (map, meters, audio checks) gain little from a pre-styled kit.
  - **Design v3 approved by the owner (2026-12-13):**
    - The mockups and design system in `docs/design/` are approved.
    - Owner answers: lagoon cyan replaces violet as the accent; the Practice tab shows "Soon"; the result labels "Female range / Between groups / Male range" are kept.
    - "New recording" replaces "Record again". No AI art.
    - Build order, one screen at a time against the mockups, each checked side by side, with critique and accessibility checks, before the next:
      1. foundation;
      2. Home;
      3. sound check and reading;
      4. result and session page;
      5. map;
      6. Progress;
      7. Settings.
- **M5:** shifted demos and next-step suggestions.
- **M6:** progress history and sync.

## Open items

- Licences of LibriSpeech, VCTK and Common Voice for redistributing audio clips (as opposed to only extracting measures from them).
- Full texts and per-speaker tables of the published studies.
- Whether the authors of Liebig et al. 2022 or Doukhan et al. 2023 would share audio for testing only (optional, later).
- Validated acoustic definition of "vocal weight" (the evidence is thin).
- Whether iOS Safari honours raw-capture constraints.
- Backlog (UI): highlight the sentence being read on the reading screen (the approved mockup draws it). It needs live alignment of the incoming audio to the passage; the aligner currently runs only on the finished take, so the screen shows the plain passage.

## Key sources

- Hillenbrand & Clark 2009, doi:10.3758/APP.71.5.1150
- Skuk & Schweinberger 2014, doi:10.1044/1092-4388(2013/12-0314)
- Pernet & Belin 2012, doi:10.3389/fpsyg.2012.00023
- Gelfer & Bennett 2013, doi:10.1016/j.jvoice.2012.11.008
- Gelfer & Schofield 2000, doi:10.1016/S0892-1997(00)80092-2
- Leung, Oates & Chan 2018, doi:10.1044/2017_JSLHR-S-17-0067
- Leung et al. 2021, doi:10.1044/2021_JSLHR-20-00747
- Dahl & Mahler 2020, doi:10.1016/j.jvoice.2019.05.012
- Kawitzky & McAllister 2020, doi:10.1016/j.jvoice.2018.07.017
- Shadle, Nam & Whalen 2016, doi:10.1121/1.4940665
- Mehta, Rudoy & Wolfe 2012 (KARMA), doi:10.1121/1.4739462
- Barreda 2021 (Fast Track), doi:10.1515/lingvan-2020-0051
- Reby & McComb 2003; Pisanski et al. 2014, doi:10.1016/j.anbehav.2014.06.011
- Jannetts et al. 2019, doi:10.1111/1460-6984.12457
- Doukhan et al. 2023, arXiv:2404.15176; Netzorg et al. 2024, arXiv:2407.07235
