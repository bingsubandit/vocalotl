# bench/: realistic formant benchmark (VocalTractLab tube synthesis)

Plan: `docs/research/ceiling-and-benchmark.md`. Licence note: `vocaltractlab-cython` (VocalTractLab API 2.4.2) is
GPL-3.0. Everything under `bench/` that imports it is benchmark tooling only and is never shipped in the app.

## Truth definition (lead decisions 2026-12-11; replaces the oral chain-matrix truth)

- F1 to F3 are the closed-glottis resonances of the same TDS tube that synthesises the audio (the standard definition of formants
  as vocal-tract resonances). Known gap: an open glottis during voicing raises F1 somewhat in the audio; real voices have it too.
  The `tds_set_tube_and_run` call has no glottis input, so the model runs closed-glottis (1e-4 cm2).
- Measurement (`vtlgen/truth_tds.py`): the scaled tube is driven through `tds_set_tube_and_run` (one call = one 44.1 kHz step) by a
  periodic random-phase multisine (flat 0..6 kHz, 65536-sample period, 6 periods, first dropped), pressure source at the first
  pharynx section, mouth flow recorded; H = Y/X on exact bins (0.67 Hz resolution). Gaussian-noise H1 (Welch) is the independent
  check method. Method change after the first gate run: with Welch noise as the truth method, gate B failed (0.80% on /o/ and 0.75% on
  /u/ F1, flat low-Q peaks); the multisine has no estimation variance. Thresholds unchanged. Because the TDS is linear here,
  B for the multisine is trivially about 0; its real content is gate A.
- Labelling F1<F2<F3: monotone assignment (exhaustive search over ordered peak triples, peaks with prominence >= 0.05 in ln|H|)
  minimising the summed squared log distance to the oral chain-matrix prediction (`truth.py`) of the same tube. A formant is ambiguous
  (token excluded, exclusions counted per cell) if another peak lies within 10% of the predicted value.
- `s_true` = geometric mean over vowels and F1..F3 of F(scaled speaker)/F(JD3 k=1 reference), both TDS truth, so shared
  discretisation effects largely cancel; reported against tract length as well.
- Gates (`vtlgen/gate2.py`, output `vtlgen/gate2-result.txt`; 10 JD3 vowels x k in {0.8, 1, 1.2}, section lengths scaled by k):
  A (i) pulse trains at 120 and 250 Hz through the same path: output spectrum = input spectrum x multisine H at the harmonics,
  0..4.5 kHz, median 0.5 dB / p95 1 dB; (ii) Gaussian-noise H1 peaks within 1% of the multisine F1..F3.
  B: multisine seeds 1 and 2 within 0.3% per formant.
  Result: A pulse median 0.003 dB, p95 0.027 dB; A noise vs multisine worst 0.649%; B worst 0.000%. GATES PASS.
- Diagnostic only (not a gate): TDS vs VTL `tract_state_to_transfer_function` at k=1, F1..F3 error 0.0 to 4.7% (printed in
  `gate2-result.txt`, the 23-25% for /e/ F2/F3 is a labelling mismatch of the TF side).
- Earlier gate failures (chain-matrix truth 10.7%, TDS vs TF 1 to 5%): `vtlgen/GATE-NOTES.md`.

## Earlier status (2026-12-11): oral chain-matrix gate failed (superseded)

`vtlgen/gate.py` compares the chain-matrix F1..F3 of the JD3 vowel tubes (k = 1, velum closed) with
`tract_state_to_transfer_function`. Required: every F1..F3 within 1%. Result: worst error 10.7% against VTL default options
(12.9% with sinuses and piriform fossa off), typical 3 to 8%. Gate not loosened; nothing after step 2 was built.
Diagnosis notes: `vtlgen/GATE-NOTES.md`.
