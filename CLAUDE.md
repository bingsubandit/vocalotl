# vocalotl: agent rules

Project plan: `docs/plan.md`. Research write-ups: `docs/research/`.

## Waiting on commands (cost)
- If a command is expected to finish in under about 4 minutes, run it in the foreground with a timeout below 300 s (for example `timeout 280`). The prompt cache then stays warm, whatever its lifetime.
- For anything longer, run it in the background (`run_in_background`, up to 2 h) and end the turn. The agent is woken once when the command exits.
- Never chain foreground chunks of about 10 minutes (`timeout 595` loops): each chunk is a turn and, with a 5-minute cache, a full-price re-read.
- For GitHub Actions jobs, start one background watcher loop that sleeps 60 s between checks and exits when the runs finish. Never poll in the foreground.
- A container restart kills background watchers, and they never report. Long jobs therefore run on GitHub Actions, which survives a restart. After a restart:
  1. Check the runs' status on GitHub (`gh api repos/bingsubandit/vocalotl/actions/runs/<id>`).
  2. Start one new watcher.
  3. Write outputs to the repo clone or the scratchpad, never only to process memory.

## Git
- Work in a fresh clone and push straight to `main` (`git push origin HEAD:main`). Never force-push `main`.
- Commit trailers:
  ```
  Co-Authored-By: Claude <Model> <noreply@anthropic.com>
  Claude-Session: <the session link given in your brief>
  ```
  Never copy the session link from another repo's instructions.
- No audio or large data in git; document how to fetch it. Exception: small synthetic test fixtures made from public-domain or CC0 voices, with their generator committed (for example `app/tests/fixtures/fixture.wav`, about 1.4 MB).

## Honest evaluation
- Never score a change on data used to fit or select it.
- Tune on development splits only.
- Write the expected results (pre-register them) and commit them before scoring a locked test set.
- Score each locked test set once per change, and report the result as it comes out.

## Long compute
- Jobs over about 10 minutes run on GitHub Actions, not on the 4-core dev box.
