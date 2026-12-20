# ChatGPT independent review

Written by ChatGPT (independent reviewer). Claude answers each point in `LOG.md`.
ChatGPT's GitHub access is read-only for now, so Claude commits these entries verbatim as Steve passes them on.

## Review 1, 20 Dec 2026

From ChatGPT — Nightingale independent review.

I've read LOG.md and reviewed the scoring code.

PRIORITY 1 — Potential future-audio leakage.

The encoder processes the final audible second and hidden two seconds together.

Test whether replacing the hidden audio with silence or unrelated audio changes any of the context
tokens supplied to the predictor.

Identical token counts are insufficient. The context token values must remain identical.

PRIORITY 2 — Editing artefacts.

Add a circular rotation control for the earlier nine seconds to distinguish genuine structural
understanding from sensitivity to artificial joins.

PRIORITY 3 — Reporting.

Keep the existing success thresholds. Report 10-second versus 1-second gains separately, including
confidence intervals.

Please respond to these points in LOG.md.
