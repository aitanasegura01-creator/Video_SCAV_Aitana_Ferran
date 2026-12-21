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
The agent improved our setup by rewriting AI_CONTEXT.md, creating the /new-endpoint and /verify commands, adding .webm, .ts, and .m4s to .gitignore, and configuring flake8 with a 99-character line limit. Both slash commands worked properly: /new-endpoint generated the full GET /codecs endpoint, and /verify confirmed 132 passing tests, PEP8 compliance, and no staged video files. We only had to fix three minor details: the task was misnumbered as "Exercise 2", the API title still read "Seminar 2", and the agent logs were exported into a nested practice2/practice2/ path.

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


**How it was verified**
- Tests: each available encoder really encodes a 1 s clip, checked with ffprobe. A build without
  some encoders and an FFmpeg failure are simulated.
- Full suite (132 tests passed) and flake8 without problems.
- Real call to the running API, saved in `evidence/ex1_codecs.txt`.

## Exercise 2 - Multi-codec converter (POST /convert)

**Prompt**
> /new-endpoint Implement `POST /convert` in `practice2/`: an endpoint that receives an uploaded video file and a target `codec` parameter (`vp8`, `vp9`, `h265`, or `av1`), transcodes the video using FFmpeg, and returns the converted video file.
>
> 1. **Containers & audio:** VP8/VP9 as `.webm` with Opus; H.265 as `.mp4` with AAC and `-tag:v hvc1`; AV1 as `.mp4` with AAC. Only the first audio track, in stereo.
> 2. **Encoders:** use the configurations of `services/codecs.py`, with a fast `libsvtav1` preset (8 or 10).
> 3. **Reusable service:** a single function with optional `bitrate` (kbit/s) and `height`, to be reused in exercises 3 and 4.
> 4. **Errors:** 422 for an unknown codec, 400 for a missing, empty or invalid video.
> 5. **Tests and evidence:** 1 s clips in the tests; ffprobe summary of 5 s of Big Buck Bunny in the 4 codecs.
> 6. **Constraints:** PEP8, clear comments, do not touch the other folders, do not commit.

(Shortened; the full prompt is in the agent log.)

**What the agent did**
- Extended `services/codecs.py`: each codec now has a `CodecConfig` (encoder, preset, default
  quality, audio encoder, container). It replaces the old `CODEC_ENCODERS` table.
- Created `services/transcode.py` with `transcode(input, output, codec, bitrate, height)`.
  Without `bitrate` it uses constant quality; with it, an average target bitrate.
- Added the `POST /convert` route in `app/main.py` and `tests/test_convert.py`.
- Chose preset 10 for AV1: in a quick test with 5 s of 1080p it took 11 s, against 25 s with
  preset 8.
- Problems found while testing the encoders: VP8 without a bitrate is limited to 256 kbit/s
  (fixed with `-crf 10 -b:v 8M`), and `libx265` and `libsvtav1` fail with odd sizes (the size
  is rounded down to even numbers).

**Our review and fixes**
All four codecs work properly and pass 163 tests, producing the following results on the 5-second Big Buck Bunny clip: VP8 (2.06 MB in 6.4 s), VP9 (0.82 MB in 39 s), H.265 (0.45 MB in 21 s), and AV1 (0.56 MB in 9.6 s). We accepted three sensible engineering choices made by the agent: using preset 10 for AV1 to keep encoding fast, capping VP8 at an 8 Mbit/s ceiling, and rounding output dimensions to even numbers. As a limitation, these file sizes cannot be used to fairly compare codec efficiency because each encoder uses its own default quality setting, which is precisely why Exercise 3 evaluates them at equal bitrate.

**How it was verified**
- Tests: codec, container, size and audio of every output checked with ffprobe, `bitrate` and
  `height` in the 4 codecs, and the 400/422 cases.
- Full suite (163 tests passed) and flake8 without problems.
- Real calls to the running API with Big Buck Bunny, saved in `evidence/ex2_convert.txt`.

## Exercise 3 - Codec wars (VP8 vs VP9 vs H.265 vs AV1)

**Prompt**
> Exercise 3 of Practice 2 (Codec Wars): Compare VP8, VP9, H.265, and AV1 at the exact same target bitrate (1000 kbit/s) using our full `/content/drive/MyDrive/S2_videos/bbb_20s.mp4` video.
>
> Follow these technical and architectural requirements:
> 1. **Reuse `transcode()` from Exercise 2:**
>    - Put the benchmark and VMAF evaluation logic inside `practice2/services/`.
>    - Directly call our existing `transcode()` helper from Exercise 2 with `bitrate=1000` (kbit/s) across all 4 codecs (`vp8`, `vp9`, `h265`, `av1`)—do not duplicate any FFmpeg transcoding code.
> 2. **Metrics & VMAF Configuration:**
>    - For each encoded output, measure: encoding time (s), output file size (bytes and MB), real bitrate (via `ffprobe`, kbit/s) and visual quality (VMAF score) against the original `bbb_20s.mp4`.
>    - Since our default FFmpeg build lacks `libvmaf`, use the binary in the `FFMPEG_VMAF` environment variable for the VMAF step, defaulting to `/content/ffmpeg-vmaf/ffmpeg`.
>    - Make sure the distorted and reference streams have the same resolution and pixel format and aligned timestamps before `libvmaf` (e.g. `[0:v]setpts=PTS-STARTPTS,format=yuv420p[dist];[1:v]setpts=PTS-STARTPTS,format=yuv420p[ref];[dist][ref]libvmaf=...`).
> 3. **Experiment Script & Evidence:**
>    - Create `practice2/scripts/ex3_codec_wars.py` that runs the full 4-codec benchmark and saves:
>      - `practice2/evidence/ex3_codec_wars.json` (results for all 4 codecs)
>      - `practice2/evidence/ex3_codec_wars.md` (Markdown comparison table)
>      - `practice2/evidence/ex3_codec_wars.png` (multi-panel chart: VMAF, file size and encoding time per codec)
> 4. **Tests:**
>    - Add `pytest` tests in `practice2/tests/` with short 1 s clips (mock VMAF or skip the VMAF test if `libvmaf` is not available).
> 5. **Course Constraint & Documentation:**
>    - **IMPORTANT:** Do NOT write the analysis of "When is AV1 worth it?". Per course rules, I will write it manually without AI. Leave a clear `TODO` placeholder for it in `practice2/PROMPTS.md`.
>    - Update `practice2/PROMPTS.md` with this prompt, follow PEP8, comment the code, do not touch `seminar2`, `practice1` or `first_seminar`, and do not commit yet.

**What the agent did**
- Created `services/vmaf.py` (VMAF score with the `FFMPEG_VMAF` build) and
  `services/benchmark.py` (calls `transcode()` for each codec and measures the output).
- Added an optional `binary` argument to `run_ffmpeg`, so the VMAF build also goes through the
  wrapper.
- Created `scripts/ex3_codec_wars.py`, which writes the JSON, the table and the chart.
- Problem found: WebM rounds the timestamps to milliseconds, so `libvmaf` compared many VP8/VP9
  frames with the previous frame of the reference. With the filter of the prompt, an exact copy
  of the original with millisecond timestamps scored 91.06 instead of 98.78. Fixed with
  `ts_sync_mode=nearest` (98.78 in both cases), and covered by a test.
- Problem found in the first run: VP9 did not respect the target. Its real video bitrate was
  1656 kbit/s, while the other three stayed between 1058 and 1080 (fixed in the follow-up).
- WebM does not store a bitrate per track, so the real video bitrate is computed from the packet
  sizes given by ffprobe, the same way for the 4 codecs.

**Follow-up prompt**
> Yes. Add optional maxrate/bufsize support to transcode() (we will also need it for the Exercise 4 ladder), use it so VP9 stays close to 1000 kbit/s, keep /convert working as before, and rerun the full benchmark. Then update the evidence files and run /verify.

**What the agent did (follow-up)**
- Added the optional `maxrate`, `bufsize` and `two_pass` arguments to `transcode()`. `/convert`
  does not use them, so its encoding settings are the same as before.
- `two_pass` was not in the prompt. It was added because one-pass `libvpx-vp9` ignored `maxrate`
  and `bufsize`: in a 360p test with a target of 180 kbit/s, the result was 294 with and without
  them. In a 320 px wide test with a target of 80, two passes gave 79 and one pass gave 125.
- The benchmark encodes VP9 with two passes, maxrate 1500k and bufsize 2000k. The other codecs
  still use one pass. The real VP9 bitrate is now 999 kbit/s, but its time includes both passes.

**Our review and fixes**
- _To be filled in by the team._

**How it was verified**
- Tests: the 4 codecs encoded for real with a 1 s clip (VMAF mocked), and real VMAF tests that
  are skipped when there is no `libvmaf`.
- Tests of the new options: the 4 encoders accept the limit, two passes work with VP8 and VP9, and
  incompatible options are rejected.
- Full suite (186 tests passed) and flake8 without problems.
- Full run with the 20 s clip, saved in `evidence/ex3_codec_wars.json`, `.md` and `.png`.

### When is AV1 worth it?

> **TODO (team):** write this analysis by hand, **without AI** (course rule), using the results in
> `evidence/ex3_codec_wars.md`.
