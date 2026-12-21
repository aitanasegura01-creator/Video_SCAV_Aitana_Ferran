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
- _To be filled in by the team._

**How it was verified**
- Tests: codec, container, size and audio of every output checked with ffprobe, `bitrate` and
  `height` in the 4 codecs, and the 400/422 cases.
- Full suite (163 tests passed) and flake8 without problems.
- Real calls to the running API with Big Buck Bunny, saved in `evidence/ex2_convert.txt`.
