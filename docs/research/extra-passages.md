# Extra reading passages: candidates, licences and technical fit (2026-12-18)

Owner, 2026-12-18: "Yes the copyright line and rainbow passage are fine. Also add some other relevant readings so it's not only rainbow passage."

Comparability of measures across texts: `docs/research/passage-shift-results.md` (pre-registered in `prereg-passage-shift.md`). Design: `docs/design/passages-review-1.md`. Licence readings are mine, not legal advice.

## Verdict

| passage | words | about | licence verdict | use |
|---|---|---|---|---|
| Rainbow Passage (Fairbanks 1960, first paragraph) | 98 | 0:39 | confirmed fine by the owner (2026-12-18) | stays the default |
| **The North Wind and the Sun**, Townsend's wording (1867) | 123 | 0:49 | **public domain everywhere** | recommended |
| **Bakery** (written for Vocalotl) | 96 | 0:38 | **ours** (MIT with the repository) | recommended |
| **Storm** (written for Vocalotl) | 100 | 0:40 | **ours** (MIT with the repository) | recommended |
| The North Wind and the Sun, IPA wording (1912) | 110 | 0:44 | public domain in the US; elsewhere the author is not established | not chosen |
| Please call Stella (Speech Accent Archive) | 69 | 0:28 | CC BY-NC-SA 4.0: non-commercial, share-alike | rejected |
| Grandfather Passage | about 130 | | in copyright, status unclear | rejected |
| Arthur the Rat | varies | | author, first publication and wording not established | rejected |
| The Caterpillar (Patel et al. 2013) | about 300 | | in an ASHA journal; no licence found | rejected |

"About" = words at 150 words a minute (`app/src/lib/level.ts`), as the reading screen estimates it.

## Sources, one by one

**The North Wind and the Sun, Townsend (recommended).** George Fyler Townsend (1814-1900), *Three Hundred Æsop's Fables* (1867), Project Gutenberg eBook #21 (https://www.gutenberg.org/cache/epub/21/pg21.txt, checked 2026-12-18, text below copied from it). The translator died more than 70 years ago and the book is 159 years old: public domain in every country. Project Gutenberg's trademark terms apply only to copies that carry its name; we copy the text, not the eBook. One word is missing from CMUdict (`wayfaring`): it needs one pronunciation override (W EY F EH R IH NG). The fable has a short moral after the text ("Persuasion is better than Force."), left out.

> The North Wind and the Sun disputed as to which was the most powerful, and agreed that he should be declared the victor who could first strip a wayfaring man of his clothes. The North Wind first tried his power and blew with all his might, but the keener his blasts, the closer the Traveler wrapped his cloak around him, until at last, resigning all hope of victory, the Wind called upon the Sun to see what he could do. The Sun suddenly shone out with all his warmth. The Traveler no sooner felt his genial rays than he took off one garment after another, and at last, fairly overcome with heat, undressed and bathed in a stream that lay in his path.

**The North Wind and the Sun, IPA wording (not chosen).** The familiar phonetics wording ("The North Wind and the Sun were disputing which was the stronger, when a traveller came along wrapped in a warm cloak. ...") is printed verbatim as "TEXT" in *The Principles of the International Phonetic Association*, supplement to *Le Maître Phonétique*, Sept.-Oct. 1912, edited by Paul Passy and Daniel Jones, section 86, page 19 (scan: https://archive.org/details/principlesofinte00inteuoft, OCR text checked 2026-12-18). Published 1912, so public domain in the US. The text is unsigned. If it counts as anonymous or as a corporate work of the Association, the UK term (70 years from publication) ended long ago; if Daniel Jones (died 1967) wrote it, it is protected in life-plus-70 countries until the end of 2037. A 2012 blog post attributes it to R. J. Lloyd (died 1906), which I could not confirm. The 1949 and 1999 editions (the 1999 Handbook is Cambridge University Press) are later copyrighted books; only the 1912 printing counts. Townsend's wording carries none of this doubt, so it is the one recommended. The IPA wording is the one with a large research literature; the owner can choose it (question 2 of the review).

**Bakery and Storm (written here).** Written for this app to balance the sounds the method measures: every vowel the resonance method uses (the 10 ARPA monophthongs of `crates/dsp/data/arpa_norms_m1v2.json`) occurs at least 4 times in each (Rainbow has 3 or more), and /s/ occurs 20 and 22 times (Rainbow: 9), which gives the /s/ cue more tokens. Plain topics, no names, no gendered words, no digits; every word is in CMUdict.

> **Bakery.** Every Sunday morning we walk to the small bakery at the end of our street. The bakers start work long before sunrise. They set out soft rolls, warm loaves and sweet buns with sugar on top. We always look at the cakes first, but we usually choose bread. The owner says the secret is patience: good dough needs time to rise. Last spring we learned to bake our own, and the whole house smelled of yeast and butter. It was messy, and the oven was far too hot, but we would gladly do it again soon.

> **Storm.** Last summer a sudden storm swept across the bay. At first the sky was calm and blue, and a few boats sailed past the rocks. Then the wind rose, the sea turned grey, and heavy rain began to fall. People on the beach gathered their towels and ran for shelter. From the window of a small cafe we could see the waves crash against the old stone wall. Within an hour the clouds had passed, the sun came out, and the sand looked clean and smooth. Children took their buckets back to look for shells, as if nothing had happened.

**Please call Stella (rejected).** Steven Weinberger, Speech Accent Archive, George Mason University. The archive states its contents are under CC BY-NC-SA 4.0 (download page and site footer; quoted in `docs/research/m3-external-sets.md`). It could only ship as a separately licensed non-commercial, share-alike file, and at 69 words (about 28 s) it is shorter than a check-in. Its VCTK readings are still used below to test the aligner and the shift (research use, no redistribution).

**Grandfather Passage (rejected).** Reilly and Fisher (2012, JSLHR; summary at https://post.health.ufl.edu/2012/03/08/sherlock-holmes-and-the-uncited-passage) trace it to "My Grandfather" in Charles Van Riper's *Speech Correction* (1963); it spread through Darley, Aronson and Brown (1975). A 1963 US book is protected if its copyright was renewed (Van Riper died 1994); I found no record either way. Unclear, so rejected.

**Arthur the Rat (rejected).** Used by American dialect surveys from the 1930s (Joseph S. Hall; National Park Service *Regional Review*, which calls it a reduced version of "Grip the Rat"; DARE, https://dare.wisc.edu/audio/arthur-the-rat/). Several wordings exist; the author and first publication are not established. VoxForge "believes" it is out of copyright, which is not a source. Rejected.

**The Caterpillar (rejected).** Patel et al. 2013, *American Journal of Speech-Language Pathology* 22(1), doi:10.1044/1058-0360(2012/11-0134), published by ASHA; the article is paywalled and I found no licence for the passage. Rejected unless the authors grant permission.

## Phonetic coverage (CMUdict first pronunciation, stress removed)

| text | words | /s/ | AA | AE | AH | AO | EH | ER | IH | IY | UH | UW | diphthongs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Rainbow | 98 | 9 | 6 | 6 | 39 | 5 | 12 | 3 | 20 | 6 | 3 | 4 | 23 |
| North Wind (Townsend) | 123 | 18 | 3 | 15 | 42 | 8 | 5 | 15 | 24 | 13 | 4 | 7 | 22 |
| North Wind (IPA 1912) | 110 | 13 | 3 | 10 | 43 | 15 | 5 | 12 | 13 | 8 | 2 | 6 | 21 |
| Bakery | 96 | 20 | 8 | 4 | 27 | 7 | 8 | 11 | 7 | 15 | 4 | 8 | 21 |
| Storm | 100 | 22 | 4 | 15 | 37 | 7 | 8 | 6 | 7 | 7 | 4 | 5 | 18 |
| Stella | 69 | 15 | 2 | 7 | 15 | 6 | 4 | 5 | 11 | 13 | 0 | 5 | 9 |

## How the app depends on the passage, and what must change

| part | today | change for a passage choice |
|---|---|---|
| Text and graph files | `crates/align/data/rainbow.txt`, `rainbow.graph` (`train/make_rainbow_graph.py`); `app/scripts/prepare-data.mjs` copies both | one `<id>.txt` and `<id>.graph` per passage; the builder takes a passage id and a small override list for words missing from CMUdict (`wayfaring`); a `passages.json` manifest (id, name, icon, files, source, licence) copied the same way |
| Aligner engine | `worker.ts` passes `rainbow.graph` once, when the engines load | load every graph (about 1.2 KB each) and pass the passage id with each analysis; `analysis.ts` `alignPassage` takes the graph |
| Passage display | `App.svelte` fetches `rainbow.txt`; `Reading.svelte` shows the badge "Rainbow Passage"; `Home.svelte` says "Read the Rainbow Passage" | the picker of the mockups on the reading screen (default: the passage of your last session); neutral Home wording. The reading-time estimate already uses the text |
| Analysis gating | `PASSAGE_LIMITS` (words found at least 80%, garbage at most 25%) are shares of the passage, so they carry over | none. Tested below: reading the wrong text fails this gate every time |
| Session record | no passage field | `passage: <id>` on the session, in the export and in Drive sync (no migration: no users yet) |
| Change rule | `change.ts` `setupOf`: source, device, sample rate, browser | proposed, **not shipped**: sessions of different passages are "not comparable", with its own reason ("Different text") next to "Different mic", until a passage pair is shown comparable (results file) |
| Reference comparison (Map, percentiles) | reference voices are LibriSpeech and VCTK dev speakers measured over **all** their read speech (books, newspaper sentences), not the Rainbow Passage | nothing new: the map already compares across texts; the results file measures how large that text effect is |
| M3 cues | fitted on the same pooled corpus speech (many texts); only the locked EARS test is Rainbow-only | no refit; per-cue shifts in the results file decide whether a passage needs offsets |
| Practice | drills use one Rainbow sentence and fixed words | unchanged |
| Notices | `ATTRIBUTION.md`, `docs/assets-inventory.md` list `rainbow.txt` and the graph | one line per new passage with source and licence |

## Does the aligner work on a new text without retraining?

Yes. The network classifies phones; the text enters only as a word graph of CMUdict pronunciations, built in under a second. Every candidate's graph builds (Rainbow, rebuilt with today's CMUdict, is byte-identical to the shipped `rainbow.graph`).

Tests, with the app's robust decoder (`align_cli`, mode `robust`) and the app's words-found and garbage definitions:

1. **Synthetic readings** of all six texts by espeak-ng 1.51 (installed locally, offline; 4 voices: en-us male and female variants, en-gb male and female variants, 160 words a minute; the audio stays outside the repository). Right text: words found 97-100%, garbage at most 6%: 24 of 24 pass the gate. **Wrong text** (each reading aligned to the five other passages): words found 33-48%, garbage median 43%: 0 of 120 pass, so reading a different passage than the one chosen is caught by the existing gate. espeak-ng is a formant synthesiser, far from a human voice: this shows the graphs work, not accuracy on people.
2. **Real readings: VCTK "Please call Stella"** (CC BY 4.0, a new text for the aligner). Each of 105 dev speakers' five sentences joined into one take (about 25 s): words found median 98.6% (lowest 89.9%), garbage median 0.4% (highest 4.6%), 105 of 105 pass the gate; the next Rainbow paragraphs, also new to the aligner, 105 of 105; the app's Rainbow text 104 of 104. The same takes aligned to a wrong passage: 0 of 314 pass. Details: `passage-shift-results.md`, last section.

No dataset we use has human readings of Townsend's fable, Bakery or Storm. Their alignment accuracy on people is therefore untested; the evidence that it carries over is the aligner's results on arbitrary text (FLEURS, 120 crowd-sourced sentences, `crates/align/README.md`) and the Stella and Rainbow-continuation results here.
