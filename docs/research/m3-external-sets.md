# M3 external test sets and perception re-runs: fact check before fetch tooling

Researcher, 2026-12-16. Read-only check for `bench/PREREGISTRATION_M3_DRAFT.md` tests 2, 3, 4 and 6 and open item 11.4. No audio was downloaded. I fetched only metadata: release-asset sizes from HTTP HEAD requests, the EARS JSON files, the Speech Accent Archive (SAA) speaker spreadsheet, the PTMV ReadMe, licence files and paper supplements (PDF tables). "UNVERIFIED" marks every point I could not check against a primary source. Licence readings are mine, not legal advice.

## 1. EARS (Expressive Anechoic Recordings of Speech)

**Source and access**
- Repository: https://github.com/facebookresearch/ears_dataset . Paper: Richter et al., Interspeech 2024, https://arxiv.org/abs/2406.06185 . Project page: https://sp-uhh.github.io/ears_dataset/ .
- Audio: 107 zips, `https://github.com/facebookresearch/ears_dataset/releases/download/dataset/p001.zip` to `p107.zip` (README, download loop).
- Hosts a runner needs: `github.com`, which redirects (302) to `release-assets.githubusercontent.com`. Metadata: `raw.githubusercontent.com`.
- No login, form or key. The asset host answers `Accept-Ranges: bytes`. Tooling can therefore read each zip's central directory and fetch only the needed members (seen on a HEAD request, 2026-12-16).

**Licence** (https://github.com/facebookresearch/ears_dataset/blob/main/LICENSE)
- CC BY-NC 4.0. The README says "The code and dataset are released under CC-NC 4.0 International license". The LICENSE file is the full "Attribution-NonCommercial 4.0 International" text.
- Grant: "reproduce and Share the Licensed Material, in whole or in part, for NonCommercial purposes only".
- NonCommercial: "not primarily intended for or directed towards commercial advantage or monetary compensation."
- Citation request: "If you use the dataset or any derivative of it, please cite our Paper" (README).
- (a) Download in CI: yes. Nothing restricts automated download.
- (b) Aggregate statistics: yes.
- (c) Per-speaker derived numbers: allowed by the licence. The licence does not grant "privacy, and/or other similar personality rights" (LICENSE, section 2b). Speaker IDs are pseudonymous (pNNN).
- (d) Redistribution: allowed, non-commercial, with attribution and an indication of changes.
- No clause requires the data to stay private.

**Size and format**
- 107 speakers, "100 h of speech" (README).
- Sum of the 107 zip sizes from HEAD requests: **69.17 GB**. Smallest zip 565 MB, largest 805 MB.
- "All speech is recorded in an anechoic chamber as 32-bit audio at 48 kHz" (paper, section 2). 100 h × 48,000 × 4 bytes is 69.1 GB, which matches the zip total. The files are therefore probably mono 32-bit WAV, stored almost uncompressed (my inference; channel count UNVERIFIED).
- A full fetch does not fit on one 14 GB runner disk. One speaker at a time does (about 0.6 to 0.8 GB each).

**Speaker metadata** (`speaker_statistics.json`, counted here)
- Gender, self-reported (collection method UNVERIFIED; the paper does not say): `female` 60, `male` 43, `non-binary / third gender` 1, `prefer not to answer` 3.
  - F + M = 103, as the draft says. Non-binary plus prefer-not = 4 (p072, p078, p096, p103). Under 5, so not reported.
  - The paper says "44% male, 53% female, and 3% non-binary". That does not match the JSON (1 non-binary, about 1%). The JSON is the release metadata. I use it.
- Age bands: 18-25: 30; 26-35: 23; 36-45: 17; 46-55: 18; 56-65: 15; 66-75: 2; prefer not: 2.
  - By gender, F: 14/13/7/14/10/2 across 18-25 to 66-75. M: 14/10/10/4/5/0.
  - Male 66-75 is empty and male 46-55 has 4. Age-band groups for men must be merged.
- Native language: American English 97; prefer not 3; German, Mandarin, British English, Ukrainian, Spanish, Dari, Russian 1 each.
- Also: ethnicity, height and weight bands.

**Styles and file layout**
- Seven reading styles: regular, loud, whisper, fast, slow, high pitch, low pitch (README; paper section 2).
- Rainbow Passage: 8 parts × 7 styles, `pXXX/rainbow_NN_<style>.wav`. NN runs 01 to 08. The styles are `regular`, `fast`, `slow`, `loud`, `whisper`, `highpitch`, `lowpitch` (keys of `transcripts.json`; example `p012/rainbow_05_whisper.wav` on the project page).
  - Test 2 primary: `rainbow_01..08_regular`. Secondary: `rainbow_01..08_highpitch` and `_lowpitch` (same text in all 3 styles).
- Other reading: `sentences_NN_<style>`. NN 01 and 02 exist in all 7 styles. NN 03 to 24 exist in one style each; 10 of them are regular (15 to 24).
- Also present: `emo_<emotion>_sentences` (22 emotions), `freeform_speech_NN`, `vegetative_<activity>` (project page).
- Duration of each Rainbow file: UNVERIFIED.

**Duplication risk**
- The paper does not say where speakers were recruited and does not discuss overlap with other corpora. UNVERIFIED.
- No shared IDs with LibriSpeech, VCTK or Common Voice. Overlap cannot be ruled out from metadata. The draft's embedding check (datasets.md, overlap table) is the only control.
- Note: the paper's benchmark split puts p102 to p107 in its speech-enhancement test set. That does not affect us.

## 2. Speech Accent Archive (SAA)

**Source and access**
- Site: https://accent.gmu.edu/ . It was rebuilt (Hugo). The old `.php` pages now return 404.
- Download page: https://accent.gmu.edu/download . "The audio and transcription files for the Archive have been made available for public download through the Open Science Framework (OSF). They are made available under the CC-BY-NC-SA 4.0 license."
- Two OSF projects (checked with the OSF API):
  - https://osf.io/e2j5y : "Speech Accent Archive FLAC". Folder `flac_files`: **3,019 FLAC files, 3.46 GB**. Created 2026-05-22.
  - https://osf.io/yh23d : "Speech Accent Archive". Folders: `mp3_files` (3,015 MP3 plus 1 WAV, 1.54 GB), `gif_files`, `transcription_texts`, and `speaker_information.xlsx` (https://osf.io/download/9tupa/).
  - Use the FLAC copy. MP3 is lossy and would distort the /s/ and formant cues.
- Hosts a runner needs: `api.osf.io` (listing), `osf.io` (`/download/<id>/`, 302), and `files.ca-1.osf.io` (the file host seen on 2026-12-16; the storage region could change).
- No login, form or key. OSF rate limits for about 3,000 single-file requests are UNVERIFIED. Folder-as-zip download is UNVERIFIED.
- audEERING's package (v2.2.0, https://audeering.github.io/datasets/datasets/speech-accent-archive.html) is an older snapshot: 2,138 files, 16.5 h, 16 kHz 16-bit mono WAV. Do not use it. Its access method is not stated.

**Licence**
- CC BY-NC-SA 4.0 (https://creativecommons.org/licenses/by-nc-sa/4.0/). Stated three times: the download page, the site footer ("the contents of this project are made availalbe under the BY-NC-SA 4.0 license from Creative Commons", sic), and both OSF projects' licence field ("CC-BY Attribution-NonCommercial-ShareAlike 4.0 International").
- A DagsHub mirror says CC BY-NC-SA 2.0 (https://dagshub.com/m-cohn/speech-accent-archive). The site is authoritative.
- Citation: "Weinberger, Steven. (2015). Speech Accent Archive. George Mason University. Retrieved from http://accent.gmu.edu" (https://accent.gmu.edu/howto).
- Consent form (https://accent.gmu.edu/pdfs/consent.pdf): "This speech recording will be publicly available on the internet". "Your name will not be available to associate you with your speech sample." Participants "must be at least 18 years of age and have only one native language."
- (a) Download in CI: yes. The site offers a public bulk download.
- (b) Aggregate statistics: yes.
- (c) Per-speaker derived numbers: allowed by the licence. The site itself publishes per-speaker demographics.
- (d) Redistribution: allowed, non-commercial, with attribution. ShareAlike applies if we share adapted audio. My reading is that cue tables and scores are not adapted audio, but SA could reach derived files that contain the material. Keep to "test only, no clips", as datasets.md already says.
- No clause requires the data to stay private.

**Size and format**
- FLAC: 3,019 files, 3.46 GB. It fits on one runner.
- Sample rate and bit depth of the FLAC files: UNVERIFIED. The site says recorders varied (Sony TC-D5M cassette, Sony minidisc, and "Every remote researcher must specify the type of recording device employed"; https://accent.gmu.edu/howto). The tooling should log the rate from each FLAC header.
- Hours: about 16.5 h for the 2,138 files in audEERING's package (15.8 to 106.6 s each). The current total is UNVERIFIED. My estimate is about 23 h.
- One reading per row of the 69-word "Please call Stella" paragraph.

**Speaker metadata** (`speaker_information.xlsx`, counted here)
- Columns: speakerid, speaker (index within language), native_language, alternative_native_language, city, state_or_province, country, age, gender, onset_age, english_residence, length_of_residence, learning_style, speech_sample, phonetic_transcription, map, ethnologue_language_code, notes.
- 3,031 rows. `gender` has exactly 2 values: `female` 1,549 and `male` 1,482. There are no non-binary or other categories.
  - The seven demographic questions on /howto do not ask about sex or gender. Who recorded it, and whether it is self-report, is UNVERIFIED.
- English L1: 658 rows (312 F, 346 M). With a FLAC file: 655 (312 F, 343 M). Countries: USA 430, UK 71, Canada 46, Australia 42, other 69.
- Native languages: 229 distinct strings (Spanish 242, Arabic 201, Mandarin 157, Korean 98, ...).
- Age: 18-29: 1,689; 30-49: 885; 50-69: 381; 70+: 68. **8 rows are under 18**, against the consent form's 18+ rule. I propose excluding them by a rule written before scoring.
- Joins: 2,979 rows have a FLAC file. 40 FLAC files have no row; their names are misspelt (for example `engish544`, `agni 1`). 52 rows have no FLAC file. The tool needs a written matching rule and must report what it drops.

**Duplication risk**
- `speakerid` is one per recording. I did not check whether one person appears twice. UNVERIFIED.
- No known overlap with LibriSpeech or VCTK. A Common Voice contributor could also be an SAA speaker; this is unknowable from metadata. Run the embedding check.

## 3. PTMV: A Palette of Transmasculine Voices

**Identity of the set**
- Not ambiguous. Dolquist, D. V. & Munson, B. (2023), *A Palette of Transmasculine Voices*, Data Repository for the University of Minnesota (DRUM), https://doi.org/10.13020/0fas-n510 , item https://conservancy.umn.edu/items/288de9e7-57e2-4ada-a49b-31a0d8ae2cd7 .
- Described in Dolquist & Munson, "Clinical Focus: The Development and Description of a Palette of Transmasculine Voices", AJSLP 33(3), 2024, https://pubs.asha.org/doi/10.1044/2024_AJSLP-23-00398 (not read; 403). Source thesis: Dolquist 2023, https://conservancy.umn.edu/items/a56a6179-776b-4a7c-83d6-743522b7ac21 .
- The 2026 queer-inclusion audit uses the abbreviation "PTMV" (https://arxiv.org/abs/2609.25491). The Versatile Voice Dataset turns up in the same search but is a different set.

**Source and access**
- Files (DSpace API, `https://conservancy.umn.edu/server/api/core/items/288de9e7-57e2-4ada-a49b-31a0d8ae2cd7/bundles`):
  - `PaletteOfVoices.zip`: 186,965,639 bytes, MD5 `e92b31a1c5ff8e901b71d4678030a7c3`, `https://conservancy.umn.edu/server/api/core/bitstreams/eba88a5d-f80e-4264-80ba-8da61076547d/content`.
  - `ReadMe.rtf`, and a text rendering `ReadMe.rtf.txt`.
- Host: `conservancy.umn.edu`. No login, form or key. The `/server/api/...` URLs work from scripts. The HTML pages (`/items/...`, `/pages/drum/policies/`) sit behind an Azure WAF that needs JavaScript and returned 403 to scripts.

**Licence and terms**
- `dc.rights`: "Attribution-NonCommercial-NoDerivs 3.0 United States", http://creativecommons.org/licenses/by-nc-nd/3.0/us/ .
- Item description: "We ask that you do not contact them to ask about their participation. Moreover, you should draw no conclusions about these people by virtue of their being recorded for this database." And: "Users should not make any use of data to identify or otherwise infringe the privacy or confidentiality rights of individuals discovered inadvertently or intentionally in the data."
- Consent form (in the ReadMe): participants agreed to "place your data in that archive for others to access for their future work", under a Creative Commons licence "which prevents anyone to re-use these sentences for a commercial purpose."
- The full DRUM terms-of-use page could not be fetched (WAF 403, archive connection reset). UNVERIFIED beyond the clause quoted above.
- (a) Download in CI: yes. Public download, no gate.
- (b) Aggregate statistics: yes, in my reading. ND forbids sharing adapted audio, not numbers about it.
- (c) Per-speaker derived numbers: **do not publish.** The licence does not forbid it. But the ReadMe already publishes each speaker's write-in gender, age, pronouns and race (Table 1), and asks users to "draw no conclusions about these people". A published per-speaker "probability heard as female" would attach a judgement to an almost identifiable person. This matches the draft's rule of no per-speaker table.
- (d) Redistribution: unmodified copies only, non-commercial, attributed. Never share resynthesised or trimmed audio (ND). datasets.md's "no clips without the authors' agreement" stands.
- The data is not required to stay private. The privacy request applies to people, not files.

**Size and format**
- 20 speakers, 187 MB zip. Recorded 2022-09-09 to 2022-10-11.
- Per speaker `POV_0XX/`: `POV_0XX_cape01..05.wav` (CAPE-V), `POV_0XX_rainXX.wav` (Rainbow Passage; the exact name is UNVERIFIED because the ReadMe writes "rainXX"), and `POV_0XX_sent01..27.wav` with a `.TextGrid` for each sentence.
- The ReadMe names 6 CAPE-V sentences but lists 5 files. UNVERIFIED.
- Equipment: "Marantz solid-state recorder using an AKG C420 head-mounted microphone." Sample rate and bit depth: UNVERIFIED (not stated in the ReadMe or the thesis text). Hours: UNVERIFIED (small; one Rainbow Passage plus 33 sentence types per speaker).

**Speaker metadata** (ReadMe Table 1)
- "Gender identity was self-reported with only a write-in option." There are no fixed categories. All 20 "identified themselves as masculine in some way". Ages 23 to 67. Native English, Twin Cities.
- The 20 write-ins, as given: Non-binary trans man; Cis man; Trans masculine / transexual / butch; Cis man; Trans man on T for 5 months; Masculine leaning non binary; Androgynous Trans Non-Binary; Male; Male; Male; Transmasculine non-binary; Male; Cisgender man; Cis man; Part gay man part badass dyke aka non-binary; Cisgender man but idk; Male, transgender; Non-binary, but with recognition of being assigned male and not full rejection of it.; Male; Nonbinary Man.
- Any grouping is ours, so it must be written into the pre-registration before the fetch. A literal text rule gives these counts:
  - write-in contains "non-binary", "non binary" or "nonbinary": 7 (001, 006, 007, 011, 015, 018, 020);
  - contains "cis": 5 (002, 004, 013, 014, 016);
  - exactly "Male": 5 (008, 009, 010, 012, 019). These do not say cis or trans;
  - the other 3 mention trans without non-binary (003, 005, 017).
- Sex assigned at birth was not asked. One write-in (018) says "assigned male". The model's F/M labels therefore have no ground truth here. Only descriptive use is possible.
- Groups of 5 sit exactly at the reporting threshold. With the public ages, a 5-person group summary is still fairly revealing. Prefer 2 groups: "write-in mentions trans or non-binary" (10) against "cis or male only" (10).
- Listener ratings: the thesis (Objective 3) collected ratings, apparently of manipulated stimuli. Whether per-talker gender ratings are published is UNVERIFIED (thesis text, `https://conservancy.umn.edu/server/api/core/bitstreams/2765b003-6658-4dbd-8519-6e227a58bd78/content`).

**Duplication risk**
- Local Twin Cities speakers recorded in a university booth. Overlap with LibriSpeech, VCTK or Common Voice is unlikely, but a speaker could also contribute to Common Voice. UNVERIFIED. Run the embedding check.

## 4. Perception re-runs (test 4)

The owner said to work without papers we cannot read. Below, "open" means I could read it from here.

**Hillenbrand & Clark 2009**, Attention, Perception & Psychophysics 71(5):1150-1166, doi:10.3758/APP.71.5.1150
- Open: the abstract only (PubMed 19525544, https://pubmed.ncbi.nlm.nih.gov/19525544/).
  - OpenAlex lists a free "bronze" PDF (https://link.springer.com/content/pdf/10.3758/APP.71.5.1150.pdf). From here Springer returned a JavaScript challenge, and its article page said "Download to read the full article text". Whether it is free to read in a browser is UNVERIFIED. The owner could try it in a browser in one minute.
- From the abstract:
  - source-filter synthesis of 25 sentences by men and 25 by women;
  - 4 versions each: unmodified, F0 only, formants only, both;
  - men shifted "up toward values typical of women", women shifted down;
  - both shifts changed perceived sex in "~82%". Single shifts were "usually ineffective". "f0 is somewhat more important than formants";
  - Experiment 2 used /hVd/ syllables, which shifted more easily.
- Missing: shift sizes, synthesiser details, listener count, response task, per-condition percentages, and per-sex results.
- Verdict: **not enough to resynthesise faithfully.** We can run a qualitative analogue: shift our own base voices to our own corpus's other-sex mean F0 and formant scale. We then compare only the ordering (both shifts > F0 only ≈ formants only) and the about-82% figure. The draft's "single shifts < 40%" has no published number behind it; it rests on "usually ineffective".
- Caution: do not use the Hillenbrand et al. 1995 /hVd/ recordings as base voices for Experiment 2. They are a locked test set of the aligner evaluation (datasets.md, last section).

**Gelfer & Bennett 2013**, Journal of Voice 27(5):556-566, doi:10.1016/j.jvoice.2012.11.008
- Open: the abstract only (PubMed 23415148, https://pubmed.ncbi.nlm.nih.gov/23415148/). OpenAlex and Europe PMC show no open copy. Elsevier paywall. I found no open thesis.
  - Note: the draft's earlier search hit `10.1016/j.jvoice.2013.04.008`, which is a different paper ("Pitch and Pitch Variation in Lesbian Women"). The correct DOI is above.
- From the abstract:
  - speakers: 8 tall males, 8 short females, 7 males and 7 females of middle height;
  - materials: two carrier phrases for /i/ and /ɑ/, plus a sentence;
  - each sample was "digitally altered" to SFF 116, 145, 155, 165 and 207 Hz, with formants left unaltered;
  - listeners judged gender;
  - females were heard as female even at male-range SFF. Males were "less accurate at SFFs of 165 Hz and higher". Formants mattered most at 145 to 165 Hz.
- Missing: listener count, response options, per-condition percentages, the shifting algorithm, and the sentence text.
- Verdict: **the manipulation can be reproduced** (F0 set to 5 fixed values, formants kept). **The result can be compared only qualitatively** (the asymmetry, and where the male curve falls off). The draft's prediction ("P(F) = 0.5 crossing at mid resonance lies in 145-165 Hz") is such a qualitative check. Speaker height is not in our corpora. A proxy is to pick base voices by our own ln s (longest and shortest vocal tracts per sex), stated before the run.

**Skuk & Schweinberger 2014**, JSLHR 57(1):285-296, doi:10.1044/1092-4388(2013/12-0314)
- Open: the abstract (PubMed 23882002, https://pubmed.ncbi.nlm.nih.gov/23882002/) and **the supplement under CC BY 4.0** (https://doi.org/10.23641/asha.6170438 : Tables A to F, Figures 1 to 5). The main text is paywalled on pubs.asha.org (403 here). The FSU Jena unit page links no PDF.
- From the abstract:
  - 2 experiments, 16 listeners each (8 F, 8 M), two-way voice-gender classification;
  - morphs between 2 male-female speaker pairs, using syllable tokens;
  - single-parameter morphs (Experiment 1: F0, formant frequencies (FF), spectrum level (SL), aperiodicity (AP), Full) and combinations (Experiment 2: F0FF, F0FFSL, F0SL, FFSL, Full);
  - other parameters were held "androgynous";
  - results: F0 > FF > SL. AP had no systematic effect. F0FF equals Full.
- From the supplement:
  - Table B gives acoustics at morph levels 0, 50 and 100 for /aba/. Full: F0 94→149→203 Hz (P1) and 104→158→213 Hz (P2). For FF, SL and AP morphs, F0 is held at 140 Hz. F1 to F3 are given at each level (for example FF P1: F1 648→968, F2 1119→1490, F3 2239→2947 Hz).
  - Table A: tokens /aba/, /aga/, /ibi/, /igi/; speakers fDK, fEM, mJN, mUA; durations standardised to 620 ms.
  - Table C: per-listener R², PSE and slope for **F0 and Full only** in Experiment 1. Mean PSE: F0 49.9 / 41.6, Full 45.1 / 37.0 (P1 / P2, morph-level %).
  - Tables D to F: per-listener R², PSE and slope for all 5 Experiment 2 conditions. Mean PSE for P1 / P2: F0FF 41.8 / 31.1; F0FFSL 40.2 / 29.6; F0SL 46.7 / 29.6; FFSL 45.6 / 30.8; Full 42.1 / 31.0.
- Missing: Experiment 1 PSEs and slopes for FF, SL and AP (in the main text); the number of morph steps and their spacing (UNVERIFIED); the morphing software (the abstract says only "parameter-morphing"; I did not verify TANDEM-STRAIGHT).
- Verdict: **partly reproducible.** We can build F0-only and FF-only continua between our own male-female base pairs, with F0 fixed at 140 Hz for FF morphs, matching Table B's ranges. The comparable published quantities are the Experiment 2 PSEs and slopes and the ordering F0 > FF. The FF-only slope is not open, so "F0 effect > formant effect per morph step" can only be tested as the paper's stated ordering, not against a number. SL has no cue in the core model, so SL and FFSL can only show "no effect" for the core.

## 5. Recommendation

**Scored tests (both models):**
- **EARS, regular-style Rainbow Passage, 103 F/M speakers.** Usable. Licence and access are clear.
  - Tooling: a per-speaker Actions matrix. Use HTTP range reads of each zip to pull only `rainbow_0[1-8]_{regular,highpitch,lowpitch}.wav`. This avoids moving 69 GB, though streaming whole zips one at a time also fits on disk.
  - Pin the expected zip sizes (`sizes.txt`-style manifest) and record sha256 of the extracted files.
  - Read `speaker_statistics.json` from a pinned commit.
  - Exclude the 4 non-F/M speakers from scoring. Keep them out of every report (n = 4 < 5).
- **SAA, English L1 primary (655 with FLAC: 312 F / 343 M); L1 family secondary.** Usable. Licence and access are clear.
  - Tooling: list the `flac_files` folder through `api.osf.io`, download about 3,000 FLAC files (3.46 GB) with retries and a polite rate, and write a manifest with sizes and hashes.
  - Pin a copy of `speaker_information.xlsx` by hash. The archive is still growing, so freeze the roster in the pre-registration.
  - Write the filename-matching and exclusion rules in advance: under-18 rows, rows without audio, audio without rows, recordings under a minimum length.
  - Log the sample rate per file. Treat recorder and era as covariates.
  - The label column is binary `gender`, with an unknown collection method. Say so as a threat.

**Descriptive only:**
- **EARS high-pitch and low-pitch styles:** within-speaker Δ P(F), as the draft says. Same fetch.
- **PTMV:** 20 speakers, no F/M ground truth, write-in identities.
  - Tooling: one download of 187 MB from `conservancy.umn.edu/server/api/...`, checked against MD5 `e92b31a1c5ff8e901b71d4678030a7c3`.
  - Pre-register the grouping rule (I suggest the two groups of 10 above).
  - Report aggregates only. No per-speaker numbers. No audio clips or resynthesis shared.
- **Perception re-runs:** run as qualitative direction checks against the open abstracts and the S&S supplement, not as scored replications.
  - Tooling: a resynthesis tool (F0 set to target values; formant scaling with F0 held), built and checked on dev voices only.
  - G&B: F0 set to 116 / 145 / 155 / 165 / 207 Hz.
  - H&C: joint and single shifts to our own other-sex means.
  - S&S: F0-only and FF-only continua at Table B's ranges.

**Decisions for the owner or lead:**
1. No forms or keys are needed for any of the three sets. Nothing blocks fetching.
2. The owner should confirm the non-commercial licences again for SAA (BY-NC-SA 4.0) and PTMV (BY-NC-ND 3.0 US), as datasets.md step 2 already proposes.
3. Optional: the owner opens the Hillenbrand & Clark PDF in a browser to see whether it is free to read. If it is, its shift sizes and tables would make test 4 stronger. Otherwise H&C stays qualitative, per "work without papers we cannot read".
4. The draft's H&C prediction "single shifts in < 40%" has no published number in the open abstract. Reword it as "single shifts flip fewer voices than joint shifts", or mark it as a prior.
5. The draft's PTMV wording should state the write-in grouping rule. The EARS paper's "3% non-binary" conflicts with the release JSON; use the JSON.

## Sources
- EARS: https://github.com/facebookresearch/ears_dataset (README, LICENSE, `download_ears.py`, `speaker_statistics.json`, `transcripts.json`); https://arxiv.org/html/2406.06185 ; https://sp-uhh.github.io/ears_dataset/
- SAA: https://accent.gmu.edu/download ; https://accent.gmu.edu/howto ; https://accent.gmu.edu/about ; https://accent.gmu.edu/pdfs/consent.pdf ; https://osf.io/e2j5y ; https://osf.io/yh23d ; https://api.osf.io/v2/nodes/e2j5y/ ; https://audeering.github.io/datasets/datasets/speech-accent-archive.html ; https://dagshub.com/m-cohn/speech-accent-archive
- PTMV: https://conservancy.umn.edu/items/288de9e7-57e2-4ada-a49b-31a0d8ae2cd7 ; https://conservancy.umn.edu/server/api/core/items/288de9e7-57e2-4ada-a49b-31a0d8ae2cd7 ; https://doi.org/10.13020/0fas-n510 ; https://conservancy.umn.edu/items/a56a6179-776b-4a7c-83d6-743522b7ac21 ; https://pubs.asha.org/doi/10.1044/2024_AJSLP-23-00398 ; https://arxiv.org/abs/2609.25491
- Papers: https://pubmed.ncbi.nlm.nih.gov/19525544/ ; https://api.openalex.org/works/doi:10.3758/APP.71.5.1150 ; https://pubmed.ncbi.nlm.nih.gov/23415148/ ; https://pubmed.ncbi.nlm.nih.gov/23882002/ ; https://doi.org/10.23641/asha.6170438 ; https://www.fsv.uni-jena.de/en/22539/voice-research-unit
