# bench/: realistic formant benchmark (VocalTractLab tube synthesis)

Plan: `docs/research/ceiling-and-benchmark.md`. Licence note: `vocaltractlab-cython` (VocalTractLab API 2.4.2) is
GPL-3.0. Everything under `bench/` that imports it is benchmark tooling only and is never shipped in the app.

## Status (2026-12-11): STOPPED at step 2, truth gate failed

`vtlgen/gate.py` compares the chain-matrix F1..F3 of the JD3 vowel tubes (k = 1, velum closed) with
`tract_state_to_transfer_function`. Required: every F1..F3 within 1%. Result: worst error 10.7% against VTL default options
(12.9% with sinuses and piriform fossa off), typical 3 to 8%. Gate not loosened; nothing after step 2 was built.
Diagnosis notes: `vtlgen/GATE-NOTES.md`.
