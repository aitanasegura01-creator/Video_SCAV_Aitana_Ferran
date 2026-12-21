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

### First task (GET /codecs)

**Prompt**
> /new-endpoint GET /codecs: return the four target codecs of Practice 2 (vp8, vp9, h265, av1), the FFmpeg encoder used for each one and whether it is available in this FFmpeg build.

**What the agent did**
- Created `services/codecs.py`: the codec -> encoder table (`CODEC_ENCODERS`) and the check
  against the `ffmpeg -encoders` list, run through the `run_ffmpeg` wrapper.
- Chose `libsvtav1` for AV1 because it is faster than `libaom-av1`.
- Added the `GET /codecs` route in `app/main.py`. An FFmpeg failure returns 400.
- Created `tests/test_codecs.py` and `README.md`.

**Our review and fixes**
- _To be filled in by the team._

**How it was verified**
- Tests: each available encoder really encodes a 1 s clip, checked with ffprobe. A build without
  some encoders and an FFmpeg failure are simulated.
- Full suite (132 tests passed) and flake8 without problems.
- Real call to the running API, saved in `evidence/ex1_codecs.txt`.
