# Prompts log – Seminar 2

## How AI was used

**Tools used**
- Claude (chat, claude.ai) as a step-by-step guide: it helped set up Colab + GitHub, drafted `AI_CONTEXT.md` and `EX1_COMPARISON.md` (we reviewed them), and helped to reorganise this file.
- Claude Code (Opus 5.5) as the coding agent, in the Colab terminal.
- Gemini, only in Exercise 10, to compare it with Claude Code.
- The prompts from Exercise 3 to 10 were written by us. The Claude chat gave us feedback on how to write good prompts, gave us the Colab/Git commands, and asked us questions with the facts so we could write the "Our review and fixes" texts ourselves.
- The Exercise 9 explanation paragraph was written without AI, as the course requires.

---

## Exercise 1 - AI context (`AI_CONTEXT.md`)

**Prompt given to the agent** (identical in both runs, suggested by the Claude chat; kept short and vague on purpose to test the effect of the context file)
> Add an endpoint to the seminar2 API that changes the resolution of a video using FFmpeg. Add tests for it.

**Method**
- Run A: branch `ex1-no-context`, no context file. Log: `agent_logs/ex1_log_no_context.txt`
- Run B: branch `ex1-with-context`, fresh session, `CLAUDE.md` imports `AI_CONTEXT.md`. Log: `agent_logs/ex1_log_with_context.txt`
- Comparison and conclusion: `EX1_COMPARISON.md`. Run B was kept and merged into `main`.

**What the agent did**
- In each run it added a resolution endpoint to the seminar2 API, with its tests.

**Our review and fixes**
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
   > Improve the POST /resolution endpoint in seminar2:
   > 1. Keep ALL audio tracks of the input video. Right now if the input has 2 audio tracks (e.g. Big Buck Bunny has mp3 + ac3) the output only keeps one.
   > 2. Make width and height optional: if only one is given, calculate the other one keeping the aspect ratio (it must still be an even number). If none is given, return 422.
   >
   > Add tests for both changes (use a synthetic test video with 2 audio tracks). Update README.md. Don't commit.
3. Our own prompt (log line 620):
   > In seminar2, modify the existing POST /resolution endpoint with the following requirements:
   >
   > 1. Preserve ALL audio tracks: Ensure that all original audio tracks are kept and maintained in the output without loss, merging, or omission.
   > 2. Automatic Aspect Ratio Scaling & Validation:
   >    - If only width OR height is provided, calculate the missing dimension automatically while maintaining the original aspect ratio.
   >    - Ensure the calculated dimension is an even number (divisible by 2), as H.264 with 4:2:0 chroma subsampling requires even dimensions.
   >    - If neither width nor height is provided, return a 422 status code error.
   > 3. Add Tests: Write comprehensive tests covering audio track preservation, proportional scaling (including even-number rounding), and the 422 validation error.
   >
   > Don't commit.

Agent log: `agent_logs/ex2_log.txt` (same session as ex1 run B).

**What the agent did**
- Prompt 2: added `-map 0:v:0 -map 0:a?` (first video track and all audio tracks), audio copied without re-encoding, optional width/height with
  FFmpeg `scale=W:-2` / `-2:H` (keeps aspect ratio, even number), 422 if none is given.
- Prompt 3: the code already met our requirements, so it only added tests: audio bit-exact (MD5 of the
  audio packets), width-only rounding to an even number, video without audio. 22 tests in total.

**Our review and fixes**
- We typed `clear` instead of `/clear`, so the session was not reset and the chat prompt was sent before ours.
  We found it by reading the exported log. No code had to be changed by hand.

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

Agent log: `agent_logs/ex3_log.txt`.

**What the agent did**
- `services/chroma.py`: conversion with libx264 + `-pix_fmt`, all audio tracks copied, and the size comparison.
- `app/main.py`: `POST /chroma` returns one converted MP4; `POST /chroma/compare` returns the JSON.
- `tests/test_chroma.py`: 15 tests (three formats, sizes and percentages, 422 and 400 errors).

**Our review and fixes**
- No code changes were needed: the endpoints and all 37 tests worked on the first try.
- The 20 s clip was too slow on Colab, so the agent used the first 5 s. We then asked it to repeat the comparison on the same 5 s clip and save it as evidence in `screenshots/ex3_size_comparison.txt`.
- We checked that the tests pass and that both runs gave the same sizes.

**How it was verified**
- `pytest seminar2/tests -v` -> 37 passed.
- Manual test by the agent of `/chroma/compare` with the first 5 s of `bbb_20s.mp4` (1080p, 4:2:0, 1,069,022 bytes)
  (`screenshots/ex3_size_comparison.txt`):

| Format | Size (bytes) | Difference vs original |
|---|---|---|
| 4:4:4 | 1,054,093 | -1.40 % |
| 4:2:2 | 1,115,980 | +4.39 % |
| 4:2:0 | 1,046,586 | -2.10 % |

**How to read the results** (written by the agent, reviewed by us)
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

Agent log: `agent_logs/ex4_log.txt` (same session as Exercise 3, so it starts with that conversation).

**What the agent did**
- `services/video_info.py`: reads the ffprobe JSON with the existing `probe_json` wrapper (`-of json` is the same
  option as `-print_format json`) and converts the values: level `40` -> `"4.0"`, fps `"30/1"` -> `30.0`.
- `app/main.py`: `POST /video-info` returns the JSON.
- Added a ninth field, `overall_bitrate` (whole file), because `bitrate` is only the video stream.
- Values that the file does not provide are `null` (e.g. MKV files often have no bitrate per stream).
- Images are rejected with 400, because ffprobe opens them as if they were videos.
- `tests/test_video_info.py`: 9 tests (all fields, 29.97 fps, MKV, and errors: missing, empty, text, corrupted,
  audio-only and image files).

**Our review and fixes**
- No code changes were needed: all 46 tests passed on the first try.
- The agent added `overall_bitrate` on its own initiative. We decided to keep it, because it is a useful addition to the video stream bitrate.
- We reviewed the JSON. The agent checked that the values match the direct `ffprobe` output.
- Limitation pointed out by the agent: `ffprobe` only inspects the headers, so a file with valid headers but corrupted frames could still return HTTP 200.

**How it was verified**
- `pytest seminar2/tests -v` -> 46 passed.
- Run by the agent on the first 5 s of `bbb_20s.mp4` (`screenshots/ex4_video_info.json`): H.264 High@4.0, yuv420p,
  1920x1080, 30 fps, 5.07 s, 1.30 Mb/s video and 1.69 Mb/s in total. The values match the direct `ffprobe` output.

---

## Exercise 5 - The BBB container (`POST /bbb-container`)

**Prompt 1**
> Exercise 5 of the seminar (The BBB container): Create an endpoint that takes our Big Buck Bunny video, cuts it to 20 seconds, extracts and transcodes its audio into three separate formats, and packages the video stream plus all 3 audio tracks into a single final `.mp4` container using FFmpeg.
> Follow our existing project structure (put the endpoint route in `app/` and the FFmpeg processing logic in `services/`).
>
> Specifically, the pipeline should:
> 1. Trim the video to 20 seconds (default duration=20s, configurable via parameter so tests can run faster).
> 2. Export/encode the audio into three tracks:
>    - Track 1: AAC mono (`-c:a aac -ac 1`)
>    - Track 2: MP3 stereo with a lower bitrate (`-c:a libmp3lame -ac 2 -b:a 96k`)
>    - Track 3: AC3 (`-c:a ac3`)
> 3. Multiplex/package the 20s video stream + the 3 audio tracks into a single `.mp4` file using `-map` flags so all 4 streams are preserved.
>
> Run this endpoint on the full Big Buck Bunny video (20s duration) and save the `ffprobe` output of the resulting `.mp4` file—clearly showing the 4 tracks (1 video + 3 audio)—to `seminar2/screenshots/ex5_ffprobe.txt`.
> Note: Processing the 20-second clip can be slow, so make sure automated `pytest` tests use a very short clip (e.g., 1–2 seconds) to keep the test suite fast. Cover valid multi-track generation (verifying 4 streams with `ffprobe`) and error handling (HTTP 400/422 for invalid/missing inputs).
> Update `PROMPTS.md` with this prompt and verification notes. Don't touch `practice1` or `first_seminar`.

**Prompt 2** (change after reviewing the first version)
> Update the Exercise 5 implementation in `services/` and `app/` so that it explicitly generates the three separate audio files first before packaging them into the final container:
> 1. Trim the Big Buck Bunny video to 20 seconds (keeping the configurable duration parameter for fast tests).
> 2. Export the audio into three separate standalone files:
>    - `audio_aac_mono.aac` (AAC mono: `-c:a aac -ac 1`)
>    - `audio_mp3_stereo.mp3` (MP3 stereo with lower bitrate: `-c:a libmp3lame -ac 2 -b:a 96k`)
>    - `audio_ac3.ac3` (AC3: `-c:a ac3`)
> 3. Package/multiplex the 20s video stream together with those three exported audio files (`.aac`, `.mp3`, and `.ac3`) into a single final `.mp4` container using FFmpeg `-map` flags so all 4 tracks are preserved.
>
> Update the `pytest` tests to also verify that the three intermediate audio files (`.aac`, `.mp3`, `.ac3`) are created properly (using a short 1–2s clip for speed), re-run the endpoint on the 20s Big Buck Bunny clip to overwrite `seminar2/screenshots/ex5_ffprobe.txt` with the updated `ffprobe` output, and update `PROMPTS.md` to reflect this change. Do not touch `practice1` or `first_seminar`.

Agent log: `agent_logs/ex5_log.txt`.

**What the agent did**
- Prompt 1: one FFmpeg command did the trim, the three encodes and the packaging, without separate audio files.
- Prompt 2: `services/container.py` now has one function per step, and the old single command was removed:
  1. `trim_video`: cuts the clip without re-encoding (`-c copy`; the cut starts at 0, so no quality is lost).
  2. `export_audio_files`: creates `audio_aac_mono.aac`, `audio_mp3_stereo.mp3` and `audio_ac3.ac3`.
  3. `package_tracks`: packages the clip's video and the three files with `-map` and `-c copy`.
- The agent added an `aresample` filter to the export: raw audio files do not store a start time, so audio that starts
  later than the video would lose its sync. The filter fills that gap with silence.
- `app/main.py`: `POST /bbb-container` with `duration` (default 20, from 1 to 600 s). The three audio files are
  temporary: they are deleted with the work folder and only the MP4 is returned.
- `tests/test_container.py`: 14 tests with a 2 s synthetic video. Two are new: the three files are created with the
  right format, codec, channels and duration; and the MP3 and AC3 packets in the MP4 are the same as in the files.

**Our review and fixes**
- The first version packaged the tracks directly, without creating separate audio files. We sent a second prompt asking to export the `.aac`, `.mp3` and `.ac3` files before packaging them.
- We checked the updated `screenshots/ex5_ffprobe.txt`: the three audio files are created and the final MP4 has the four streams (one video and three audio tracks).
- We noted that the AC3 track keeps the channel layout of the source: 5.1 for `bbb_20s.mp4` and stereo for the full film.

**How it was verified**
- All of `seminar2/tests` -> 60 passed (run by the agent in two halves at the same time).
- Run by the agent through the HTTP API with the 20 s clip (`bbb_20s.mp4`): HTTP 200 in about 3 s, 6.9 MB output
  (`screenshots/ex5_ffprobe.txt`, which also includes the three exported files):

| Track | Codec | Channels | Bitrate | Duration |
|---|---|---|---|---|
| 0 | H.264 1920x1080 | - | 2.13 Mb/s | 20.00 s |
| 1 | AAC | 1 (mono) | 69 kb/s | 20.03 s |
| 2 | MP3 | 2 (stereo) | 96 kb/s | 20.02 s |
| 3 | AC3 | 6 (5.1) | 448 kb/s | 20.00 s |

- Also run with the full film (`bbb_1080p.mp4`) cut to 20 s: HTTP 200 in about 6 s, with the same 4 tracks.
- AC3 keeps the channels of the first audio track of the input: 5.1 with `bbb_20s.mp4` (its only track is AC3 5.1)
  and stereo with the full film (its first track is MP3 stereo).
- Both outputs decode without errors, and the MD5 of the first 500 video packets is the same as in the inputs, so
  the video was not altered.
- Sync check with a synthetic video whose audio starts 0.5 s late: the three tracks also start at about 0.5 s
  (0.49-0.51 s).

---

## Exercise 6 - Track counter (`POST /tracks`)

**Prompt**
> Exercise 6 of the seminar (Track counter): Create an endpoint that reads an `.mp4` file and returns a JSON indicating the total number of tracks (`track_count`) along with a list containing the index, type (`codec_type`, e.g., video/audio), and codec (`codec_name`, e.g., h264, aac, mp3, ac3) of each track.
> Use `ffprobe` (`-print_format json -show_streams`) and follow our existing project structure (put the endpoint route in `app/` and the track inspection logic in `services/`).
>
> Test this new endpoint using the multi-track `.mp4` file generated in Exercise 5 (which contains 1 video track and 3 audio tracks: AAC, MP3, and AC3; generate it again by calling the Exercise 5 endpoint on bbb_20s.mp4) and save the formatted JSON response as evidence in `seminar2/screenshots/ex6_tracks.json`.
> Add tests with `pytest` verifying:
> 1. A single-track or standard video file response.
> 2. A multi-track `.mp4` file response (verifying `track_count == 4` and the exact types and codecs of all tracks).
> 3. Error handling (returning HTTP 400 or 422 if the file does not exist or is invalid).
>
> Update `PROMPTS.md` with the prompt and verification summary for Exercise 6. Do not touch `practice1` or `first_seminar`.

Agent log: `agent_logs/ex6_log.txt`.

**What the agent did**
- `services/tracks.py`: `get_tracks` reads the ffprobe JSON with the existing `probe_json` wrapper (`-of json` is the
  same option as `-print_format json`) and keeps the index, type and codec of each stream.
- `app/main.py`: `POST /tracks` returns the JSON.
- Files that are not MP4/MOV are rejected with 400, because ffprobe also opens images and even some `.txt` files.
  This also rejects valid videos in other containers, such as MKV.
- `tests/test_tracks.py`: 10 tests (one track, video + audio, the 4 tracks of a file made with `/bbb-container`, and
  errors: missing, empty, text, corrupted and image files).

**Our review and fixes**
- No code changes were needed: all 70 tests passed with a single prompt.
- The agent restricted the input to MP4/MOV on its own initiative, so valid MKV files are rejected. We decided to keep it, because the exercise is about `.mp4` files.
- We checked `screenshots/ex6_tracks.json`: it lists the 4 tracks (h264, aac, mp3 and ac3).

**How it was verified**
- `pytest seminar2/tests` -> 70 passed.
- Run by the agent through the HTTP API: `/bbb-container` with `bbb_20s.mp4` (20 s), and then `/tracks` with the
  returned MP4 (`screenshots/ex6_tracks.json`): `track_count` 4, with video h264 and audio aac, mp3 and ac3. The
  values match the direct `ffprobe` output.

---

## Exercise 7 - Macroblocks and motion vectors (`POST /motion-vectors`)

**Prompts**
1. First prompt:
> Exercise 7 of the seminar (Macroblocks & motion vectors): Create an endpoint that receives a video and generates an output video visualizing its macroblocks and motion vectors using FFmpeg.
> Follow our existing project structure (put the endpoint route in `app/` and the FFmpeg processing logic in `services/`).
> Run the endpoint on our 5s Big Buck Bunny clip and extract a few sample frames as PNG images in `seminar2/screenshots/` (e.g., `ex7_frame1.png`, `ex7_frame2.png`, `ex7_frame3.png`) so we can visually inspect the result.
> Add tests with `pytest` covering valid video generation and error handling (HTTP 400/422 for missing or invalid files).
> Update `PROMPTS.md` with this prompt. Do not touch `practice1` or `first_seminar`.
> Before implementing it, show me the exact FFmpeg command you plan to use.

2. After reviewing the command:
> Yes, implement it with the HTTP 400 for unsupported codecs. In PROMPTS.md, write down that drawgrid is only a fixed 16x16 grid and not the real macroblock partitions, and that codecview=block=true crashes in our FFmpeg version.

**FFmpeg command**
```bash
ffmpeg -y -hide_banner -flags2 +export_mvs -i input.mp4 -map 0:v:0 -map 0:a? \
  -vf "drawgrid=width=16:height=16:thickness=1:color=white@0.25,codecview=mv=pf+bf+bb" \
  -c:v libx264 -preset veryfast -crf 18 -pix_fmt yuv420p -c:a copy -movflags +faststart output.mp4
```

Agent log: `agent_logs/ex7_log.txt`.

**What the agent did**
- Tested the command before writing code, and showed it to us for approval.
- `services/motion.py`: `check_codec` rejects unsupported codecs and `draw_motion_vectors` runs the command.
- `app/main.py`: `POST /motion-vectors` returns the MP4.
- `tests/test_motion.py`: 11 tests (valid output, arrows drawn, grid every 16 pixels, MPEG-4 and MPEG-2 inputs, and
  errors: missing, empty, text, audio-only, H.265 and VP9 files).

**Limitations**
- `drawgrid` is only a fixed 16x16 grid drawn on top of the image. It is not read from the video, so it does **not**
  show the real macroblock partitions (16x8, 8x8, 4x4...). The arrows are the real vectors stored in the video.
- `codecview=block=true`, the FFmpeg option for drawing the blocks, **crashes in our FFmpeg version** (6.1.1-3ubuntu5):
  `corrupted double-linked list`, exit code 134. It failed in every run, also with one thread, so we do not use it.
- I-frames have no motion vectors, so they only show the grid.
- FFmpeg does not export the vectors of H.265 or VP9 (the video comes out without arrows and without any error), so
  codecs other than H.264, MPEG-4 and MPEG-2 return 400.
- Videos with rotation metadata (e.g. vertical phone videos): FFmpeg rotates the image but not the vectors, so the
  arrows are drawn in the wrong place. Not handled.

**Our review and fixes**
- We asked to see the FFmpeg command before the implementation. The first command that the agent proposed is the one shown above in "FFmpeg command".
- What was wrong: `drawgrid` only draws a fixed 16x16 grid, not the real H.264 macroblock partitions, and FFmpeg's own option (`codecview=block=true`) crashes in our version (see Limitations). The agent reported both problems when it showed us the command, and we asked it to document them.
- What was correct: the motion vectors worked on the first try (`-flags2 +export_mvs` before `-i`, with `codecview=mv=pf+bf+bb`).
- We inspected the three PNG frames: frame 1 (I-frame, 0 s) shows only the grid; frames 2 and 3 show many arrows on the moving rabbit and almost none on the static sky.
- At 1080p the arrows are very small and hard to read without zooming in.

**Output video (bbb_20s, motion vectors + 16x16 grid):** https://drive.google.com/file/d/1WnCeZxh8_D_kbyOwOuYKnt_qYAh_vh5G/view?usp=sharing

**How it was verified**
- All of `seminar2/tests` -> 81 passed (11 new + 70 existing, run by the agent in separate parts).
- Run by the agent through the HTTP API (uvicorn + curl) with a 1080p clip of about 5 s, cut from `bbb_20s.mp4` because there was
  no 5 s clip in Drive: HTTP 200, 10.4 MB, 152 frames, AC3 audio kept, and it decodes without errors.
- Frames taken from that output: `screenshots/ex7_frame1.png` (0 s, I-frame: only the grid), `ex7_frame2.png` (2.5 s)
  and `ex7_frame3.png` (3 s), both with arrows on the moving rabbit.

---

## Exercise 8 - YUV histogram (`POST /histogram`)

**Prompt**
> Exercise 8 of the seminar (YUV histogram): Create an endpoint that receives a video and outputs a video showing the real-time YUV histogram alongside (or overlaid on) the original video, with the Y, U, and V components clearly separated.
> Use FFmpeg's `histogram` filter (`-vf "split=2[a][b];[b]histogram=display_mode=stack[h];[a][h]hstack"` or a clean overlay/parade layout) and follow our existing project structure (put the endpoint route in `app/` and the FFmpeg processing logic in `services/`).
> Run this endpoint on our 5s Big Buck Bunny clip and save a representative frame as PNG in `seminar2/screenshots/ex8_histogram.png`.
> Add `pytest` tests verifying valid video output generation (checking that the output file exists, is a valid non-empty video stream, and has expected dimensions) and error handling (returning HTTP 400 or 422 for missing, invalid, or non-video files).
> Update `PROMPTS.md` with this prompt. Do not touch `practice1` or `first_seminar`.

**FFmpeg command** (`drawtext` filters for the Y, U and V labels omitted)
```bash
ffmpeg -y -hide_banner -i input.mp4 -filter_complex "
  [0:V:0]pad=ceil(iw/2)*2:ceil(ih/2)*2,split=2[video][copy];
  [copy]format=yuv420p|yuv422p|yuv444p|yuvj420p|yuvj422p|yuvj444p,histogram=display_mode=stack:colors_mode=coloronblack[hist];
  [hist][video]scale2ref=w=trunc(ih/4)*2:h=ih:flags=area[panel][original];
  [original][panel]hstack,format=yuv420p[out]" \
  -map "[out]" -map 0:a? -c:v libx264 -preset veryfast -crf 18 -c:a copy -movflags +faststart output.mp4
```

Agent log: `agent_logs/ex8_log.txt`.

**What the agent did**
- `services/histogram.py`: `draw_histogram` runs the command and `check_is_video` rejects files that are not videos.
- `app/main.py`: `POST /histogram` returns the MP4.
- Changes to the filter suggested in the prompt: the histogram is a fixed 256x636 image and `hstack` needs equal
  heights, so the panel is scaled to the video height. It also adds colors and Y/U/V labels.
- FFmpeg opens images and `.txt` files as if they were videos, so they are rejected with 400 (also MP3 cover images).
- `tests/test_histogram.py`: 14 tests (valid output and dimensions, bars at the right Y, U and V levels for a red and
  a blue video, other pixel formats, odd dimensions, and errors: missing, empty, text, image and audio-only files).
- The first version scaled the panel with `flags=neighbor`. The red/blue test failed because thin bars disappeared in
  small videos; the agent fixed it with `flags=area`.

**Limitations**
- Each plot is scaled to its own maximum, so the heights cannot be compared between Y, U and V.
- In videos less than about 512 pixels high the panel has fewer than 256 columns, so neighbouring levels are merged.
- The labels need a system font (Colab has one).

**Our review and fixes**
- We did not change the code by hand. The agent fixed two issues during the implementation: the panel height (`hstack` needs equal heights) and thin bars that disappeared in small videos, found by the red/blue test.
- We checked `screenshots/ex8_histogram.png`: the original video is on the left and the three coloured Y, U and V graphs are on the right.
- We noted that each graph is scaled to its own maximum, so the heights cannot be compared between channels.

**How it was verified**
- All of `seminar2/tests` -> 95 passed (14 new + 81 existing, run by the agent in separate parts).
- Run by the agent through the HTTP API (uvicorn + curl) with a 1080p clip of 5 s, cut from `bbb_20s.mp4` (seconds 5
  to 10) because there was no 5 s clip in Drive: HTTP 200, 2.2 MB, 2460x1080, 150 frames, AC3 audio kept, and it
  decodes without errors.
- Frame at 2.5 s of that output: `screenshots/ex8_histogram.png`, with the three plots separated and labelled.

---

## Exercise 9 - GOP explorer (`POST /gop`)

**Prompt**
> Exercise 9 of the seminar (GOP explorer): Create an endpoint that receives a video file and returns a JSON containing the frame type sequence (`I`, `P`, `B`) and the size in bytes of every frame, along with summary statistics (counts of I/P/B frames, average size per frame type, and total size).
> Use `ffprobe` with `-show_frames` (specifically extracting `pict_type` and `pkt_size` in JSON format) and follow our existing project structure (put the endpoint route in `app/` and the ffprobe/encoding logic in `services/`).
>
> Run an experiment comparing different GOP configurations on our 5s Big Buck Bunny clip:
> 1. Encode the 5s clip with different combinations of `-g` (e.g., 12, 60, and 250) and `-bf` (e.g., 0 and 2) using FFmpeg.
> 2. Pass each encoded version through the new endpoint and compile a summary comparing the count of I/P/B frames, the average byte size of each frame type, and the total size for each configuration.
> 3. Save this comparison JSON as evidence in `seminar2/screenshots/ex9_gop_comparison.json` (and optionally generate a PNG chart comparing frame sizes across configurations in `seminar2/screenshots/ex9_gop_chart.png`).
>
> Add `pytest` tests verifying:
> - A valid video response (confirming the frame sequence contains `I` frames and all frame sizes are greater than 0).
> - Error handling (returning HTTP 400 or 422 for missing, invalid, or non-video files).
>
> Important constraint: Do NOT write the analytical explanation paragraph interpreting the GOP results—per course rules, I will write that explanation manually without AI. Leave a placeholder or omit it.
> Update `PROMPTS.md` with this prompt. Do not touch `practice1` or `first_seminar`.

**FFmpeg commands**
```bash
# endpoint
ffprobe -v error -hide_banner -select_streams V:0 -show_frames -show_entries frame=pict_type,pkt_size -of json input.mp4
# experiment: G = 12, 60, 250 and BF = 0, 2
ffmpeg -y -hide_banner -i clip.mp4 -map 0:V:0 -c:v libx264 -preset medium -crf 23 -pix_fmt yuv420p -g G -bf BF output.mp4
```

Agent log: `agent_logs/ex9_log.txt`.

**What the agent did**
- `services/gop.py`: `get_gop` reads the frames and computes the statistics; `encode_gop` encodes one configuration.
  Files that are not videos are rejected with `check_is_video`, from exercise 8.
- `app/main.py`: `POST /gop` returns the JSON.
- `scripts/ex9_gop_experiment.py`: runs the 6 configurations and writes the JSON and the chart (`matplotlib` added to
  `requirements.txt`).
- `tests/test_gop.py`: 10 tests (sequence, sizes and statistics, `-g` and `-bf` respected, and errors: missing, empty,
  text, image and audio-only files).

**Conditions of the experiment**
- `-g` and `-bf` are maximums. The other x264 options are the default ones, so x264 can also insert I-frames at scene
  cuts and choose how many B-frames to use.
- The quality setting is constant (CRF 23), not the bitrate.
- Frames are in display order. The total size only counts the video frames, not the MP4 container.

**Explanation of the results** (written manually, without AI, as required by the course rules)

As the GOP size (-g) increases from 12 to 60 and 250, the number of I-frames drops from 14 down to 4 and 3, cutting the total file size by more than half (from ≈2.92 MB to ≈1.31 MB). This happens because I-frames are encoded independently like full images (≈152–174 KB each), whereas P-frames (≈6–10 KB) and B-frames (≈2.75 KB) only store motion vectors and differences relative to neighboring frames. Enabling bidirectional prediction (-bf 2) replaces most P-frames with B-frames, which are roughly three to four times smaller than P-frames, reducing the file size even further. While -g 250 -bf 2 produces the smallest file (1,312,850 bytes), using such large GOPs all the time hurts seeking performance (players must decode from a distant I-frame) and increases latency due to frame reordering. Finally, even with -g 250 on a 150-frame clip, we still see 3 I-frames instead of 1 because libx264 has scene-cut detection enabled by default, automatically inserting extra keyframes whenever an abrupt visual transition occurs.

**Our review and fixes**
- No code changes were needed: all 105 tests passed with a single prompt.
- The agent added `scripts/ex9_gop_experiment.py` on its own initiative to reproduce the experiment and generate the chart, and `matplotlib` to `requirements.txt`.
- Two choices to keep in mind: scene-cut detection was left enabled (extra I-frames) and the encoding uses CRF 23 (constant quality, not a fixed bitrate).
- We checked the results in the JSON (`screenshots/ex9_gop_comparison.json`) and in the frame-size chart.

**How it was verified**
- All of `seminar2/tests` -> 105 passed (10 new + 95 existing, run by the agent in two parts).
- Run by the agent through the HTTP API (uvicorn + curl) with `bbb_20s.mp4`: HTTP 200, 600 frames and 5,335,655 bytes,
  the same values as reading the packets directly with `ffprobe`.
- Experiment: 1080p clip of 5 s (150 frames), cut without loss from `bbb_20s.mp4` (seconds 5 to 10) because there was no
  5 s clip in Drive. The script calls the endpoint with FastAPI's `TestClient`. Results:
  `screenshots/ex9_gop_comparison.json` and `screenshots/ex9_gop_chart.png`.

---

## Exercise 10 - Prompt battle: thumbnail (`POST /thumbnail`)

**Prompt**
> Exercise 10 of the seminar (Prompt battle): Create a new endpoint `POST /thumbnail` that receives a video file and an optional `timestamp` parameter in seconds (default: `1.0`), extracts that single frame as a JPEG image using FFmpeg, and returns the image (or file response/metadata).
> Follow our existing project structure: put the route logic in `app/`, the FFmpeg processing logic in `services/`, and unit/integration tests in `tests/`.
> Handle errors cleanly: return HTTP 400 or 422 if the file is missing/invalid, if `timestamp` is negative, or if `timestamp` exceeds the video duration.
> Add `pytest` tests covering valid thumbnail extraction and all error cases. Do not modify `practice1` or `first_seminar`.

**FFmpeg command**
```bash
ffmpeg -y -hide_banner -ss 10.000000 -i input.mp4 -map 0:V:0 -frames:v 1 -c:v mjpeg -q:v 2 -f image2 -update 1 output.jpg
```

Agent log: `agent_logs/ex10_claude_log.txt`.

**What the agent did**
- `services/thumbnail.py`: `extract_thumbnail` checks the timestamp against the duration of the video track and extracts
  the frame. It reuses `check_is_video` (exercise 8) and `get_video_info` (exercise 4).
- `app/main.py`: `POST /thumbnail` returns the JPEG. Timestamp out of range -> 422, file that is not a video -> 400.
- `tests/test_thumbnail.py`: 20 tests (right frame at each second, default value, end of the video, and errors).

**Good to know**
- No frame starts after the last one, so FFmpeg writes nothing there. For timestamps at the very end (including exactly
  the duration), the endpoint returns the last frame.
- The default (1.0 s) also returns 422 if the video is shorter than 1 second.

**Our review and fixes**
- Nothing for Claude Code. Gemini needed one follow-up prompt to fix a CompletedProcess bug (see table below).

**How it was verified**
- All of `seminar2/tests` -> 125 passed (20 new + 105 existing, run by the agent in two parts).
- Run by the agent through the HTTP API (uvicorn + curl): `bbb_20s.mp4` at 10 s -> HTTP 200 and a 1920x1080 JPEG. Also
  MP4, MKV and WebM synthetic videos at 23.98, 29.97 and 60 fps, at 0 s, 1 s and exactly their duration -> all HTTP 200.

### Prompt battle: Claude Code vs Gemini (Hidrogen)

Same prompt for both. Claude Code ran in the repo (branch `ex10-claude`, merged). Gemini got `AI_CONTEXT.md` + `app/main.py` pasted by hand (branch `ex10-other`, kept as evidence).

| | Claude Code | Gemini (Hidrogen) |
|---|---|---|
| Context | Full repository | AI_CONTEXT.md + main.py pasted manually |
| Works on first try? | Yes | No: 3 of 6 tests failed |
| Lines of code (service + route) | 45 + 34 = 79 | 50 + 26 = 76 |
| Test lines | 132 (20 tests) | 74 (6 tests) |
| Tests passing | 125/125 | 111/111 after the fix |
| Time until working | ≈3 min | ≈1 min + ≈4 min fixing |
| Bug | none | assumed run_ffprobe returned text, not a CompletedProcess |

**Limitation of the comparison:** the context was not the same. Claude Code could read the full repository, while Gemini only had two files, so the result compares the tool and its context, not only the model.

**Verdict:** Overall, Claude Code wins this prompt battle: it produced working code on the first attempt with zero bugs, finished faster (≈3 minutes vs ≈5 minutes total), and generated 20 thorough tests compared to Gemini's 6. While both models wrote a similar amount of production code (79 vs 76 lines), Gemini's main failure (assuming `run_ffprobe` returned raw text instead of a `CompletedProcess` object) highlights the decisive advantage of full repository access over pasting partial context manually. With 20 tests covering far more edge cases, Claude Code delivered a much safer implementation, making a repository-aware CLI agent the clear choice for this type of multi-file backend development.
