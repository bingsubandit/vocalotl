# eval_human: human-label evaluation of the aligner (locked test sets)

Scores the vocalotl aligner and MFA against hand-made phone labels: the NLTK TIMIT sample and Hillenbrand et al. 1995 /hVd/.
Plan: `docs/research/alignment-human-reference.md`. Pre-registration (predictions, decision rules, hashes): `PREREGISTRATION.md`. Results: `RESULTS.md` (after the single scoring run).

- `fetch.sh`: downloads both corpora, sha256 checked. Nothing from them is committed (no audio, no converted labels).
- `phones.py`, `labels.py`, `matching.py`, `stats.py`: phone mapping, converters (TIMIT, Hillenbrand, MFA TextGrid, aligner output), edit-distance matching, metrics, speaker-cluster bootstrap.
- `run_eval.py prep|score`, `run_mfa.sh`: conditions (clean, phone chain, WORLD +4 and +8 semitones), MFA, scoring. Run by `.github/workflows/eval-human.yml` (`smoke=true` runs it on made-up synthetic corpora).
- `tests/`: unit tests on synthetic and MFA-versus-MFA inputs only (`python3 -m pytest eval_human/tests`; the end-to-end test needs `cargo build --release` in `crates/align`).
- `freeze.py`, `FROZEN.json`: sha256 of everything the scoring depends on; the workflow refuses to score if one differs.

The aligner must not be run on TIMIT or Hillenbrand audio before the scoring run, not even for debugging. Training scripts reject these paths (`common.assert_not_locked`).
