# Spike M0.2: formant estimators on synthetic vowels

`python3 run.py` (about 90 s on 4 cores; needs numpy, scipy, praat-parselmouth) generates the dev set
(vowels i E a o u, seed 1001) and the test set (vowels I ae U V er, seed 9009; different speakers and
scales), picks settings on dev only (`dev_choice.json`), scores test once (`test_results.json`).
`cost.py` times the estimators. `--quick` = 4 speakers.

Generator (`synth.py`): Rosenberg glottal flow differentiated, F0 contour (declination + rise-fall,
about +-2 st), 0.8% jitter, 3% shimmer, aspiration and 35 dB SNR noise, cascade of 5 resonators; scale
s in 0.8..1.25 on all formants, per-speaker/vowel (3%) and per-token (2%) articulation deviations.
Within a speaker and vowel, formants and noise are identical across the 5 F0 bands (100-150 ... 300-350),
so the F0 shift of the scale estimate is caused by F0 alone.

Estimators (`estimators.py`): Praat Burg via Parselmouth; own autocorrelation LP; SWLP (Magi/Alku);
simplified AME (Alku 2013: attenuated closure region per period, using the true F0); DAP (El-Jaroudi
and Makhoul 1991, EM-style Itakura-Saito fit to harmonic peaks, using the true F0); a robust RTS Kalman
smoother over log tracks (KARMA-style simplification, not the full KARMA). Ceiling per speaker from a
grid 4500..6500 step 500 by the 'fit' criterion (robust spread of the scale-model residuals).

Limits: the synthesiser is all-pole, which favours LP-family methods; VocalTractLab was not run (needs
its native library and speaker files). Vowel norms mu are the true reference formants (oracle);
F0 for AME and DAP is the true F0. See the report for numbers.
