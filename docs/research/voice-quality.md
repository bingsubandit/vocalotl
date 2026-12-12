# Voice quality: weight, falsetto and register breaks, roughness and creak (2026-12-12)

Researcher's report for the lead. Question: how vocalotl should measure voice quality from consumer audio (phones, laptops, browser capture). Three qualities are covered:

- **vocal weight:** the heavy or pressed to light or breathy continuum;
- **falsetto and register breaks;**
- **roughness:** creak or vocal fry, hoarseness and irregular phonation.

For each one the report gives the physiology, its link to perceived gender and to strain, measures that hold up on phones, thresholds and models, data, product use and how to validate.

Conventions:
- Evidence grades follow `resonance-trainability.md`:
  - **[strong]** replicated or large-n;
  - **[moderate]** one decent study;
  - **[weak]** case study, abstract only, secondary source, or our own reasoning;
  - **[none]** no usable evidence found.
- "Abstract only" means the full text was not read.
- DOIs marked "(not re-checked)" are cited from memory and were not opened in this session.
- "Same-device baseline" means a difference against the user's own earlier recording on the same device and in the same setup (`docs/plan.md` §1, Weight).

## 0. Summary

1. **"Weight" is two physiological controls on one acoustic axis.**
   - Heavy vs light is mainly the *vertical thickness* of the vibrating fold, set by the thyroarytenoid against cricothyroid balance. It shows as the closed quotient.
   - Pressed vs breathy is *adduction or medial compression*.
   - Both move low-frequency spectral tilt (H1\*–H2\*) in the same direction. A single tilt number therefore cannot tell "heavy" from "pressed", or "light" from "breathy".
   - Adding a periodicity or noise measure (CPPS) separates breathy (noise up) from light (noise not up). An irregularity measure separates rough from breathy.
   - **Recommended weight set:**
     - H1\*–H2\* (Iseli–Alwan corrected) as the primary measure;
     - H2\*–H4\* as a second tilt component;
     - CPPS as the noise and periodicity axis;
     - all shown as change against a same-device baseline **at matched F0 and level**.
   - Glottal inverse filtering (IAIF, NAQ, QOQ) stays a research track. No evidence shows it survives phone capture, and it degrades at the high F0 our users target [none for phones].
2. **Same-device baselines help but are not enough on their own.**
   - Penney et al. 2021: inter-device differences in H1, H2, H1–H2, CPP and HNR are often *signal-dependent slopes*, not constant offsets, so a difference does not fully cancel them.
   - H2–H4 was the most device-robust tilt measure.
   - Also, H1 sits at F0. When the user raises pitch (the point of training), H1 moves along the device's low-frequency roll-off, so "same device" is not "same response".
   - Therefore model the user's measures as a function of F0 and level within the session, and report the change at matched F0 [moderate for the device facts; weak (reasoning) for the remedy].
3. **Falsetto (M2) vs modal (M1) in speech-range F0:**
   - No validated speech classifier exists [none].
   - The physiology is clear [strong]:
     - M2 has thin, cricothyroid-dominated folds, a high open quotient and steep tilt;
     - flow-glottogram closed quotient, H1–H2 and NAQ track listeners' register judgements (Salomão & Sundberg 2008);
     - some tones are ambiguous ("mixed").
   - **Recommendation:** a per-user register map from a slow pitch glide:
     - break = a change point in F0 (a jump) together with a change point in H1\*–H2\*/H2\*–H4\*;
     - from the glide, train a *per-user, per-device* two-class discriminant (M1 vs M2) on the user's own labelled glide frames;
     - use it to give a falsetto likelihood per utterance.
   - This avoids cross-device thresholds entirely.
4. **Creak:**
   - Use the established Kane–Drugman features (resonator H2–H1, LP-residual peak prominence) plus Ishi's power-peak and periodicity features in a small MLP. Drugman, Kane & Gobl 2014 report frame F1 from 0.57 for their worst speaker, leave-one-speaker-out.
   - Alternatives: creapy (random forest, recall 0.79 men, 0.60 women); DeepFry (CNN).
   - All are cheap enough for real time in WASM except the CNN, which can run per utterance.
   - Creak frames must also be **excluded from F0 and weight statistics**: today's tracker floor is 60 Hz (`crates/dsp/src/f0.rs:10`), so creak becomes octave errors or "unvoiced" and biases F0 median and range downwards.
5. **Roughness and hoarseness:**
   - Jitter and shimmer are out: cycle-level timing and amplitude are destroyed by phone processing, noise and compression (Jannetts et al. 2019) [moderate].
   - Use instead:
     - CPPS (the best single acoustic correlate of dysphonia severity: Maryn et al. 2009 meta-analysis);
     - a subharmonic-to-harmonic ratio (SHR, Sun 2002);
     - the creak posterior;
     - F0-track irregularity.
   - All are judged as **change against the same-device baseline on a fixed "voice check" task**, never against clinical cut-offs. Murton et al. 2020 Praat cut-offs (14.45 dB vowel, 9.33 dB Rainbow Passage) are instrument-specific.
6. **Perception (gender):** voice quality is a weak, F0-dependent cue.
   - Synthetic laryngeal manipulations (Zhang, Zhang & Kreiman 2022; 11 listeners): standardised coefficient F0 0.753 vs H1–H2 0.114. Spectral shape mattered mainly at intermediate F0. Vocal-fold *thickness* had the largest physiological effect on the gender score (η² = 0.147).
   - Rosi & McGettigan 2025 (review of 45 studies, 2020–2025): F0 and formants dominate. Breathiness has mixed effects. H1–H2 appears in no study's list of significant predictors of perceived gender. CPPS results are mixed.
   - Breathy female samples were rated more feminine (Van Borsel et al. 2009) [moderate].
   - Creak carries social stereotypes (Yuasa 2010; Anderson et al. 2014), but its claimed rise among young women is unconfirmed (Dallaston & Docherty 2020).
   - No experiment tests why falsetto sounds unnatural in speech [none]. Mechanistic explanation in §2.3.
7. **Gender model (plan §2):**
   - Do **not** put absolute weight measures into the v1 core posterior. The training corpora differ in microphone, so device bias would be learnt as a gender or dataset signal.
   - Instead use one of two options:
     - (a) an errors-in-variables term that inflates each voice-quality cue's variance by the measured device-shift distribution, so the posterior down-weights it by itself;
     - (b) leave it out of the posterior and use it only as a training cue.
   - Ship (a) only if it improves held-out log loss and calibration (pre-registered ablation).
   - Creak exclusion from F0 statistics goes in regardless.
8. **Product:**
   - Live meters: F0 with the user's break zone marked, a smoothed weight meter (ΔH1\*–H2\* vs own baseline at matched F0), and a creak light.
   - Per-utterance readouts: weight set, CPPS, creak %, falsetto likelihood, irregularity, each with a CI and a "within noise" band (MDC).
   - Warnings come from **persistence and irregularity, not from breathiness**, and from self-report (effort or fatigue items). They point to rest or to a voice professional and never diagnose.
   - Hoarseness lasting more than 4 weeks: recommend seeing a clinician (AAO-HNS guideline, Stachler et al. 2018).

## 1. Physiology and terms

### 1.1 The phonation continuum (breathy, modal, pressed)

- **Phonation types** are classically ordered by glottal aperture (Gordon & Ladefoged 2001, doi:10.1006/jpho.2001.0147, not re-checked):
  - breathy: folds abducted, incomplete closure, aspiration noise;
  - modal;
  - creaky or pressed: adducted, constricted, long closed phase.
- **Sundberg's singing terms** (breathy, flow, neutral, pressed) order the same axis by adduction and subglottal pressure. The Phonation Modes Dataset (Proutskova) uses those four labels.
- **Acoustics** [strong]:
  - breathy voice has a strong fundamental relative to higher harmonics (high H1–H2, H1–A1, H1–A3) and added noise (low CPP or HNR);
  - pressed voice has the reverse.
  - Hillenbrand, Cleveland & Erickson 1994 (doi:10.1044/jshr.3704.769, not re-checked) found cepstral peak prominence the best single correlate of perceived breathiness.
  - Garellek's review ("The phonetics of voice", Routledge Handbook of Phonetics 2019) describes the multi-dimensional psychoacoustic model: H1–H2, H2–H4, H4–H2k, H2k–H5k plus noise (Kreiman et al. 2014, Loquens, doi:10.3989/loquens.2014.009, not re-checked).
- **Women vs men:**
  - Female voices are on average breathier: more posterior glottal gap, higher H1\*–H2\*, more aspiration noise.
    - Klatt & Klatt 1990, doi:10.1121/1.398894;
    - Hanson 1997, doi:10.1121/1.417991;
    - Hanson & Chuang 1999, doi:10.1121/1.427116;
    - Södersten & Lindestad 1990, doi:10.1044/jshr.3303.601;
    - Iseli, Shue & Alwan 2007, doi:10.1121/1.2697522.
  - The overlap is large [strong for direction; magnitudes not re-checked here].

### 1.2 Registers: M0, M1, M2

- **Definition:** registers are *laryngeal vibratory mechanisms*, M0 to M3 (Roubeau, Henrich & Castellengo 2009, J Voice 23:425, doi:10.1016/j.jvoice.2007.10.014, not re-checked; Henrich 2006):
  - **M0 (vocal fry, pulse register):**
    - very short, thick, slack folds;
    - long closed phase;
    - F0 often below about 70 Hz, irregular;
    - sometimes double or multiple pulsing.
  - **M1 (modal or chest):**
    - thyroarytenoid (TA) active;
    - the folds vibrate over their full vertical thickness;
    - closed quotient relatively high and rising with loudness.
  - **M2 (falsetto in men; "head" in women):**
    - cricothyroid (CT) dominant;
    - only the thin cover vibrates;
    - open quotient high and governed by F0 rather than loudness (Henrich et al. 2005, JASA 117:1417);
    - closure often incomplete, so steeper tilt, a stronger fundamental and more noise.
- **Overlap:** M1 and M2 overlap over a wide F0 range. Many speakers can produce the same F0 in either mechanism; the switch between them is the "break" or "flip".
  - For assigned-male-at-birth voices, the overlap region often lies near the F0 targets of feminization training. That is our reasoning from typical speech F0 targets; we found no measured distribution of break F0 in trans speakers [none].
- **Register perception** (Salomão & Sundberg 2008, JASA 124:546, doi:10.1121/1.2924134, not re-checked) [moderate]:
  - Expert votes for "modal" rose with flow-glottogram closed quotient and fell with H1–H2 and NAQ; closed quotient was the strongest correlate.
  - Some tones could not be classified as either. Classification into two registers is therefore not always possible: "mixed" or "light M1" exists.

### 1.3 "Vocal weight" in trans voice teaching

- **Community usage** (TransVoiceLessons by Zheanna Erose, community wikis, the Hum guide at https://hum.lgbt/learn): weight is a percept of "heaviness, fullness or buzz" separate from pitch. It is described as "how much of the vocal folds vibrate", vibratory mass, or open or closed quotient.
  - The wiki we read (https://totalchaos05.github.io/TransVoice-Wiki/wiki/pages/vocal-weight) cites no sources. It explicitly separates weight from breathiness: breathiness "hides" buzz but does not lower weight.
  - **Kim & Ichikawa: no such source found** (searched; the nearest hits were unrelated).
- **Research usage:** Netzorg et al. 2023 (arXiv:2310.02497) added "gendered perceptual qualities" including weight to CAPE-V-style ratings, describing weight as vibratory mass that correlates with open quotient and spectral slope.
  - A secondary summary reports that expert agreement was lower for weight than for resonance (agreement statistics not read) [weak].
- **Mapping to physiology** [moderate, via simulation]:
  - Community "weight" is closest to **medial-surface vertical thickness** (more TA, a longer closed phase, lower H1–H2).
    - Zhang 2016 review, "Mechanics of human voice production and control", JASA 140:2614, doi:10.1121/1.4964509, not re-checked;
    - Zhang, Zhang & Kreiman 2022: in their simulations thickness had by far the largest effect on H1–H2 (η² = 0.181) and on perceived gender (η² = 0.147), while glottal angle (adduction) moved F0 but barely H1–H2.
  - "Light" in teaching = thin-fold M1 (or a mixed setting), not M2.
  - "Breathy" = abduction or a posterior gap (adduction axis).
  - "Pressed" = high medial compression (adduction axis, other end).
  - So weight and pressedness both lower H1–H2: a heavy voice and a pressed voice look alike in tilt. They differ in effort, in level and (often) in noise and F0 dynamics.

### 1.4 Roughness, hoarseness, strain

- **Roughness** (GRBAS "R", CAPE-V "roughness") is perceived irregularity: aperiodic or subharmonic vibration from left–right asymmetry, mass lesions, M0 or creak, or diplophonia.
- **Breathiness** ("B") is turbulence noise from incomplete closure.
- **Hoarseness** is the lay umbrella for both (dysphonia).
- **Creak** has several acoustic kinds; no single property defines it (Keating, Garellek & Kreiman 2015, ICPhS):
  - "prototypical" creak is low F0 + irregular F0 + constriction, but only the first two are needed for the percept;
  - other kinds are constricted but regular, or irregular but not constricted (Garellek's group, 2016 and 2023 follow-ups) [moderate].
- **Strain and muscle tension dysphonia (MTD)** sit within "vocal hyperfunction" (Hillman et al. 2020, AJSLP 29:2254, doi:10.1044/2020_AJSLP-19-00104, not re-checked):
  - phonotraumatic forms (nodules, polyps);
  - non-phonotraumatic forms (primary MTD).
- **Acoustic signs are heterogeneous:**
  - some MTD voices are pressed (low H1–H2);
  - some are breathy (supraglottic or posterior gap);
  - many are rough.
- **Laryngeal height:** a raised larynx and hyoid are associated with MTD (Lowell et al. 2012, doi:10.1002/lary.22482; already in `resonance-trainability.md`). Feminization exercises raise the larynx, which is the reason for the strain concern; there are no injury data [weak].
- **Relative fundamental frequency (RFF)**, the F0 of the voicing cycles next to a voiceless consonant, is lower in hyperfunction (Stepp, Hillman & Heaton 2010, JSLHR, not re-checked; Stepp lab, https://sites.bu.edu/stepplab/research/rff) [moderate].

## 2. Perception

### 2.1 Weight and breathiness → perceived gender

| Study | Design | Finding | Grade |
|---|---|---|---|
| Zhang, Zhang & Kreiman 2022, Interspeech, doi:10.21437/Interspeech.2022-10815 (full text read) | 1000 synthetic /ɑ/ (3-D fold model, male tract, fold length 17 mm), 11 listeners, M/F/unsure | regression on mean gender score: std. coefficient F0 0.753, H1–H2 0.114 (both significant; H1–H5k also). Physiology ANOVA: thickness η² 0.147, transverse stiffness 0.105, glottal angle 0.071. Mismatch (low F0 + high H1–H2) → "unsure", mainly at intermediate F0 | moderate (synthetic, few listeners, one vowel) |
| Rosi & McGettigan 2025, R Soc Open Sci, doi:10.1098/rsos.251193 (full text read) | review, 45 studies 2020–2025 on gender-diverse voices | F0 strongest; formants key; "breathiness has shown mixed influences"; intensity and CPPS mixed; H1–H2 measured in at least 3 studies, never among the significant predictors listed (their Table 6) | moderate (review) |
| da Cruz Martinho et al. 2024, PLoS ONE, doi:10.1371/journal.pone.0310794 | 47 Brazilian speakers (cis, trans, non-binary), 236 listeners | H1–H2 in no final model; CPPS a predictor only for trans/non-binary counting samples rated by trans/non-binary listeners (β = 0.935, p = 0.003; higher CPPS → more feminine) | weak to moderate |
| Van Borsel, Janssens & De Bodt 2009, J Voice, doi:10.1016/j.jvoice.2007.08.002 | breathy vs normal productions by cis women | breathy rated more feminine (abstract only) | moderate (abstract only; female voices only) |
| Nylén, Holmberg & Södersten 2024, JASA 155:3090, doi:10.1121/10.0025932 | spontaneous speech, LASSO | median F0 primary; other cues needed to explain 87–89% of variance; which voice-quality cues were retained was not read | weak (abstract only) |
| Södersten et al. 2024, J Voice, doi:10.1016/j.jvoice.2024.02.003 | 74 trans women, 8–12 sessions | acoustic changes associated with listener perceptions; voice-quality specifics not read | weak (abstract only) |

**Reading:**
- Voice quality is a secondary cue whose influence is largest when F0 is ambiguous. This is the same conditional structure as formants, and the ideal-listener model (plan §2) would reproduce it if the cue were measured without bias.
- The perceptual evidence for H1–H2 *in real trans voices* is weak to null. Do not promise users that lighter weight will change how they are read; present it as a supporting cue [moderate].

### 2.2 Creak

- **Stereotype:**
  - Yuasa 2010 (American Speech 85:315, doi:10.1215/00031283-2010-018, not re-checked) described creak as a feminine marker among young urban American women.
  - Anderson et al. 2014 (PLoS ONE, doi:10.1371/journal.pone.0097506, not re-checked) found that speakers using vocal fry, especially women, were judged less competent and less hireable [moderate].
- **Prevalence:** a systematic review found only ten studies; claims that creak is rising among young American women are "not empirically confirmed", and prevalence varies by individual and context (Dallaston & Docherty 2020, PLoS ONE, doi:10.1371/journal.pone.0229960) [moderate].
- **For trans users** [weak]:
  - Creak is phrase-final and common in all genders.
  - Clinical guidance for feminization lists "avoiding vocal fry" (UCSF Transgender Care, https://transcare.ucsf.edu/node/581).
  - We found no listener study of creak's effect on the perceived gender of trans voices [none].
  - Measurement matters more here: creak drags measured F0 statistics down. It must not become a "your pitch is low" message.

### 2.3 Why falsetto sounds unnatural in speech

No listener experiment tests this [none]. Candidate mechanisms, from the physiology above [weak, reasoning]:
1. **Steep source spectrum** (high H1–H2, weak upper harmonics) and **added noise** from incomplete M2 closure. Listeners hear "thin, hooty, breathy", unlike cis women, who speak in M1 (Roubeau et al. 2009 report M1 as women's usual speaking mechanism; not re-checked).
2. **Cue mismatch:** falsetto raises F0 but not formant spacing. F0-only shifts mostly fail to change perceived sex (Hillenbrand & Clark 2009, in the plan), so the result sounds like "a man in falsetto".
3. **Reduced dynamics:** in M2, open quotient follows F0 rather than loudness (Henrich et al. 2005), so loudness and emphasis change voice quality less. Intonation near the break risks flips.

Weight training aims at *light M1* (thin folds, closed phase kept), which Zhang 2022's thickness result supports as feminizing.

### 2.4 Strain and vocal health

- Self-taught feminization is reported to carry strain and fatigue risk (UCSF; McAllister et al. 2025, cited in `resonance-trainability.md` §5).
- One cross-sectional study found high dysphonia risk scores but few actual changes (Oliveira et al. 2024).
- No prospective injury data [none].
- Persisting dysphonia: laryngoscopy (or referral) is recommended when "dysphonia fails to resolve or improve within 4 weeks", or at once if a serious cause is suspected (Stachler et al. 2018, AAO-HNSF guideline, doi:10.1177/0194599817751030) [strong, guideline].

## 3. Measures and their robustness on phones and laptops

### 3.1 What device studies show

- **Jannetts et al. 2019** (doi:10.1111/1460-6984.12457; accepted manuscript abstract):
  - Bland–Altman across phone types;
  - mean F0 and CPPS had acceptable random error, but CPPS had significant *bias*;
  - jitter (RAP) and shimmer random error was "problematic" [moderate].
- **Penney, Gibson, Cox, Proctor & Szakay 2021** (Interspeech, doi:10.21437/Interspeech.2021-729; full text read):
  - Setup: 4 devices recorded simultaneously (iPhone SE, Galaxy S8, MacBook Pro via a Chrome web recorder, Dell) against a Zoom H6. VoiceSauce measures, uncorrected harmonics.
  - Differences per measure:
    - F0: no device differed;
    - H2–H4: only the Dell differed;
    - H1: higher on all devices;
    - CPP and all HNR bands: lower on all devices;
    - H1–H2 offsets 0.79–1.66 dB, direction inconsistent;
    - H2k: 2.6–7.8 dB.
  - **Crucially, the differences were better explained by amplitude-dependent slopes than by offsets**, consistent with dynamic processing (compressors) in the device chain [moderate; one lab, one room].
- **AVQI on phones** (Uloza and colleagues, e.g. PMC10299199, 2023): correlation with a studio microphone r ≈ 0.99, AUC 0.83–0.86. However, cut-offs were *device-specific* (about 5.6–6.0). Mostly one group, no independent replication [weak to moderate].
- **Implication:**
  - A fixed device response cancels in a same-device difference; a level-dependent or F0-dependent response does not.
  - Two of our user's training moves change exactly those: louder or softer, and higher F0.
  - Also, the browser path must disable AGC, noise suppression and echo cancellation (plan §1). iOS Safari compliance is still open (plan "Open items").

### 3.2 Weight and phonation measures

| Measure | What it indexes | Phone robustness | Recommendation |
|---|---|---|---|
| **H1\*–H2\*** (Iseli & Alwan 2004 correction for F1/F2 and bandwidths; Iseli, Shue & Alwan 2007) | open quotient or thickness; breathy↔pressed | H1 sits at F0, on the device's low-frequency roll-off; raw H1–H2 offsets of 0.8–1.7 dB between devices, signal-dependent (Penney). The correction needs formants and bandwidths: our DAP formants exist; bandwidths from LPC poles or the Hawks & Miller formula | **primary**, as a within-user change at matched F0 and level |
| **H2\*–H4\*** | mid-low tilt (a separate dimension in Kreiman's model) | the most device-stable tilt measure in Penney (1 of 4 devices differed) | **secondary**; a robustness check on H1\*–H2\* |
| **H1\*–A1\*, H1\*–A3\*** | broader tilt; A3 relates to closing abruptness | A1 and A3 depend on formant estimation; above about 2 kHz, device and room colour grow (H2k offsets 2.6–7.8 dB) | per-utterance only, same device; not live |
| **Alpha ratio, Hammarberg index** (eGeMAPS, Eyben et al. 2016, doi:10.1109/TAFFC.2015.2457417, not re-checked) | broadband tilt | depend strongly on device colour and loudness; no device study for these specifically | do not use for weight; record as a covariate |
| **CPPS** | periodicity plus noise (breathiness, roughness); best overall-dysphonia correlate (Maryn et al. 2009 meta-analysis, JASA 126:2619, not re-checked) | biased on phones (Jannetts; Penney: lower on every device); depends on SPL and F0 (Brockmann-Bauser et al. 2021, J Voice 35:411, abstract) and on reverberation and noise | **noise axis**, within user, at matched level and F0; no clinical cut-offs |
| **HNR (Praat)** | noise | lower on every device in every band (Penney) | redundant with CPPS; drop |
| **IAIF/QCP → NAQ, QOQ, flow H1–H2** (Alku 1992; Alku, Bäckström & Vilkman 2002, doi:10.1121/1.1490365; review Alku 2011, doi:10.1007/s12046-011-0041-5; not re-checked) | closed quotient and pressedness, the closest to the physiology of weight | inverse filtering assumes a linear-phase, low-frequency-flat recording. Phone MEMS microphones high-pass and devices process dynamically. Inverse filtering also degrades at high F0 (sparse harmonics: the same problem as LPC formants). **No phone validation found** [none] | research track: test on bench synthesis and device re-recordings before any UI use |

**Remedy for the F0 and level confounds** (reasoning, to be validated):
- In each session, fit a per-user robust regression over voiced vowel frames, with vowel identity from the aligner:
  - `y = a + b·F0_st + c·level_dB + vowel effects`, for y ∈ {H1\*–H2\*, H2\*–H4\*, CPPS}.
- Report the change in `a` (or the predicted y at a reference F0 and level taken from the baseline session).
- The baseline session's slope `b` already contains the device's response at the relevant H1 frequencies. Comparing at a matched F0 removes the "pitch moved H1 along the roll-off" artefact.
- Show a change only above the MDC95 (1.96·√2·SEM from same-day repeats), as for `s`.
- Level is relative dBFS (absolute SPL is unknown on phones). Ask for a constant mouth-to-microphone distance; the input-quality checker should flag large level jumps.

### 3.3 Falsetto and register breaks

- **Physiological markers of M2** [strong]: higher open quotient, lower closed quotient, steeper tilt, often more noise (Henrich 2005; Salomão & Sundberg 2008).
- **Acoustic proxies** [moderate]:
  - higher H1\*–H2\* and H2\*–H4\* at the same F0;
  - lower CPPS;
  - a step at the break.
- **Published classifiers** are for *singing* (SVM/CNN head vs chest register; for example a reported >93% for female singers in a secondary source; not read) [weak]. **No speech-range M1/M2 classifier with a published evaluation was found** [none].
- **Break detection in a glide:**
  - The F0 track in semitones is piecewise smooth, with a jump and often a short voice break or aperiodic stretch at the flip. The tilt measures change by steps at the same time point.
  - Use a standard change-point model (piecewise-linear F0 in semitones plus piecewise-constant H1\*–H2\*, segments chosen by BIC or Bayesian online change-point detection) rather than a hand threshold.
  - A break is a joint change point where the F0 residual jump exceeds k·σ of the glide's own smooth residual and the tilt step agrees in sign (up the glide: tilt up).
  - Record the hysteresis (break F0 going up vs down).
- **Per-user M1/M2 discriminant:**
  - The glide's frames below and above the break are labelled data from this user on this device.
  - Fit a two-class Gaussian discriminant (LDA or QDA on H1\*–H2\*, H2\*–H4\*, CPPS, F0_st) restricted to the overlap zone.
  - Apply it to speech frames to give a falsetto posterior.
  - Calibrate it on repeat glides (split-half within the session); report "uncertain" when the classes do not separate (AUC < 0.7 on the held-out glide; this number is a placeholder to be pre-registered).
  - This is self-supervised and needs no cross-device threshold [weak: design, untested].

### 3.4 Creak and roughness

**Creak detectors:**
- **Ishi et al. 2008** (IEEE TASLP 16:47, doi:10.1109/TASL.2007.910791, not re-checked): power-peak (PwP) and intra-frame periodicity (IFP, IPS) features.
- **Kane, Drugman & Gobl 2013** (CSL 27:1028, doi:10.1016/j.csl.2012.11.002, not re-checked): resonator H2–H1 and LP-residual peak prominence.
- **Drugman, Kane & Gobl 2014** (CSL, doi:10.1016/j.csl.2014.03.002; arXiv:2006.00518, full text read):
  - Data: 11 speakers in 4 databases (ARCTIC US male read, Swedish, US conversational, Japanese conversational), hand-labelled following Ishi.
  - Most informative features: H2–H1 (relative intrinsic information about 0.35) and peak prominence (about 0.27); MFCCs about 0.04.
  - An ANN on the Kane–Drugman (KD) features beat a decision tree in 21 of 22 comparisons. KD + Ishi features was best overall.
  - Worst speaker F1 = 0.57, attributed to microphone bumps.
  - Ishi's features gave many false positives for a very low-pitched male (about 80 Hz).
  - Decision threshold about 0.3 for all speakers.
  - Leave-one-speaker-out throughout [moderate].
- **creapy** (Paierl et al., ICPhS 2023; TU Graz GitLab): random forest, Austrian German conversation (GRASS), recall 0.79 men, 0.60 women [moderate].
- **DeepFry** (Chernyak et al., Interspeech 2022, arXiv:2203.17019; code and pre-trained models at github.com/bronichern/deepfry, licence not checked): CNN on raw audio, American English; the training data appear unreleased [moderate].
- **Phone robustness of any creak detector: not tested** [none]. H2–H1 on the resonator output is again an H1 measure (low-frequency roll-off). The residual peak prominence depends on LP inverse filtering (phase).
- **Our choice:** KD + Ishi features → a small MLP trained by us (do not ship third-party weights without a licence check). Use the posterior both as a meter and as a frame mask.

**Roughness:**
- **Jitter and shimmer:** they need exact cycle boundaries and amplitudes. Phone codecs, AGC or compression, noise and reverberation corrupt both. Random error is problematic (Jannetts 2019), and Fahed et al. caution on HNR and shimmer on mobile devices (secondary) [moderate].
- **Replacements** (all within user, same device):
  - CPPS (overall periodicity);
  - SHR, the subharmonic-to-harmonic ratio (Sun 2002, ICASSP; not re-checked), for subharmonics and diplophonia;
  - the creak posterior;
  - F0-track irregularity: the robust SD of the frame-to-frame semitone change in voiced runs, plus the proportion of voicing dropouts inside vowels;
  - the composite AVQI is an option only with per-device calibration (Uloza; shimmer and HNR inside it).
- **Strain-specific:**
  - RFF uses only F0 around voiceless consonants, so it is plausibly less device-sensitive. Automated microphone RFF accuracy "varies across vocal signals" (Stepp lab), and no phone validation was found [weak for phones].
  - The Rainbow Passage supplies many voiceless-consonant contexts.
  - Research track.

### 3.5 Cost in browser WASM

Estimates, not benchmarked [weak]. Per 10 ms hop at 11–16 kHz:

| Measure | Work per hop | Feasibility |
|---|---|---|
| H1\*–H2\*, H2\*–H4\* | one FFT (already done) + harmonic peak picking + the Iseli correction from the frame's formants and bandwidths | trivial, live |
| CPPS | one extra FFT of the dB spectrum; temporal and quefrency smoothing (`crates/dsp/src/weight.rs` already does this per token) | live is feasible |
| KD + Ishi creak features | resonator filter, a 50 ms autocorrelation, LP residual peak search, plus an MLP with about 1k weights | live |
| SHR | a log-frequency spectrum shift-sum | live |
| F0 irregularity | from the existing tracker | live |
| IAIF | about 3 LPC fits per frame | live is possible |
| GCI detection (SEDREAMS) and NAQ/QOQ | per cycle | per utterance |
| DeepFry-class CNN | — | per utterance |
| Change-point fit on a glide (seconds long) | — | per exercise |

## 4. Data (licences checked where stated)

| Dataset | Content relevant here | Licence (checked how) | Use |
|---|---|---|---|
| **VocalSet** (Wilkins et al. 2018, ISMIR; Zenodo 10.5281/zenodo.1442513) | 20 professional singers (paper: 11 M, 9 F; Zenodo text says 9 M, 11 F), 10.1 h; techniques include **breathy, vocal fry, belt, straight, spoken**; voice types include countertenor. **No falsetto label** (the word does not occur in the paper) | **CC BY 4.0** (Zenodo API `license: cc-by-4.0`; paper footer) | phonation-class development (breathy vs straight vs belt vs fry); use the authors' train/test singer lists; countertenor M2 is unlabelled, so not usable as falsetto truth |
| **Saarbrücken Voice Database** (Zenodo 16874898, 2008 data, deposited by Essen University Hospital) | about 2000 German speakers, healthy and pathological (including functional or hyperfunctional dysphonia); /a i u/ at low, normal and high pitch, plus a sentence | **CC BY 4.0** (Zenodo API) | development of the roughness and irregularity measures and of F0 dependence; never a test set for perception |
| **PVQD** (Walden; Mendeley Data 9dz247gnyb) | 296 voices, /a/ /i/ + CAPE-V sentences, CAPE-V (incl. **breathiness, roughness, strain**) and GRBAS ratings by 3–4 clinicians | **CC BY 4.0** (Mendeley public API) | **locked test**: do our measures track rated breathiness, roughness and strain? Never tuned on |
| **GTSinger** (NeurIPS 2024, arXiv:2409.13832) | 80.6 h, 20 singers; phoneme-level labels for **falsetto, breathy, mixed voice**, pharyngeal, vibrato, glissando; paired technique vs natural takes | **CC BY-NC-SA 4.0** (paper and Hugging Face card) | evaluation of the falsetto discriminant (singing, not speech). Share-alike may bind trained weights; **owner decision** before training on it |
| **Phonation Modes Dataset** (Proutskova 2012) | 1 female singer, about 700 sustained vowels, breathy, neutral, flow, pressed (the author advises not using "flow" for recognition) | **CC BY-NC-SA** (OSF page) | evaluation only (pressed–breathy ordering) |
| Creak-labelled speech | Drugman 2014 sets, DeepFry Nuclear/Prenuclear, GRASS (creapy) | not openly released / unknown | **none usable found**: make our own (§7) |
| Bench synthesis (`bench/vtlgen/gen.py`) | VTL glottis shapes interpolated pressed↔modal↔breathy (`glottis_shape(q)`, `gen.py:69`), aspiration and pressure randomised | GPL-3 tooling, bench only | known phonation ordering at known F0; F0 and level confound tests. VTL 2.4 offers a geometric glottis with double pulsing (creak-like) and a two-mass model (Birkholz 2011, breathy/normal/pressed); not checked in the installed `vocaltractlab-cython 0.0.17`. VTL cannot produce true M2 physiology, so it gives **no falsetto truth** |

**Synthetic voices help with** monotonicity (does the measure order pressed < modal < breathy at every F0?), F0 and level confounds, and device simulation (convolve with measured device responses and add a compressor). **They cannot validate** perception, real M2, or real creak types [weak: reasoning].

## 5. Product

### 5.1 Live meters (AudioWorklet)

- **F0 with a register band:** the user's break zone from the register map, as a shaded band ±1 semitone, plus a "near your flip" cue. No alarm, just a colour.
- **Weight meter:**
  - ΔH1\*–H2\* against the user's baseline *at the current F0* (using the session regression), smoothed over about 300 ms of voiced frames;
  - grey when no baseline exists or when F0 is outside the baseline's F0 range (extrapolation).
  - In fixed-vowel drills the formant correction is nearly constant, so a live uncorrected value is acceptable there; in connected speech use the corrected value.
- **Creak light:** on when the posterior is > threshold for more than 100 ms (threshold set on development data).

### 5.2 Per-utterance readouts (Rainbow Passage and drills)

- Weight set: H1\*–H2\*, H2\*–H4\*, CPPS at matched F0, each as a change from baseline with a CI and an MDC band.
- Creak share of voiced time; falsetto share (from the per-user discriminant); irregularity index (SHR + F0 irregularity).
- A note when creak frames were excluded from the F0 statistics ("12% of voiced time was creak and is not counted in your pitch").

### 5.3 Exercises

- **Register map:**
  - 3 slow sirens up and 3 down on /u/ or a lip trill at about 2 semitones per second, comfortable loudness;
  - output: break F0 up and down with CIs, the hysteresis, and the per-user M1/M2 discriminant;
  - repeat on a second day; report only if the two days agree within MDC (as for the resonance range protocol).
- **Weight drills:** light/heavy contrasts at one fixed pitch (tokens rejected if more than 1 semitone off, as in the resonance range exercise), so tilt changes are not pitch artefacts.

### 5.4 Warnings: rest or see a professional, never a diagnosis

- **Inputs:**
  - (a) a **fixed voice check** at the start of a session: sustained /a/ for 3 s in the user's *comfortable* voice at a comfortable pitch, plus counting 1–10, the same every time;
  - (b) self-report: effort, discomfort and fatigue on short scales. The Vocal Fatigue Index (Nanjundeswaran et al. 2015, J Voice, not re-checked) is a validated questionnaire option; check its licence.
- **Rest suggestion** (same session) when either holds:
  - self-reported effort or discomfort crosses the user's set level;
  - or **irregularity** (SHR, F0 irregularity, creak outside phrase ends) on the voice check rises above MDC against the user's own baseline.
  - CPPS alone never triggers it, because breathy training lowers CPPS legitimately.
- **"See a voice professional"** when either holds:
  - the voice-check irregularity or CPPS stays beyond MDC on most check-ins for 4 weeks (CUSUM-type sequential test over sessions; matches the guideline's 4 weeks);
  - or at once when the user reports red flags (pain, trouble breathing or swallowing, total voice loss, coughing blood; wording to be checked against the guideline).
- **Avoiding false alarms with deliberate breathiness:**
  - Warnings use the voice-check task in the *comfortable* voice, not the training voice.
  - They key on irregularity, not breathiness. Breathiness raises H1\*–H2\* and lowers CPPS but leaves SHR and F0 irregularity near baseline; roughness raises them.
  - Exercises the user marks as "breathy on purpose" are excluded from warning inputs.
  - Persistence across days is required for the referral message.
- **Wording:** "Your voice check shows more irregularity than your usual. Rest your voice; if this lasts several weeks or hurts, see a voice professional (ENT or speech-language pathologist)." Never name a disorder.

## 6. Entering the gender prediction model (plan §2)

- **Device leakage:**
  - The core model is fitted on LibriSpeech, VCTK and Common Voice measured with our pipeline.
  - Absolute H1–H2, CPPS and tilt differ by device and processing (§3.1), and the corpora differ in microphones; Common Voice is a mix of consumer devices.
  - The fitted class-conditional densities would then contain device structure. Any dataset-by-gender imbalance would leak in, and at test time the user's device shift is unknown.
- **Options:**
  - **(b) [recommended v1]:** exclude voice-quality cues from the core posterior. Use them only as training cues (relative). Keep creak-masked F0 statistics in the core.
  - **(a) [candidate, to test]:** include H1\*–H2\* (F0-residualised) and CPPS with an **errors-in-variables** term. Convolve each class-conditional density with a device-shift distribution estimated from simultaneous multi-device re-recordings (our own; Penney's 0.8–1.7 dB offsets for H1–H2 give the order of magnitude). The posterior then weights the cue by its true reliability, with no hand weight.
- **Decision rule (pre-registered):** ship (a) only if, on the held-out whole dataset (plan §2 evaluation 1), it lowers log loss and does not worsen calibration or per-group error compared with (b).
  - Expected effect from the literature: small. Prediction to register: Δ log loss < 0.01 nats per speaker. If larger, suspect leakage (for example, the gap disappears on the held-out dataset).
- **Perception re-runs (plan evaluation 2):**
  - Zhang 2022's synthetic design (F0 × H1–H2 mismatch → "unsure") can be re-synthesised with VTL glottis settings.
  - The model with (a) should show the mismatch ambiguity; the model with (b) cannot.
  - Score once, as a test, never as tuning.
- **Neural challenger:** it will absorb voice quality implicitly, including device artefacts. Plan §2's rule (ship only if it clearly beats the core on the locked tests) covers this.

## 7. Implementation and validation plan

Rules:
- Every choice (features, thresholds, classifier sizes) is made on development splits only.
- The locked test sets are scored once per change and reported as they come out, with predictions written down beforehand.
- Long runs go to GitHub Actions (`.github/workflows/bench-gen.yml`, `bench-real.yml`).

1. **Fix the measurement core** (`crates/dsp/src/weight.rs`):
   - (a) Iseli–Alwan correction for H1\* and H2\* using per-frame DAP formants and bandwidths (bandwidths from the LPC poles; Hawks & Miller as a fallback);
   - (b) add H2\*–H4\*;
   - (c) make CPPS Praat-compatible:
     - check the trend-line range (ours runs from 1 ms to 20 ms with least squares; Praat's `Get CPPS` defaults differ, including a robust fit and a wider range: check);
     - average over all frames, not only voiced ones;
     - validate against Praat (parselmouth, GPL, bench only) on PVQD and SVD audio: target agreement r ≥ 0.95, offset recorded;
   - (d) add the level (dBFS) per frame.
2. **Creak detector:**
   - Implement the KD + Ishi features in Rust and train a small MLP.
   - Development data: our own annotation (step 3, development part) plus VocalSet "vocal fry" vs other techniques, with the authors' train singers.
   - Use the posterior as a frame mask for the F0 summary and the weight measures.
   - Set the F0 floor handling so that creak frames are flagged, not tracked.
3. **Creak annotation set (fresh):**
   - About 40 speakers from open read speech (VCTK, LibriSpeech, Common Voice; licences as in plan M2), 2 annotators, the Ishi/Kane protocol.
   - Report Cohen's κ.
   - Split by speaker into development and **locked test** before any feature work. Pre-register: frame F1 ≥ 0.6 and speaker-level creak-% error ≤ 5 points (placeholders, to be fixed before scoring).
4. **Synthetic checks** (bench, VTL):
   - Sweep glottis q (pressed→breathy) × F0 (100–300 Hz) × level.
   - Required, written before running:
     - H1\*–H2\* and CPPS monotone in q at every F0;
     - the session-regression remedy removes the F0 effect, so that ΔH1\*–H2\* at matched F0 has |bias| < 0.5 dB when only F0 changes by 2–6 semitones;
     - the creak posterior stays low on modal synthesis at F0 ≥ 80 Hz (false-positive rate < 2%).
   - Apply measured device responses and a compressor to the synthesis to test whether within-device *differences* survive.
5. **Device study (fresh recordings):**
   - 10+ speakers recorded simultaneously on 3+ phones, 2 laptops (browser capture with processing off) and a reference microphone (Penney's design).
   - Tasks: the voice check, light/heavy and breathy/pressed contrasts at fixed pitch, a register glide, the Rainbow Passage, deliberate creak.
   - Primary test: Bland–Altman of *within-device differences* (contrast minus baseline) against the reference. Pre-register limits, e.g. ±1 dB for ΔH1\*–H2\*.
   - Secondary: break F0 agreement within ±1 semitone, creak-% agreement, and the device-shift distribution for §6 option (a).
   - This set is a locked test for robustness claims; do not tune on it.
6. **Perceptual-validity test (locked: PVQD):**
   - Correlations with CAPE-V ratings: CPPS vs breathiness and overall severity, irregularity index vs roughness, H1\*–H2\* vs breathiness, any measure vs strain.
   - Score once; report as it comes out. Strain is expected to be poorly predicted [weak prior]; say so in the UI copy if confirmed.
7. **Register map:**
   - Implement the change-point glide analysis and the per-user discriminant.
   - Develop on our own glides (team volunteers with consent).
   - Test on the device-study glides (step 5) and, if the owner allows the licence, on GTSinger falsetto vs natural takes, as a singing proxy only.
8. **Repeatability:**
   - Same-day repeat sessions give the SEM and MDC95 for every readout.
   - Readouts whose MDC exceeds the typical training change are shown as "not yet reliable" rather than shipped.
9. **Gender model ablation (M3):** options (a) and (b) of §6 on the plan §2 evaluation, scored once.
10. **Warnings:**
    - No clinical validation is possible in v1 (no patient data).
    - Ship only the self-report and persistence logic. Measure the false-alarm rate on the device-study speakers' deliberate breathy and fry tasks (pre-register < 5% of sessions triggering a rest suggestion).

## 8. Not checked

- **Full texts not read:** Van Borsel 2009, Nylén 2024, Södersten 2024, Salomão & Sundberg 2008, Henrich 2005 (the M1 and M2 OQ ranges), Roubeau 2009, Keating 2015, Kane 2013, Ishi 2008, Brockmann-Bauser 2021 (magnitudes of the SPL and F0 effects on CPPS), Murton 2020 beyond the abstract, Jannetts 2019 bias sizes, Anderson 2014 and Yuasa 2010 numbers.
- **Not found:** "Kim & Ichikawa" on vocal weight; any listener test of falsetto naturalness in speech; any phone validation of IAIF, NAQ, QOQ, RFF or creak detectors; any open creak-labelled English speech corpus; any measured distribution of M1/M2 break F0 in trans speakers.
- **Licences not checked:** DeepFry code, creapy, COVAREP modules (licence per module), the Vocal Fatigue Index questionnaire, GRASS.
- **VTL:** whether `vocaltractlab-cython 0.0.17` exposes the geometric glottis double-pulsing parameters.
- **WASM timings:** estimates only; not benchmarked.
- **vocalotl CI:** the repo has `bench-gen.yml` and `bench-real.yml` workflows; whether they fit the synthetic glottis sweeps without changes was not checked.
