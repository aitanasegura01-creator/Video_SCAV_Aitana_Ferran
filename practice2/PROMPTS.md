# Prompts log – Practice 2 (Codec Wars)

## Exercise 1 - Agent setup and repository conventions

**Prompt**
> We are starting Practice 2 (Codec Wars) inside `practice2/`, which is a copy of `seminar2`. Before implementing new features, let's improve our agent setup and repository conventions:
>
> 1. **Rewrite `practice2/AI_CONTEXT.md`:** project goal, folder structure, coding & repo rules, testing instructions and lessons learned from Seminar 2.
> 2. **Create reusable slash commands in `.claude/commands/`:** `new-endpoint.md` (step-by-step checklist for any new endpoint) and `verify.md` (full pytest suite, PEP8, no video files staged, status summary).
> 3. **Constraints:** do not modify `seminar2`, `practice1`, or `first_seminar`. Do not commit any changes yet.

(Shortened; the full prompt is in the agent log.)

**What the agent did**
- Rewrote `AI_CONTEXT.md` for Practice 2 and created the `/new-endpoint` and `/verify` commands.
- Added the missing media extensions to the root `.gitignore` (`.webm`, `.ts`, `.m4s`, `.ivf`...).
- Added `flake8` to `requirements.txt` and a `.flake8` file (max line length 99).
- Wrapped two test lines that were longer than 99 characters (no change in behaviour).

**Our review and fixes**
- _To be filled in by the team._

**How it was verified**
- The commands inside `verify.md` were run: tests, PEP8 and staged files check.
