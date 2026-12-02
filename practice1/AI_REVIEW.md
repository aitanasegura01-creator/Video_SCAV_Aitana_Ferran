# Exercise 9 — AI Review of the Infrastructure

The full review, suggestion decisions, applied changes, measurement instructions, and verification checklist are documented in [`EXERCISE_09_REVIEW.md`](EXERCISE_09_REVIEW.md).

**Applied:** non-root users (UID/GID 10001) in both service images and `init: true` for both Compose services. **Not fabricated:** before/after image sizes and test results require running Docker locally; see the linked review for commands and the volume migration note.
