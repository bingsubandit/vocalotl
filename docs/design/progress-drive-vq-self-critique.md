# Self critique: progress claims, Drive and voice quality

Method: design-critique and accessibility checklists run on my own output (2026-12-17). Fixed items are listed; open items are owner questions in `progress-drive-vq-review-1.md`.

Found and fixed
- Phone sign-out sheet was cut off by the tab bar: the bar is hidden behind dialogs.
- Phone chart dates overlapped: every second date is shown under 560 px.
- Session page showed the old "difference only" strip beside the new voice card: review renders set the new claims too (`v=none&q=...`).
- Up/down sample session 2 gave +3.8 st, on the threshold: sample data changed to a clear 4.2 st.
- Voice quality badge "Change only" was unclear: now "Experimental".
- Missing divider after "Show more" in the Drive list.

Checks
- Colour never alone: every verdict has icon plus words; band is dashed, outside points are filled, within-noise points hollow.
- Copy: short sentences, standard action names (Download, Delete, Sign out, Sync now, Retry, Cancel, Refresh); no gender hues; verdicts are positions not grades.
- One filled primary per dialog; Delete is red outline, no new filled red.
- Targets 44 px on touch (existing button classes). Charts have role img with full text labels; values repeated as text.
- axe: no violations, 1440 and 390, light and dark.

Open risks
- Hit-rate wording may still read as too technical (owner question 3).
- The weight/breathiness noise bands are large, so most readings say "within noise". That is honest but can feel empty.
