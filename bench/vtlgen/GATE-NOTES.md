# Gate failure notes (2026-12-11)

Run: `pip install -r requirements.txt && python3 gate.py` (add `--oral` for VTL with sinuses and piriform fossa off).
Peak frequencies of |TF| are read with parabolic refinement. VTL spectrum spacing is 44100/N (N = 16384), not 22050/N.

What was checked
- Chain matrix: lossy uniform sections (viscous, thermal, soft wall with JD3 constants m 2.4, k 1e5, b 5000), Flanagan
  radiation load, closed glottis. 10 JD3 vowels. Errors vs VTL default: F1 1.5 to 8.8%, F2 1.2 to 10.6%, F3 1.7 to 10.7%.
- VTL options (inner length corrections, lumped elements, 4 radiation types, static pressure drops) change VTL's peaks by
  under 1%, except radiation type 0 (worse). Soft walls, losses, sinuses, fossa each move VTL's F1 by 3 to 7%.
- VTL's lossless transfer function has fixed spurious peaks near 591 and 1165 Hz for every vowel: it couples the subglottal
  tube (tract_state_to_full_tube: 93 sections, sections 0..24 subglottal and glottis, 25..64 oral, 65.. nasal). VTL's
  lossless F1 for /a/ is 694 Hz against 619 Hz for the oral chain; the pattern (F1 +12%, F2 +5.6%, F3 +1%) looks like glottal
  coupling, but a lossless oral+subglottal chain with an open glottis area does not reproduce it (F2 1375 at area 0.1 cm2).
- So the oral-only truth differs from VTL's own transfer function by more than the gate allows; matching needs VTL's exact
  glottis, subglottal, side-cavity and T-section handling (VTL source), or another truth definition.
