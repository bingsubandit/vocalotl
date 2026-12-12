# M3b formant research: conclusion and plan (researcher, 2026-12-12)

The decisions are in `docs/plan.md` under M3b. This file keeps the research summary.

## Conclusion

Build our own method from established parts: HSTW (harmonic sliding-template warp). It estimates log s by maximum likelihood, matching the harmonic amplitudes of every aligned vowel frame against per-vowel log-frequency envelope templates. It needs no ceiling and picks no peaks. It draws on:

- VTLN's maximum-likelihood warp (Lee & Rose 1998);
- the probabilistic sliding template (Nearey & Assmann 2007; Turner et al. 2009);
- DAP's harmonic-sampled fitting (El-Jaroudi & Makhoul 1991).

It targets two failures we have already measured:

- Close vowels merge F1 and F2 (`bench/DIAGNOSTIC.md`).
- The two halves of a recording pick different ceilings in 49% of speakers (`bench/DEV_M1V2.md`).

At high F0, the template is compared only at the frequencies where there are harmonics. The cost is about 2.4M operations per reading (under 50 ms in WASM), and the templates take a few KB.

**Model.** For frame t and harmonic h:

log A = g_t + b_t log f + T_v(log f - log s) + e

- The gain g and tilt b are fitted per frame in closed form.
- e is Student-t, weighted by each harmonic's SNR.
- Harmonics outside the channel band are masked.
- One pooled set of templates is used, as splines anchored so the training mean log s is 0.

**Expected (estimates, not measurements):**

| Measure | Baseline (m0avg) | HSTW, expected |
|---|---|---|
| Synthetic slope | 0.92 | 0.95-1.00 |
| Synthetic RMSE (log s) | 0.037 | 0.020-0.030 |
| F0 slope | 0.038 | at most 0.02 |
| Real SDC | 3.0% | 2.2-3.0% |

## Ranked shortlist

1. **HSTW.**
2. **Precision-weighted fusion of HSTW and m0avg.** Useful only if their errors are partly independent.
3. **Token weighting.** Inverse-variance weights, plus terms for stress (separate stress-0 norms, or a lower weight), aligner posterior confidence, and consonant context (Stevens & House 1963). Expected: 10-20% lower SDC.
4. **Multi-frame DAP** (Wang & Quatieri 2010), as a fallback for high F0.

**Rejected:**

- Kalman/KARMA trackers: they don't fix formant merges or the ceiling.
- Neural trackers: they need TIMIT/VTR labels, or VTL synthesis, which would make the benchmark circular.
- Tube analysis-by-synthesis: not identifiable from audio, and slow.
- True-envelope or cepstral smoothing plus peak picking: the cepstral order acts as a ceiling.
- QCP/WLP: within noise in M0.

## Weak links

| Weak link | Fix to test |
|---|---|
| High F0 | Harmonic-domain likelihood plus pooling over intonation |
| Breathy voice | Per-harmonic SNR weights plus the tilt term |
| Nasal voices | Down-weight vowels before nasals, or energy below 1 kHz |
| Phone channels | Band masking, per-speaker mean normalisation, and a stress arm (300-3400 Hz codec band, 10-20 dB SNR) |
| H1*-H2* | Iseli correction with template formants (mu_v x s) and Hawks-Miller bandwidths |
| Personal baseline | Between-session variance from LibriSpeech chapters and Common Voice dates; local-level trend plus reliable-change index |
| Stress-0 vowels | Stress-specific norms or posterior weights, not dropping |

## Not checked by the researcher

- The number of stress-0 tokens in the Rainbow Passage.
- The accuracy of the crate's harmonic amplitudes at high F0.
- Nearey & Assmann 2007 and Anikin et al. 2023, which were not read in full.

## References

- Lee & Rose 1998: https://dsp-group.mit.edu/wp-content/uploads/2024/11/FreqencyWarping.pdf
- Nearey & Assmann 2007 (notes): https://rdrr.io/cran/phonTools/man/PSTM.html
- Barreda & Jaeger 2025: https://www.degruyterbrill.com/document/doi/10.1515/lingvan-2024-0239/html
- Turner et al. 2009: https://pmc.ncbi.nlm.nih.gov/articles/PMC2824129
- Lammert & Narayanan 2015: https://pmc.ncbi.nlm.nih.gov/articles/PMC4503663
- Saheer et al. 2010: https://publications.idiap.ch/attachments/reports/2010/Saheer_Idiap-RR-25-2010.pdf
- Chen, Whalen & Shadle 2019: https://haskinslabs.org/sites/default/files/files/Reprints/hl1934.pdf
- Wang & Quatieri 2010: https://www.ll.mit.edu/r-d/publications/high-pitch-formant-estimation-exploiting-temporal-change-pitch
- Mehta et al. 2012 (KARMA): https://arxiv.org/pdf/1107.0076
- Dissen & Keshet 2016: https://www.isca-archive.org/interspeech_2016/dissen16_interspeech.html
- Röbel & Rodet 2005: https://dafx.de/paper-archive/details/EDSTSaO17Gd_0LV03iwDfw
- Anikin, Barreda & Reby 2023: https://link.springer.com/article/10.3758/s13428-023-02288-x
