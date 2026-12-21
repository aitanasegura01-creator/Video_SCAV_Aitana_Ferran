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
We built GET /codecs using the /new-endpoint slash command created during setup, which generated services/codecs.py, the FastAPI route, and the evidence/ex1_codecs.txt output. However, we had to fix a few metadata leftovers: the agent mislabeled the task as "Exercise 2" and left the API title as "Seminar 2." While it updated those when prompted, we needed a second follow-up request to get the API description and docstrings properly updated as well.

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
During implementation, the agent caught a frame-alignment bug where libvmaf misaligned WebM timestamps (an exact copy of the original scored only 91.06 instead of 98.78, and VP8 rose from 67.42 to 73.06 after the fix) and fixed it using ts_sync_mode=nearest. We also had to intervene because VP9 initially overshot the target bitrate at 1656 kbit/s; when we requested VBV constraints (maxrate/bufsize) and single-pass encoding ignored them, the agent switched VP9 to two-pass encoding, bringing it right on target at 999 kbit/s. As a limitation, the encoder presets are not strictly equivalent across codecs, notably because VP9 requires two passes and takes 260 s.

**How it was verified**
- Tests: the 4 codecs encoded for real with a 1 s clip (VMAF mocked), and real VMAF tests that
  are skipped when there is no `libvmaf`.
- Tests of the new options: the 4 encoders accept the limit, two passes work with VP8 and VP9, and
  incompatible options are rejected.
- Full suite (186 tests passed) and flake8 without problems.
- Full run with the 20 s clip, saved in `evidence/ex3_codec_wars.json`, `.md` and `.png`.

### When is AV1 worth it?

At the same target bitrate (~1000 kbit/s), AV1 achieves the highest visual quality with a VMAF score of 93.43, slightly ahead of H.265 (92.66) and VP9 (92.02), while VP8 falls far behind at 73.06. In terms of encoding speed, using libsvtav1 at preset 10 took 57.88 s—making AV1 faster than both H.265 (98.21 s) and two-pass VP9 (260.11 s), and only slightly slower than VP8 (40.45 s). Therefore, AV1 is clearly worth it for Video-on-Demand (VoD) platforms with large audiences and bandwidth-constrained mobile networks, where encoding once and delivering the highest quality per bit without royalty fees outweighs the initial compute cost. Conversely, AV1 is less suitable for ultra-low-latency live streaming (where slow, high-efficiency presets cannot run in real time) or for legacy devices lacking hardware AV1 decoding, where software playback drains battery and CPU. Finally, our experiment has some limitations: we only tested a single 20-second animated clip (bbb_20s.mp4) at one bitrate (1000 kbit/s), the encoders used unequal pass/preset configurations (e.g., two-pass VP9 vs. single-pass fast AV1), and the resulting actual bitrates varied slightly (999–1080 kbit/s).

## Exercise 4 - Encoding ladder (POST /ladder)

**Prompt**
> /new-endpoint Implement `POST /ladder` in `practice2/`: an endpoint that receives an uploaded video file and generates an adaptive bitrate (ABR) encoding ladder in H.264 with up to 4 renditions: 1080p @ 4500 kbit/s, 720p @ 2500 kbit/s, 480p @ 1000 kbit/s and 360p @ 600 kbit/s (ready to be packaged into HLS in Exercise 5).
>
> 1. **Configuration & codec setup:** the ladder as a single constant in `services/`; `h264` (`libx264` + `aac`, `.mp4`, yuv420p) in `services/codecs.py`; `maxrate` ≈ 1.07 × bitrate and `bufsize` = 2 × bitrate; fixed GOP of 4 seconds without scene-cut keyframes, aligned in all the renditions.
> 2. **Reuse `transcode()`:** call it for each rendition, without duplicating FFmpeg commands.
> 3. **Never upscale:** skip the rungs taller than the input. If the input is smaller than all of them, one rendition at the source resolution.
> 4. **Response & errors:** JSON with the renditions (name, size, target bitrate, file size and path) or a `.zip` with a form flag; 400 if the file is missing, empty or not a valid video.
> 5. **Tests & evidence:** 1 s clips (full ladder, no upscaling, `maxrate`/`bufsize`, aligned keyframes, 400); JSON summary of `bbb_20s.mp4` in `evidence/ex4_ladder.json`.
> 6. **Constraints:** PEP8, comments, do not touch the other folders, do not commit.

(Shortened; the full prompt is in the agent log.)

**What the agent did**
- Created `services/ladder.py` (`ENCODING_LADDER`, choice of the rungs and one `transcode()` call
  per rendition) and the `POST /ladder` route.
- Added `h264` to `CODEC_CONFIGS`, and `TARGET_CODECS` with the four codecs of the practice, so
  `GET /codecs`, `/convert` and the exercise 3 benchmark do not change.
- Added the optional `keyframe_interval` (seconds) argument to `transcode()`. It uses
  `-force_key_frames` with a time and not `-g` with a number of frames, so it works with any
  frame rate. `-sc_threshold 0` disables the scene-cut keyframes.
- The height compared with the ladder is the displayed one: the videos of a phone can be stored
  rotated, and with the stored height they could be upscaled.
- Input smaller than 360p: one rendition with the source size (e.g. `240p`) at 600 kbit/s, the
  bitrate of the lowest rung.
- With the JSON response the renditions stay in the temp folder, because otherwise the paths
  would not exist. This is an exception to the rule in `AI_CONTEXT.md`. The uploaded video is
  deleted, and with the ZIP or an error everything is.
- Changed two tests of `test_convert.py` that assumed that `h264` was not configured: the unknown
  codec is now `mpeg2`, and the `/convert` codecs are compared with `TARGET_CODECS`.

**Our review and fixes**
The endpoint successfully generates all 4 renditions with actual bitrates of 4572, 2543, 1004, and 596 kbit/s and aligned keyframes every 4 seconds, passing 204 tests. During review, the agent fact-checked and corrected two inaccurate claims in our initial justification (noting that there is no uniform 1.8x step ratio across rungs and that Apple's HLS authoring guidelines use higher bitrates) and rewrote the explanation using accurate data. We accepted two design decisions: adding a keyframe_interval parameter directly to transcode() and keeping the encoded files stored on the server when returning JSON responses.

**How it was verified**
- Tests: size, codec and audio of every rendition checked with ffprobe, no upscaling (480p, tiny
  and rotated inputs), rate options in the commands, keyframes at the same times with a scene cut
  in the middle of a GOP, ZIP, and the 400/422 cases.
- Full suite (204 tests passed) and flake8 without problems.
- Real call with the 20 s clip: response in `evidence/ex4_ladder.json`; real bitrates, keyframes
  (0, 4, 8, 12 and 16 s in the 4 files) and an HLS packaging check with `-c copy` in
  `evidence/ex4_ladder_ffprobe.txt`.

### Ladder justification

**Resolutions.** 1080p, 720p, 480p and 360p are common 16:9 sizes, from full HD screens to phones
on a slow connection, and they match our 16:9 source without black bars (480p is 854x480, rounded
to an even width). Four rungs are enough for a 20 s clip: with 4 s segments there are only 5
points where the player can choose a rung, and each extra rung costs encoding time and storage.

**Bitrates.** Bits per pixel = bitrate / (width x height x 30 fps):

| Rung | Bitrate (kbit/s) | Step to the next rung | Bits per pixel | Apple, H.264 (kbit/s) |
|---|---:|---:|---:|---:|
| 1080p | 4500 | 1.8x | 0.072 | 6000 - 7800 |
| 720p | 2500 | 2.5x | 0.090 | 3000 - 4500 |
| 480p | 1000 | 1.67x | 0.081 | 730 - 1100 (432p, there is no 480p) |
| 360p | 600 | - | 0.087 | 365 |

- The steps are about 2x on average (1.8x, 2.5x and 1.67x): different enough to be worth changing,
  without a big jump in quality. The largest one is between 720p and 480p.
- The bits per pixel are similar in all the rungs (0.07 - 0.09), so none is starved. 1080p has the
  lowest value because larger frames usually need fewer bits per pixel for the same quality.
- The values are in the same range as Apple's, but not equal: ours are lower at 1080p and 720p, and
  higher at 360p. Apple describes its table as initial targets to adjust to each content.

Source: Apple, *HLS Authoring Specification for Apple Devices*, rule 1.25 (H.264 table),
<https://developer.apple.com/documentation/http-live-streaming/hls-authoring-specification-for-apple-devices>

## Exercise 5 - HLS streaming and web player (POST /hls)

**Prompt**
> /new-endpoint Implement `POST /hls` in `practice2/`: an endpoint that receives an uploaded video file, generates our H.264 ladder by reusing Exercise 4's ladder logic, and packages it into an HLS stream ready for adaptive playback.
>
> 1. **Reuse Exercise 4's ladder:** `ENCODING_LADDER` and its generation, without duplicating encoding logic or inventing new profiles.
> 2. **HLS packaging:** `-c copy` into ~4-second `.ts` segments, one variant playlist per rendition, and a `master.m3u8` with `BANDWIDTH` and `RESOLUTION` for every rung. JSON with the `master_url`, the player URL and the metadata of each rendition.
> 3. **Static hosting & `hls.js` player:** output directory mounted as static files; `/player` page with a quality selector and a live label with the rendition being played; explain how to open it from Google Colab.
> 4. **Tests & evidence:** 1 s clips (master, variants, segments, static files, player, 400); master playlist of `bbb_20s.mp4` in `evidence/ex5_master.m3u8`; HLS output in `.gitignore`.
> 5. **Constraints:** PEP8, comments, do not touch the other folders, do not commit.

(Shortened; the full prompt is in the agent log.)

**What the agent did**
- Created `services/hls.py`: calls `build_ladder()`, packages each MP4 with `-c copy` and writes
  `master.m3u8`.
- `BANDWIDTH` is not the target bitrate of the ladder: it is the peak measured in the real segments,
  as the HLS standard (RFC 8216) defines it, with the audio and the `.ts` overhead. For 1080p it is
  5676 kbit/s, and the target is 4500. `AVERAGE-BANDWIDTH` and `CODECS` were added too.
- Added `POST /hls`, `GET /player` and the static files under `/hls/`. A stream is moved to
  `hls_output/` only when it is complete. It is not deleted after the response, because the player
  needs it: an exception to the rule in `AI_CONTEXT.md`, like `/ladder`.
- Set the MIME type of `.ts` by hand: this Linux detected it as a Qt translation file.
- Player (`app/static/player.html`): the selector is filled with the renditions of the stream, and
  the label changes when a segment of another rendition reaches the screen, not when it is
  requested. hls.js has a fixed version and a hash (`integrity`).
- Shortened the buffer of hls.js (8 s) and its speed averages. In the first version Auto needed
  more than 45 s to come back to 1080p after a slow network.
- Colab instructions in the README, with an alternative because `serve_kernel_port_as_window` is
  deprecated.

**Our review and fixes**
The endpoint packages all 4 renditions into 5 exact 4-second segments each using -c copy (avoiding any re-encoding), passing 220 tests. Quality switching works properly (tested by the agent in headless Chrome): in manual mode, the active label updates within 4–5 seconds at the next segment boundary, while in Auto mode it drops down to 360p when bandwidth is throttled to 1.2 Mbit/s and recovers back to 1080p after 37 seconds. During review, we verified why the 1080p BANDWIDTH in master.m3u8 is 5676 kbit/s rather than 4500 kbit/s—the HLS specification requires the peak total bitrate including the audio stream—and noted that the agent shortened the hls.js buffer so Auto mode reacts quickly on short clips. As a limitation, we could not test playback directly through Colab's proxy during setup, which we will verify when recording the demo.

**How it was verified**
- Tests (`tests/test_hls.py`): master and variant playlists, segments checked with ffprobe, equal
  cuts in all the renditions, `BANDWIDTH`, static files, player route and the 400 cases.
- Full suite (220 tests passed) and flake8 without problems.
- Real call with the 20 s clip: `evidence/ex5_hls.json`, `ex5_master.m3u8` and `ex5_hls_check.txt`.
- The agent opened the player in headless Chrome: the 4 manual changes, and Auto going down to 360p
  at 1.2 Mbit/s and back to 1080p (`ex5_player.png`). It was not tested through the Colab proxy.

## Exercise 6 - Web GUI and job progress (GET /, POST /jobs)

**Prompt**
> /new-endpoint Implement Exercise 6 of Practice 2 (Web GUI & Real-Time Job Progress): build a clean, modern web frontend served directly by FastAPI at `GET /` using plain HTML, CSS, and vanilla JavaScript (no Node/npm build step so it runs seamlessly in Google Colab).
>
> 1. **Asynchronous job queue & real FFmpeg progress:** `POST /jobs` (`action` in `convert`, `ladder`, `hls`, and `codec` for convert) and `GET /jobs/{job_id}` with `status`, `progress`, `current_step`, `result` and `error`. Progress from `-progress pipe:1` (`out_time_us` / input duration), scaled across the renditions, with an optional callback in the existing helpers.
> 2. **Frontend at `GET /`:** responsive dark UI, drag-and-drop upload, codec pills, progress bar polling every 500 ms, HTML5 player with buttons per rendition, the `hls.js` player of Exercise 5, and a table with the Exercise 3 results. Outputs served as static files and relative URLs, to work behind the Colab proxy.
> 3. **Testing:** 1 s clips for the page, the three actions, 404 and 400/422, without regressions in `/convert`, `/ladder` and `/hls`.
> 4. **Constraints:** PEP8, comments, do not touch the other folders, do not commit.

(Shortened; the full prompt is in the agent log.)

**What the agent did**
- Created `services/jobs.py`: a queue with one worker thread and the jobs in memory. One job at a
  time, because FFmpeg already uses the 2 cores of Colab.
- Added `run_ffmpeg_with_progress()` to `services/ffmpeg.py`, and an optional `on_progress` argument
  to `transcode()`, `build_ladder()` and `build_hls()`. Without it, they run the same commands as
  before, so the old endpoints do not change.
- In the ladder, the part of the bar of each rendition is proportional to its height. The first
  version used the number of pixels, but 1080p had 57 % of the bar and only took about 40 % of the
  time. Packaging the HLS segments is the last 5 %. 100 % means that the files are ready.
- Added `GET /`, `POST /jobs`, `GET /jobs/{job_id}` and the static files `/outputs/` and `/static/`.
  An invalid file is rejected in `POST /jobs` (400), before it goes to the queue.
- When the server stops, the jobs are cancelled (`lifespan` in `app/main.py`). In the first version
  FFmpeg went on alone after stopping uvicorn.
- Moved the player code of exercise 5 to `app/static/hls_player.js`, used by `/player` and the GUI.
- The files are not deleted after the response, because the page plays them: an exception to the rule
  in `AI_CONTEXT.md`, like `/hls`. The upload is deleted when the job ends.
- `starlette>=0.39` in `requirements.txt`: needed for the Range requests used to seek in a video.

**Our review and fixes**
We manually tested the web GUI through Colab's proxy by uploading bbb_5s.mp4 (1.07 MB) and selecting Convert -> VP9. The progress bar reached 100% smoothly and generated a 0.82 MB vp9.webm file at 1920x1080 that played back directly inside the page. On the technical side, the agent implemented a single-worker job queue with real-time FFmpeg progress parsing, passed 246 tests, and fixed a bug where an orphaned FFmpeg process could be left running after a job was stopped. As limitations, H.265 often cannot be played natively in browsers (so the UI provides a direct download fallback instead), and HLS streams generated from videos shorter than 4 seconds only produce a single segment.

**How it was verified**
- Tests (`tests/test_jobs.py`, 26): the three actions with the 4 codecs (outputs checked with
  ffprobe), queue order, failed jobs, progress in the middle of an encoding, Range requests, relative
  URLs, the table compared with `ex3_codec_wars.json`, and the 400, 404 and 422 cases.
- Full suite (246 tests passed) and flake8 without problems.
- Real calls with curl: `evidence/ex6_jobs.txt`.
- The agent used the GUI in headless Chrome, under a `/proxy/` prefix to check the relative URLs:
  VP8, VP9 and AV1 were played, H.265 showed the "cannot play" message (that Chrome has no H.265),
  and the buttons of the ladder and the HLS selector changed the decoded size. Screenshots:
  `ex6_gui_progress.png`, `ex6_gui_ladder.png` and `ex6_gui_hls.png`.
- Not tested: the real Colab proxy, drag and drop with a mouse, and other browsers.
- With a clip shorter than one segment (4 s), a manual change of HLS quality may not be applied, because
  there is no next segment to load.

## Exercise 7 - List of background jobs (GET /jobs, issue #9)

**Prompt**
> Exercise 7 of Practice 2: implement GitHub issue #9 ("Add GET /jobs endpoint to list all background encoding jobs") in practice2/. Read the issue with: curl -s https://api.github.com/repos/aitanasegura01-creator/Video_SCAV_Aitana_Ferran/issues/9 (if it fails because the repo is private, use the acceptance criteria below). Acceptance criteria: GET /jobs returns 200 with a JSON array sorted newest first ([] if empty); each item has job_id, action, status, progress, created_at (plus result or error when applicable); optional ?status= filter (invalid value -> 422); logic in services/, route in app/; pytest tests for empty state, ordering, the filter and status/progress updates; flake8 clean; do not touch seminar2, practice1 or first_seminar. Add an "Exercise 7" section to practice2/PROMPTS.md with this prompt and a "Our review and fixes" placeholder. Run all tests. Do not commit yet.

**What the agent did**
- Read issue #9 from the GitHub API: its criteria are the same as the ones in the prompt.
- Added `created_at` (ISO 8601, UTC) to the jobs in `services/jobs.py`. `POST /jobs` and
  `GET /jobs/{job_id}` return it too.
- Added `JobRunner.list_jobs()`, with the order and the filter, and the route `GET /jobs` in
  `app/main.py`, which only validates `status` and calls it.
- The order is the one in which the jobs were created, not a sort by `created_at`: two jobs can have
  the same time, and the clock of the server can change.
- Each item has the same fields as `GET /jobs/{job_id}`: `result` and `error` are always there, and
  are `null` when they do not apply.

**Our review and fixes**
We created issue #9, the agent implemented the feature on a separate branch, and we opened PR #10. Since the GitHub Gemini bot did not respond to /gemini review and Copilot was unavailable, we pasted the diff into Gemini web, which approved the changes with minor suggestions. The agent handled key details particularly well: it ordered jobs by insertion order rather than timestamps—avoiding ties and clock-skew bugs (a point Gemini specifically praised)—automatically returned HTTP 422 for invalid ?status= query values, and added 8 new tests (bringing the suite to 254 passing tests). After verifying the changes, we merged PR #10 into main and documented the minor review suggestions as future improvements.

**How it was verified**
- Tests (`tests/test_jobs_list.py`, 8): empty list, newest first, status and progress of a job while
  it waits, runs and ends, the filter, 422 with an invalid status, and a real conversion.
- Full suite (254 tests passed) and flake8 without problems.
- Real calls with curl to the three actions: `evidence/ex7_jobs_list.txt`.
- Not done: the web GUI does not show the list (the issue does not ask for it), and the jobs are still
  lost when the server stops.

## Exercise 8 - Refactor with AI

**Prompt**
> Exercise 8 of Practice 2 (Refactor with AI): Reduce, simplify, and improve the codebase inside `practice2/app` and `practice2/services` without changing any external API behavior or breaking any existing endpoints/tests. Follow these exact steps:
>
> 1. BEFORE Baseline Measurements: Ensure `cloc`, `pytest-cov`, and `radon` are installed (install them if missing). Run and save all baseline metrics into `practice2/evidence/ex8_before.txt`: Lines of code: `cloc practice2/app practice2/services`; Test coverage (run from inside `practice2/`): `cd practice2 && pytest --cov=app --cov=services --cov-report=term-missing`; Cyclomatic complexity and Maintainability Index: `radon cc practice2/app practice2/services -s -a` and `radon mi practice2/app practice2/services`.
> 2. Refactor Without Changing Behavior: Inspect `practice2/app/` and `practice2/services/` for code smells and duplication: consolidate repeated upload handling, temporary file cleanup, and video/extension validation logic across routes into shared helpers; unify repeated `ffprobe` invocation and stream/duration/bitrate parsing patterns in `services/`; break down and simplify the most complex or overly long functions (specifically targeting any function graded `C` or worse in `radon cc`), remove dead/unused code, and improve readability and modularity. Verify that every single route, response schema, status code (200, 400, 404, 422), and test continues to pass without regression.
> 3. AFTER Measurements and Evidence: Re-run the exact same measurements and save them into `practice2/evidence/ex8_after.txt`. Save the diff summary (`git diff --stat main`) into `practice2/evidence/ex8_diff_stat.txt`. Add a clear Before / After Metrics Comparison Table in `practice2/PROMPTS.md` (total lines of code, test count, test coverage %, average cyclomatic complexity, worst function grade, and maintainability index). Honesty rule: if any metric gets worse, report it honestly in the table and notes rather than hiding it.
> 4. Constraints: Follow PEP8 (`flake8` clean), keep comments clear, add an "Exercise 8" section to `practice2/PROMPTS.md` with this prompt and an "Our review and fixes" placeholder, do not touch `seminar2`, `practice1`, or `first_seminar`, and do not commit yet.

### Before / after metrics

| Metric | Before | After | Result |
|---|---|---|---|
| Lines of code, total (cloc, with the HTML/CSS/JS) | 1830 | 1752 | better (-78, -4.3 %) |
| Lines of code, only Python | 1300 | 1222 | better (-78, -6.0 %) |
| Code lines + comments + blank lines, only Python | 2035 | 2003 | better (-32) |
| Python files | 18 | 19 | one more (`services/probe.py`) |
| Tests passed | 254 of 254 | 254 of 254 | same (no test was changed) |
| Test coverage | 98 % (98.46 %) | 98 % (98.14 %) | **slightly worse** |
| Statements without a test | 13 of 843 | 15 of 806 | **worse** (+2) |
| Average cyclomatic complexity | A (3.01) | A (2.43) | better |
| Worst function | C (11), `get_gop` | B (8), `transcode` and `process_video` | better |
| Functions with grade B or worse | 11 | 7 | better |
| Maintainability index, average of the files | A (79.33) | A (80.66) | better |
| Maintainability index, worst file (`app/main.py`) | A (43.24) | A (52.08) | better |

**What got worse, and other notes**
- Coverage: the 2 new lines without a test are in `services/thumbnail.py` (90 % -> 83 %). They are the
  cases "the file has no duration" and "it has no fps". They were not tested before either, but they
  were the hidden `else` of an `if`, which line coverage does not count. Now each one is a `return`.
- The maintainability index of 6 files is lower: `gop.py` (83.39 -> 80.94), `thumbnail.py` (84.22 ->
  81.96), `ffmpeg.py` (72.84 -> 71.95), `hls.py` (63.13 -> 62.62), `transcode.py` (67.73 -> 67.27) and
  `jobs.py` (55.26 -> 54.81). They have more and smaller functions, and radon penalises the extra lines.
- Part of the better average complexity comes from having more functions (92 -> 111 blocks). The sum of
  all the complexities only goes from 277 to 270: most of it was moved, not removed.
- The reduction is in `app/main.py` (591 -> 510 lines). The services have more lines than before.

**What the agent did**
- `app/main.py`: `_open_upload()` is a context manager that saves the upload in a temp folder and
  deletes it. It replaces the `mkdtemp` / `try` / `except` / `rmtree` block of the 14 endpoints that
  receive a video. `SavedUpload.send()` creates the file responses and `_require_video()` the 400 of a
  missing file.
- `FFmpegError` -> 400 and `TimestampError` -> 422 are now two exception handlers of FastAPI.
- New `services/probe.py`, with the ffprobe questions that several services repeated:
  `check_is_video()` (it was in `histogram.py`), `get_video_stream()`, `get_duration()` and
  `is_image_format()`. `parse_component_names()` reads the lists of encoders and filters.
- Split `get_gop()`, `run_ffmpeg_with_progress()`, `get_bandwidth()`, `extract_thumbnail()`,
  `transcode()`, `process_video()` and `create_job()`. `JobRunner._fail()` replaces three equal blocks.
- No unused functions were found. `encode_gop()` is only used by the tests, so it was kept.
- `_open_upload()` is in `main.py` and not in its own module because a test replaces
  `app.main.tempfile`, and we did not want to change any test in a refactor.
- One difference inside the server: the temp folder is now deleted also after an unexpected error (500).
  Before, only after an FFmpeg error.
- Also updated `AI_CONTEXT.md` (the helpers that moved) and `requirements.txt` (`pytest-cov`, `radon`).

**Our review and fixes**
The refactoring improved overall modularity and reduced code size and complexity—notably by introducing a shared upload helper across all 14 routes (cutting main.py from 591 to 510 lines) and extracting services/probe.py for centralized metadata parsing. As an extra improvement, temporary folders are now properly cleaned up even after HTTP 500 errors. On the metrics side, lines of code and cyclomatic complexity improved (average 3.01 to 2.43, worst function from grade C to B), while overall test coverage dropped slightly (98.46% to 98.14%) due to two untested edge-case lines in thumbnail.py (videos lacking duration or fps metadata, which were already untested before); we also noted that 6 files showed a slightly lower Maintainability Index and that the AFTER coverage run was executed in two parallel halves. To verify identical behavior, the agent compared 242 pre- and post-refactor responses, and we reviewed its report: identical status codes, headers, error payloads, OpenAPI schema, and all 129 generated FFmpeg commands (the only 20 differing response bodies came from non-deterministic encoder byte outputs).

**How it was verified**
- The 254 tests, without changing any of them, and flake8 without problems.
- A temporary script (not in the repo) sent the same requests to the old and to the new code, and
  compared 242 responses and the OpenAPI schema: 11 files (normal, rotated, odd size, audio only,
  image, text, empty...) in every endpoint, but only 3 in `/jobs`; no file, and wrong options. The schema, status codes (200,
  202, 400, 404, 422), headers, error messages and files left in the temp folder are the same.
- The content of 20 responses was different, all from VP8, VP9 or H.264 with a bitrate limit.
  These encoders do not always write the same bytes (18 of the 20 also changed between two runs of the
  old code). Both versions run the same 129 FFmpeg commands, in the same order.
- One ffprobe command changed: `/gop` also asks for the format and the streams, and ignores them.
- In `ex8_after.txt` the tests were run in two halves at the same time, as `/verify` does, and the
  coverage was combined. In `ex8_before.txt` they were run at once.
- Not tested: the web GUI in a browser. Its files did not change.

## Exercise 9 - AI evaluation

**Prompt**
> Exercise 9 of Practice 2: Create `practice2/AI_EVALUATION.md`, an honest, evidence-based evaluation of how the AI agent performed throughout Practice 2.
>
> Follow these strict rules and structure:
> 1. **Strict Grounding & Citations (No Hallucinations):**
>    - Base the entire document **ONLY** on real evidence found in `practice2/agent_logs/`, `practice2/PROMPTS.md`, `practice2/evidence/` and the `git log` history.
>    - **Do NOT invent metrics, timestamps, errors, or examples.** Every claim must cite the exercise number and the corresponding log, commit or evidence file (e.g., `(Ex3, agent_logs/p2_ex3_log.txt)`). If you cannot find evidence for one of the points below, leave it out or say so explicitly.
>    - Write in English using first-person plural ("we", "our").
> 2. **Required Sections:**
>    - **1) Where the agent shined:**
>      - Catching and fixing the `libvmaf` WebM timestamp misalignment bug where an exact copy scored ~91 instead of 98.78, resolved via `ts_sync_mode=nearest` (Ex3).
>      - Identifying that single-pass VP9 overshot the target bitrate (1656 kbit/s) and switching to two-pass encoding with maxrate/bufsize constraints to hit 999 kbit/s (Ex3).
>      - Fact-checking and correcting two false premises in our initial encoding ladder justification: there is no uniform 1.8x step ratio, and Apple's HLS authoring guidelines use higher bitrates (Ex4).
>      - Detecting and fixing an orphaned FFmpeg process left running after a job was stopped (Ex6).
>      - Verifying behavioral equivalence during refactoring by comparing 242 pre- and post-refactor API responses, the OpenAPI schema, and all 129 FFmpeg commands (Ex8).
>      *(Add any other verified wins documented in `agent_logs/` or `PROMPTS.md` with exact citations.)*
>    - **2) Where it failed or we had to correct it:**
>      - Exporting logs into nested/wrong directories (`practice2/practice2/`) and misnumbering the Ex1 task log as "Exercise 2"; also check in the logs whether the API title still said "Seminar 2" and include it only if confirmed (Ex1).
>      - Using inconsistent placeholder formats across exercises ("To be filled" vs `TODO`), and repeatedly suggesting to auto-fill the review/analysis sections that we had to write ourselves.
>      - Environment limitations we had to work around manually: the agent could not test the web GUI through Google Colab's proxy (Ex5/Ex6), and the GitHub `/gemini review` bot did not respond, so we pasted the diff into Gemini web (Ex7).
>    - **3) Time saved vs doing it by hand:**
>      - Estimate the realistic time saved across the 8 exercises (FastAPI endpoints, FFmpeg transcoding/VMAF pipelines, HLS packaging, background worker GUI, refactoring, and 254 `pytest` tests) vs doing everything manually, grounded in the session durations/timestamps in `agent_logs/` and `git log`. Be transparent about the time we spent reviewing, fixing and writing our own analyses.
>    - **4) Lessons learned / When we would and wouldn't trust it:**
>      - Concrete guidelines from Practice 2: tasks we trust the agent with (boilerplate endpoints, repetitive `pytest` suites, mechanical refactoring verified by regression diffs) vs where human oversight is mandatory (FFmpeg codec/container edge cases, bitrate tuning, proxy/browser testing, scope control, and original engineering analysis).
> 3. **Constraints:**
>    - Add an "Exercise 9" section to `practice2/PROMPTS.md` with this prompt and an "Our review and fixes" line that says exactly `_(To be filled in by the team.)_`.
>    - Do not modify `seminar2`, `practice1`, or `first_seminar`.
>    - Do not commit yet until we review `practice2/AI_EVALUATION.md`.

**What the agent did**
- Read the logs, this file, the text evidence and the git history, and wrote `AI_EVALUATION.md`.
- Points of the prompt that the evidence did not fully support, so they were worded differently:
  - No log shows the agent suggesting to auto-fill our review sections.
  - The nested `practice2/practice2/` folder came from the path we typed in `/export`. The agent moved
    the file.
  - Only 129 of the 254 tests are new: 125 came from Seminar 2.
- The hours of doing it by hand are a subjective estimate of the agent, for us to check. The agent
  times and the dates come from the logs and the commits.

**Our review and fixes**
We read through the evaluation and checked its main citations and figures against the repository records, correcting one detail to clarify that Gemini's code review is indeed saved in PR #10. The agent performed particularly well by explicitly stating "no evidence found" whenever a claim lacked supporting logs, and by fact-checking our own numbers—noting that out of 254 total tests, 129 were newly added in Practice 2, and refining the nuance around Apple's bitrate guidelines. We also explicitly noted that the hours saved represent an informed estimate rather than an exact measurement.

**How it was verified**
- The figures were compared with the logs, the evidence files and `git show --shortstat`.
- No code was changed, so the tests were not run again.
