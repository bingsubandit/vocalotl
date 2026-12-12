# Human-labelled reference for the aligner (research, 2026-12-12)

Until now the aligner has been scored only against Montreal Forced Aligner (MFA) labels (`crates/align/README.md`). This note picks corpora with hand-corrected boundaries and sets the scoring plan. Researcher report, recorded by the lead. Claims marked "unverified" were not checked against a primary source.

## Decisions (lead)

- **Locked test 1: the NLTK TIMIT sample.**
  - Source: https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/timit.zip (22 MB, no login).
  - Licence: CC BY-NC-SA 3.0, per the README in the zip and NLTK's DATASET-LICENSES.md. Accepted, since the project is non-commercial. The grant exists only in NLTK's copy, not on LDC's page; accepted as a low risk.
  - Contents: 16 speakers (8 F, 8 M, 8 US dialect regions), 160 sentences, 16 kHz, hand-verified TIMIT-61 labels, about 2,000 vowel tokens.
- **Locked test 2: Hillenbrand et al. 1995 /hVd/.**
  - Source: https://github.com/santiagobarreda/hillenbrand_et_al_1995, hosted with Hillenbrand's permission.
  - Contents: men, women and children, with hand-measured vowel start and stop times. This is the only open hand-labelled set with high-pitched voices.
  - Used for evaluation only, never redistributed.
- **L2-ARCTIC manual subset** (CC BY-NC 4.0; registration form): optional. Its boundaries are hand-adjusted MFA output, so it favours MFA. Use it only as a dev set, and only if the owner fills in the form.
- **Buckeye:** skipped. It is conversational and needs a login.
- **Full TIMIT (LDC):** excluded.
- **Rejected:** Common Phone, speechocean762, SCRIBE, AusKidTalk and UltraSuite. Reasons are in the report summary below.

## Scoring plan

- **Mapping.** TIMIT-61 to the aligner's 39 classes:
  - closure and release merge into one stop; `q` is dropped;
  - h#, pau and epi map to sil; ix→ih; ax and ax-h→ah; axr→er; ux→uw; hv→hh; nx→n; eng→ng; em→m; en→n; el→l;
  - dx becomes the t or d that CMUdict has in that slot.
- **Matching:** within each word, align phones by label edit distance. Score boundaries only where both neighbouring phones match, and report the share this covers.
- **Boundary counting:** count each internal boundary once. Also report the old double-counting convention of `crates/align/train/score.py` for comparison with 87.4%.
- **Runs:**
  - the deployed CMUdict word graph, in strict and robust modes;
  - an oracle run that decodes the mapped reference phone string strictly, to isolate boundary placement.
- **Metrics:**
  - absolute boundary error: median, P90, and the share within 10, 20 and 40 ms;
  - **primary:** the vowel midpoint falls inside the matched reference vowel;
  - vowel frame purity (the share of aligned vowel frames inside the reference vowel) and /s/ purity.
- **Breakdowns:** by vowel, by boundary class, by speaker, by sex, and by F0 band (0-150, 150-200, 200+ Hz).
- **Conditions:** clean, plus the existing simulated phone chain with a fixed seed.
- **High pitch:**
  - Hillenbrand's women and children, scored with the strict graph "hh V d";
  - TIMIT resynthesised at +4 and +8 semitones with WORLD, timing and formants preserved. These results are labelled synthetic.
- **MFA against the same human labels:**
  - pin MFA to the version that made the training labels;
  - score MFA and vocalotl against the human labels, and against each other;
  - optimism of the MFA-based figures = (vocalotl vs MFA) − (vocalotl vs human);
  - check whether MFA's English model saw TIMIT in training.
- **Statistics:** speaker-cluster bootstrap 95% CIs (10,000 resamples, fixed seed) and a paired bootstrap for the vocalotl − MFA difference. With only 16 TIMIT speakers the CIs are wide; say so with the results.

## Honest evaluation

- **Pre-register before scoring:**
  - URLs, sha256 checksums and utterance lists;
  - the mapping and matching rules;
  - the scorer's sha, committed after unit tests on synthetic and MFA-vs-MFA inputs only;
  - the hash of `align.bin` and the pinned MFA version;
  - metrics, conditions and bootstrap settings;
  - predicted values with ranges;
  - decision rules, for example: if the clean vowel midpoint is below 95%, open vowel-interval work, tuned on dev data only.
- **Score once,** in one workflow run, and commit the numbers as printed. Nobody runs the aligner on this audio before then, not even for debugging.
- **Keep it out of training:**
  - put fetching and scoring in `eval_human/`; training's `fetch_data.sh` never downloads these corpora;
  - add a training-side assert that rejects their paths;
  - list them as locked in `DATA_LICENCES.md` and `datasets.md`;
  - commit no audio or converted labels, only per-utterance numbers.

## Risks

- TIMIT is close-talk read sentences, not the Rainbow Passage on phones.
- TIMIT boundaries next to /r/ and /l/ are arbitrary.
- TIMIT has only 8 women.
- Hillenbrand's start and stop convention is unverified.
- L2-ARCTIC is MFA-anchored.

## Unverified

- Buckeye's terms and size.
- L2-ARCTIC's download size.
- Hillenbrand's speaker counts (from memory: about 45 men, 48 women and 46 children) and the data licence on the original site.
- TIMIT's labelling method and annotator agreement.
- What MFA's English model was trained on.
