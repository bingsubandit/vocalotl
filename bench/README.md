# bench/: realistic formant benchmark (VocalTractLab tube synthesis)

Plan: `docs/research/ceiling-and-benchmark.md`. Licence note: `vocaltractlab-cython` (VocalTractLab API 2.4.2) is
GPL-3.0. Everything under `bench/` that imports it is benchmark tooling only and is never shipped in the app.

## Truth definition (lead decision 2026-12-11, replaces the oral chain-matrix truth)

Truth comes from the system that makes the audio: the TDS model, driven through `tds_set_tube_and_run` with Gaussian white
pressure noise at the first pharynx section, mouth flow recorded, H1 = Pxy/Pxx (Welch), peaks with parabolic refinement
(`vtlgen/truth_tds.py`). Glottis: the API has no glottis input for this call, so the model runs closed-glottis (1e-4 cm2),
not the voicing setting or a cycle mean. F1..F3 are the measured peaks nearest the oral chain-matrix prediction for the same
tube; a token is excluded when a second peak is within 10% of the predicted formant (count exclusions per cell).
Gates (`vtlgen/gate2.py`, not to be loosened): A) JD3 k=1, TDS F1..F3 within 1% of VTL `tract_state_to_transfer_function`
for all 10 vowels; B) two noise seeds agree within 0.3% per formant.

### Gate results (2026-12-11): A FAILS, B passes with long averaging

- A, 4 s per measurement: errors 0.1 to 4.7% (worst except /e/, where the naive nearest-peak label collapsed F2 and F3 onto one
  peak, 23%). TDS peaks are lower than VTL's TF by 1 to 3% at F1 to F3 and by 5 to 7% at 3 to 4.4 kHz; a uniform 17.7 cm tube
  checks the TDS against the chain matrix (479/1382/2300/3211 against 456/1338/2266/3219 Hz), so this looks like VTL's own
  time-domain discretisation (section length 0.443 cm, 44.1 kHz grid), not the measurement. TDS options change it by up to 8%
  (piriform fossa off, inner length corrections on, soft walls off), none brings it under 1%.
- B, 24 s and nperseg 16384: 0.15% worst on /o/ and /@/ (4 s gave 0.9%). About 20 s CPU per measurement.
- Stopped here; steps 3 to 9 not started.

## Earlier status (2026-12-11): oral chain-matrix gate failed (superseded)

`vtlgen/gate.py` compares the chain-matrix F1..F3 of the JD3 vowel tubes (k = 1, velum closed) with
`tract_state_to_transfer_function`. Required: every F1..F3 within 1%. Result: worst error 10.7% against VTL default options
(12.9% with sinuses and piriform fossa off), typical 3 to 8%. Gate not loosened; nothing after step 2 was built.
Diagnosis notes: `vtlgen/GATE-NOTES.md`.
