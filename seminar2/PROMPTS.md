# Prompts log – Seminar 2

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
