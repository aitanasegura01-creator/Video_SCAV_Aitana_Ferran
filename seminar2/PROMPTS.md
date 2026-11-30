# Prompts log – Seminar 2

## Exercise 1 - AI context (`AI_CONTEXT.md`)

**Tools used**
- Claude (chat, claude.ai) as a step-by-step guide: it helped set up Colab + GitHub and drafted `AI_CONTEXT.md` and `EX1_COMPARISON.md` (we reviewed them).
- Claude Code (Opus 5.5) as the coding agent, in the Colab terminal.

**Prompt given to the agent** (identical in both runs, suggested by the Claude chat; kept short and vague on purpose to test the effect of the context file)
> Add an endpoint to the seminar2 API that changes the resolution of a video using FFmpeg. Add tests for it.

**Method**
- Run A: branch `ex1-no-context`, no context file. Log: `agent_logs/ex1_log_no_context.txt`
- Run B: branch `ex1-with-context`, fresh session, `CLAUDE.md` imports `AI_CONTEXT.md`. Log: `agent_logs/ex1_log_with_context.txt`
- Comparison and conclusion: `EX1_COMPARISON.md`. Run B was kept and merged into `main`.

**What we had to fix by hand**
- The first PR merged the wrong branch (run A). Fixed with `git revert` + merging `ex1-with-context`.
- Exported logs were saved in the wrong folder; moved them to `agent_logs/`.

**How it was verified**
- `pytest seminar2/tests -v` on both branches (A: 13 passed, B: 11 passed).
- `/memory` in Claude Code showed `AI_CONTEXT.md` was loaded in run B.

---

## Exercise 2 - Resolution (`POST /resolution`)

**Prompts**
1. First version of the endpoint: same prompt as ex1 run B (see Exercise 1).
2. Improvement prompt, suggested by the Claude chat (log line 288):
   > Improve the POST /resolution endpoint in seminar2: 1. Keep ALL audio tracks... 2. Make width and height
   > optional: if only one is given, calculate the other one keeping the aspect ratio... Add tests... Don't commit.
3. My own prompt (log line 620):
   > In seminar2, modify the existing POST /resolution endpoint with the following requirements:
   > 1. Preserve ALL audio tracks... 2. Automatic Aspect Ratio Scaling & Validation (calculated side must be even,
   > neither given -> 422)... 3. Add Tests: audio track preservation, proportional scaling (even rounding), 422 error.

Agent log: `agent_logs/ex2_log.txt` (same session as ex1 run B).

**What the agent did**
- Prompt 2: added `-map 0` (all tracks), audio copied without re-encoding, optional width/height with
  FFmpeg `scale=W:-2` / `-2:H` (keeps aspect ratio, even number), 422 if none is given.
- Prompt 3: the code already met my requirements, so it only added tests: audio bit-exact (MD5 of the
  audio packets), width-only rounding to an even number, video without audio. 22 tests in total.

**What we had to fix by hand**
- I typed `clear` instead of `/clear`, so the session was not reset and the chat prompt was sent before mine.
  I found it by reading the exported log. No code had to be changed by hand.

**How it was verified**
- `pytest seminar2/tests -v` -> 22 passed.
- Manual test with 10 s of the original BBB (2 audio tracks) and `width=640` (`screenshots/ex2_ffprobe.txt`):
  - The INPUT has 2 audio tracks (mp3 and ac3) and the OUTPUT also has 2, with the same codecs and channels. None was lost.
  - With width=640 the output is 640x360, because 1920/640 = 3 and 1080/3 = 360. The 16:9 aspect ratio is kept and the height is even.
