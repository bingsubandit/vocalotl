# Vocalotl

Run `npm --prefix app run check` from the root. Start with `docs/plan.md` and consult `docs/research/` for evaluation protocols. Preserve consent and storage limits. Keep restricted datasets, recordings and credentials outside the checkout. For rehearsal use synthetic inputs only. Recover an existing job by source, inputs and artifacts before dispatch.

Work in a fresh clone. Never force-push main.
- No audio or large data in git; document how to fetch it. Exception: small synthetic test fixtures made from public-domain or CC0 voices, with their generator committed (for example `app/tests/fixtures/fixture.wav`, about 1.4 MB).

## Honest evaluation
- Never score a change on data used to fit or select it.
- Tune on development splits only.
- Write the expected results (pre-register them) and commit them before scoring a locked test set.
- Score each locked test set once per change, and report the result as it comes out.

## Long compute
- Jobs over about 10 minutes run on GitHub Actions, not on the 4-core dev box.

## UI design process (owner, 2026-12-12)
No UI implementation without owner-approved mockups. Every visual change goes through these phases:
1. **Design** (no app code): a design system plus high-fidelity static mockups in `docs/design/`. They follow https://github.com/anthropics/knowledge-work-plugins/tree/main/design, and the agent runs its design-critique and accessibility-review checklists on its own output before showing it.
2. **Owner review:** the owner's feedback is quoted verbatim, then a revision round, then the critique and accessibility checks again.
3. **Build:** only after approval, one screen at a time against the approved mockups.

Why: the first redesign was built from a written spec without approved mockups, and the owner found the result "still ugly and not well-designed".

## No AI art (owner, 2026-12-13)
No AI-drawn or generated illustrations, mascots or images anywhere: not in the app, the mockups or the docs. Visuals come from the data, typography, the Lucide icon set and the colour system, unless the owner supplies the art.

## No real users yet (owner, 2026-12-15)
"I already told you we don't have real users yet so stop worrying about backwards compatibility." Until launch: no migrations, upgrade paths, old-data handling or compatibility states. Change formats and methods directly.
