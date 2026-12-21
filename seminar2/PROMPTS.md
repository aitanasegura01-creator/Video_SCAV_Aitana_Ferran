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

---

## Exercise 3 - Chroma subsampling (`POST /chroma`, `POST /chroma/compare`)

**Prompt**
> Exercise 3 of the seminar: Create an endpoint to change the chroma subsampling format of a video (supporting 4:4:4, 4:2:2, and 4:2:0) and compare the resulting file sizes.
> Use FFmpeg (specifically mapping to pixel formats yuv444p, yuv422p, and yuv420p) and follow the same structure as the resolution endpoint (put the route/endpoint logic in app/ and the FFmpeg processing logic in services/).
> I also want the endpoint (or a dedicated comparison mode/response) to generate all three versions for a given input video and return a JSON comparing their output file sizes in bytes/MB and the percentage difference relative to the original.
> Add tests with pytest covering the three valid subsampling formats, verifying the size comparison output, and returning an HTTP 400 or 422 error if an invalid/non-existent subsampling value or missing video file is passed.
> Don't touch practice1 or first_seminar.

**What the agent did**
- `services/chroma.py`: conversion with libx264 + `-pix_fmt`, all audio tracks copied, and the size comparison.
- `app/main.py`: `POST /chroma` returns one converted MP4; `POST /chroma/compare` returns the JSON.
- `tests/test_chroma.py`: 15 tests (three formats, sizes and percentages, 422 and 400 errors).

**What we had to fix by hand**
- _No code changes were needed: the endpoints and all 37 tests worked on the first try. After the first run I had to ask the agent to save the size comparison as evidence in screenshots/ex3_size_comparison.txt and to use the 5 s BBB clip, because the 20 s clip was too slow on Colab. I checked that the tests pass and that both runs gave the same sizes._

**How it was verified**
- `pytest seminar2/tests -v` -> 37 passed.
- Manual test by the agent of `/chroma/compare` with the first 5 s of `bbb_20s.mp4` (1080p, 4:2:0, 1,069,022 bytes)
  (`screenshots/ex3_size_comparison.txt`):

| Format | Size (bytes) | Difference vs original |
|---|---|---|
| 4:4:4 | 1,054,093 | -1.40 % |
| 4:2:2 | 1,115,980 | +4.39 % |
| 4:2:0 | 1,046,586 | -2.10 % |

**How to read the results**
- Uncompressed, 4:4:4 has twice the samples of 4:2:0 and 4:2:2 has 1.33 times. After H.264 the differences are
  small, because BBB is already 4:2:0: converting it up only interpolates chroma and adds no real detail.
- 4:4:4 is smaller than 4:2:2 because x264 compresses its chroma more by default
  (`chroma_qp_offset` is 4 for 4:4:4 and -2 for the other two, read from the x264 info inside the files).
- The original was encoded with other settings, so part of each difference comes from re-encoding, not from the
  subsampling. The 4:2:0 row shows that effect alone.

---

## Exercise 4 - Video metadata (`POST /video-info`)

**Prompt**
> Exercise 4 of the seminar: Create an endpoint that receives a video file and returns a JSON with its relevant technical metadata.
> Use ffprobe with JSON output (`-print_format json -show_format -show_streams`) and follow our existing project structure (put the endpoint route in `app/` and the ffprobe parsing logic in `services/`).
> Extract at least these 8 fields from the video: codec, profile, level, bitrate, fps, pixel format (`pix_fmt`), resolution (width and height), and duration.
> Run this new endpoint on our 5s Big Buck Bunny clip and save the formatted JSON response as evidence in `seminar2/screenshots/ex4_video_info.json`.
> Add tests with pytest covering a valid video response (verifying all expected JSON fields) and error handling (returning HTTP 400 or 422 if the file is missing, invalid, or corrupted).
> Also update `PROMPTS.md` with the prompt and verification summary for Exercise 4.
> Don't touch `practice1` or `first_seminar`.

**What the agent did**
- `services/video_info.py`: reads the ffprobe JSON with the existing `probe_json` wrapper (`-of json` is the same
  option as `-print_format json`) and converts the values: level `40` -> `"4.0"`, fps `"30/1"` -> `30.0`.
- `app/main.py`: `POST /video-info` returns the JSON.
- Added a ninth field, `overall_bitrate` (whole file), because `bitrate` is only the video stream.
- Values that the file does not provide are `null` (e.g. MKV files often have no bitrate per stream).
- Images are rejected with 400, because ffprobe opens them as if they were videos.
- `tests/test_video_info.py`: 9 tests (all fields, 29.97 fps, MKV, and errors: missing, empty, text, corrupted,
  audio-only and image files).

**What we had to fix by hand**
- _The code worked on the first try: all 46 pytest tests passed and the JSON output was generated correctly on the first attempt. On its own initiative, the agent also included overall_bitrate (total file bitrate) alongside the video stream bitrate, which is a useful addition so I decided to keep it. The agent checked that all extracted values match the output of running ffprobe directly on the same clip, and I reviewed the JSON. The agent also pointed out a minor limitation: since ffprobe only inspects container and stream headers, a file with valid headers but corrupted frame payloads could still return an HTTP 200 response._

**How it was verified**
- `pytest seminar2/tests -v` -> 46 passed.
- Run by the agent on the first 5 s of `bbb_20s.mp4` (`screenshots/ex4_video_info.json`): H.264 High@4.0, yuv420p,
  1920x1080, 30 fps, 5.07 s, 1.30 Mb/s video and 1.69 Mb/s in total. The values match the direct `ffprobe` output.
