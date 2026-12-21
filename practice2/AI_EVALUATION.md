# AI evaluation – Practice 2 (Codec Wars)

How the AI agent (Claude Code, Opus 5.6) performed in exercises 1 to 8. The sources are only
`agent_logs/`, `PROMPTS.md`, `evidence/`, `git log` and PR #10; each claim says where it comes from. When
we found no evidence for something, we say so.

The agent wrote the first draft of this document from those sources. Our review of it is in the
Exercise 9 section of `PROMPTS.md`. The hours in section 3 marked as estimates are not measurements.

## 1) Where the agent shined

**It checked a risk in our own VMAF filter (Ex3).** Before writing the service, the agent suspected
that the millisecond timestamps of WebM could pair frames with the wrong reference. It tested the
filter we had put in the prompt: an untouched copy of the video scored 98.78 in MP4, but 91.06 with
millisecond timestamps. `ts_sync_mode=nearest` restored the 98.78, and VP8 went from 67.42 to 73.06.
Without this, our VP8 and VP9 scores would have been too low, with no error message.
*(Ex3, `agent_logs/p2_ex3_log.txt`, `PROMPTS.md`, commit `c0ede76`)*

**It reported that VP9 missed the target bitrate, and found the real solution (Ex3).** VP9 came out
at 1656 kbit/s instead of 1000, and the agent told us that the comparison was not fair. We asked for
`maxrate`/`bufsize`. The agent measured that one-pass VP9 ignores them (294 kbit/s with and without
them, for a target of 180) and added two-pass encoding. The final bitrate was 999 kbit/s. The cost is
time: VP9 went from 155 s to 260 s.
*(Ex3, `agent_logs/p2_ex3_log.txt`, `evidence/ex3_codec_wars.md`, commit `c0ede76`)*

**It corrected two false premises in our ladder justification (Ex4).** We asked it to write that the
rungs are about 1.8x apart and that our bitrates are similar to Apple's. It read Apple's document
first and corrected both: the steps are 1.8x, 2.5x and 1.67x, and Apple uses higher bitrates at 1080p
(6000 - 7800 kbit/s, ours is 4500) and 720p (3000 - 4500, ours is 2500). At 360p it is the opposite:
Apple lists 365 and ours is 600.
*(Ex4, `agent_logs/p2_ex4_log.txt`, "Ladder justification" in `PROMPTS.md`, commit `e1717dd`)*

**It found and fixed an orphaned FFmpeg process (Ex6).** While checking a sentence of its own README,
the agent saw that FFmpeg could survive when the server stopped. It reproduced the problem (a running
process and temp folders left behind), cancelled the jobs on shutdown and tested it again. The bug was
in its own first version, and all the tests were passing when it found it.
*(Ex6, `agent_logs/p2_ex6_log.txt`, `PROMPTS.md`, commit `d51fec6`)*

**It proved that the refactor did not change the behaviour (Ex8).** Besides the 254 tests, it compared
242 responses of the old and the new code, the OpenAPI schema and the 129 FFmpeg commands. Status
codes, headers, error messages, schema and commands were the same. Two details:
- 20 response bodies were different. They come from encoders that do not always write the same bytes:
  18 of the 20 also changed between two runs of the old code.
- The comparison script is not in the repo, so we reviewed its report but we cannot run it again.

*(Ex8, `agent_logs/p2_ex8_log.txt`, `PROMPTS.md`, commit `516be14`)*

**Other verified wins**
- **Encoder limits (Ex2):** it found that VP8 without a bitrate is limited to 256 kbit/s, and that
  `libx265` and `libsvtav1` fail with odd sizes. *(`agent_logs/p2_ex2_log.txt`, `PROMPTS.md`)*
- **Rotated videos (Ex4):** "never upscale" uses the displayed height, because phone videos can be
  stored rotated. *(`agent_logs/p2_ex4_log.txt`)*
- **HLS bandwidth (Ex5):** `BANDWIDTH` is the measured peak with audio (5676 kbit/s for 1080p), not the
  4500 of the ladder, as the HLS standard defines it. *(`PROMPTS.md`, `evidence/ex5_master.m3u8`)*
- **Slow Auto mode (Ex5):** in headless Chrome, Auto did not return to 1080p within 45 s. After tuning
  hls.js it took 37 s. *(`agent_logs/p2_ex5_log.txt`, `evidence/ex5_hls_check.txt`)*
- **Order of the jobs (Ex7):** `GET /jobs` uses the creation order and not the timestamp, which avoids
  ties and clock changes. *(`agent_logs/p2_ex7_log.txt`, commit `94f8a39`)*
- **Honest metrics (Ex8):** it reported what got worse: coverage from 98.46 % to 98.14 %, and a lower
  maintainability index in 6 files. We had asked for this in the prompt.
  *(`PROMPTS.md`, `evidence/ex8_before.txt`, `evidence/ex8_after.txt`)*

## 2) Where it failed or we had to correct it

### Mistakes and corrections

- **Wrong exercise number (Ex1).** The agent logged `GET /codecs` as "Exercise 2", when it was the first
  task of Exercise 1. It told us that it was an assumption, but we had to ask for the correction.
  *(`agent_logs/p2_ex1_task_log.txt`)*
- **"Seminar 2" in the API title (Ex1): confirmed.** The title was still "Seminar 2 API". The agent
  mentioned it in two summaries, but did not change it until we asked. After that, the description and
  the docstrings still said Seminar 2, so we needed a second request.
  *(`agent_logs/p2_ex1_setup_log.txt`, `agent_logs/p2_ex1_task_log.txt`, commit `11da131`)*
- **Logs in `practice2/practice2/` (Ex1): shared responsibility.** We typed the `/export` command with a
  path from the repo root, but the session was inside `practice2/`. The agent noticed it, moved the
  file before the commit and explained the cause. The nested folder never reached git.
  *(`agent_logs/p2_ex1_task_log.txt`)*
- **First versions with problems (Ex5, Ex6).** Auto was too slow to recover (Ex5), 1080p took 57 % of the
  progress bar but only about 40 % of the time (Ex6), and FFmpeg survived the server (Ex6). The agent
  found the three by running the real application, not with the tests.
  *(`agent_logs/p2_ex5_log.txt`, `agent_logs/p2_ex6_log.txt`, `PROMPTS.md`)*
- **Errors in its own report (Ex8).** It first wrote that the upload helper was used by 13 endpoints (they
  are 14) and that `/jobs` was compared with all the files (it was only 3). It corrected both itself.
  *(`agent_logs/p2_ex8_log.txt`)*

### Placeholders and our own sections

- **Different formats.** The review placeholder was `- _To be filled in by the team._` (Ex1 - Ex4), the same
  without the dash (Ex5, Ex6), `_(To be filled in by the team.)_` (Ex7) and
  `_TODO (Aitana & Ferran): write our review here._` (Ex8). This makes it harder to search for what is
  missing. The `TODO` of the AV1 analysis (Ex3) is not part of this problem: we asked for it.
  *(`git log -p -- practice2/PROMPTS.md`: `ccfa219`, `4b2264d`, `b741224`, `c0ede76`, `e1717dd`,
  `acc6ed4`, `d51fec6`, `94f8a39`, `77280c4`)*
- **Suggestions to auto-fill our reviews: no evidence found.** We remembered the agent offering to write
  these sections, but it does not appear in the exported logs. They show the opposite: the summaries
  tell us that we have to fill them in. *(for example `agent_logs/p2_ex2_log.txt`,
  `agent_logs/p2_ex6_log.txt`)*

### Limits of the environment

These are not mistakes of the agent, but they were work for us.

- **Colab proxy (Ex5, Ex6).** The agent could not open the web pages through Colab's proxy. It used headless
  Chrome, with a simulated `/proxy/` prefix in Ex6, and told us what was not tested. We then tested the
  GUI by hand through the real proxy, with a VP9 conversion. We have no record of a test of the ladder,
  HLS or drag and drop through it. *(`agent_logs/p2_ex5_log.txt`, `agent_logs/p2_ex6_log.txt`,
  `PROMPTS.md`)*
- **Gemini review (Ex7).** The GitHub bot did not respond to `/gemini review`, and Copilot was not available.
  We pasted the diff into Gemini web, which approved it with minor suggestions. Gemini's full
  answer is saved as a comment on PR #10, together with our merge decision:
  <https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran/pull/10>.
  *(`PROMPTS.md`, merge `eeb7d06`)*

## 3) Time saved vs doing it by hand

### What we can measure

The agent time is the sum of the durations printed at the end of each turn in the logs.

| Exercise | Agent time | Lines added in app, services, tests and scripts | Commits |
|---|---:|---:|---|
| Ex1 - Setup and `GET /codecs` | 10 min 19 s | 132 (without the copy of `seminar2`) | `4b2264d`, `11da131` |
| Ex2 - `POST /convert` | 6 min 18 s | 360 | `b741224` |
| Ex3 - Codec wars and VMAF | 21 min 2 s | 584 | `c0ede76` |
| Ex4 - Encoding ladder | 7 min 0 s | 453 | `e1717dd` |
| Ex5 - HLS and player | 11 min 58 s | 605 | `acc6ed4` |
| Ex6 - Web GUI and jobs | 19 min 13 s | 1363 | `d51fec6` |
| Ex7 - `GET /jobs` | 3 min 33 s | 187 | `94f8a39` |
| Ex8 - Refactor | 13 min 47 s | 368 (and 400 removed) | `516be14` |
| **Total** | **1 h 33 min** | **4052** | |

- **Total time:** about 3 h 25 min, from the start of the first session (around 20:12, from
  `p2_ex1_setup_log.txt`) to the last review of Ex8 (23:35, commit `3eb87c8`).
- **The rest, about 1 h 50 min,** is everything that is not an agent turn: our prompts, reviews, manual
  tests, commits and pauses, and also the two benchmark runs of Ex3 (about 13 minutes each), which ran
  in the background. We did not record how much time each part took.
- **Tests:** the suite has 254 tests, but the agent did not write all of them in this practice. 125 were
  already there from Seminar 2, so **129 are new**.
  *(`agent_logs/p2_ex1_setup_log.txt`, `evidence/ex8_after.txt`)*

### Our time reviewing, fixing and writing

- We wrote the "When is AV1 worth it?" analysis without AI, and the "Our review and fixes" sections. In our
  first try we pasted the analysis in the wrong place, over a line of the prompt, and had to revert it.
  *(commits `381faa1`, `8fbcfc5`, `9f6ebe4`, `5fe0f68`, `45ee139`, `32b342c`, `3eb87c8`)*
- Our reviews were short. For example, the agent finished the refactor of 16 files at 23:29, and our
  review was committed at 23:35. In that time we could read the report and the metrics, but not check
  every line. Part of the time saved is review that we did not do in depth.
  *(`agent_logs/p2_ex8_log.txt`, commit `3eb87c8`)*

### Estimate of doing it by hand

We did not do any exercise by hand, so **these hours are a subjective estimate, not evidence**. They are for
one student who knows FastAPI and the basics of FFmpeg, and include tests, debugging and documentation.

| Work | Estimate by hand |
|---|---:|
| Ex1 - Conventions, commands and first endpoint | 1 - 2 h |
| Ex2 - Converter with 4 codecs | 4 - 6 h |
| Ex3 - Benchmark, VMAF and chart | 6 - 10 h |
| Ex4 - Encoding ladder | 3 - 5 h |
| Ex5 - HLS and player | 6 - 9 h |
| Ex6 - Job queue, progress and GUI | 10 - 16 h |
| Ex7 - List of jobs | 1 - 2 h |
| Ex8 - Refactor with metrics and comparison | 4 - 7 h |
| **Total** | **35 - 57 h** |

Against the 3 h 25 min that it took, the saving would be roughly **30 to 50 hours**. The order of magnitude is
more reliable than the numbers. Two things make the real saving smaller: we would have learned more by
writing the code ourselves, and we still have to understand code that we did not write.

## 4) Lessons learned: when we would and wouldn't trust it

**We would trust it with**
- **Endpoints that follow a pattern.** With `AI_CONTEXT.md` and `/new-endpoint`, the endpoints followed the same
  structure and reused `transcode()`. *(Ex2, Ex4, Ex5, `PROMPTS.md`)*
- **Repetitive tests.** It wrote 129 new tests, with real outputs checked with ffprobe and the error cases.
  *(Ex1 - Ex7, `PROMPTS.md`)*
- **Mechanical refactors, if there is a comparison with the old code.** The tests alone would not have shown
  that the 129 FFmpeg commands were the same. *(Ex8, `PROMPTS.md`)*
- **Checking our own claims,** when it can measure them or read the source. *(Ex3, Ex4)*

**We would not trust it without human supervision with**
- **Codec and container edge cases.** The VMAF error gave a believable number, not a failure. The agent found
  it this time, but we should always test a metric with a known case, such as a copy of the original.
  *(Ex3, `agent_logs/p2_ex3_log.txt`)*
- **Bitrate tuning.** Asking for a bitrate does not mean getting it: we have to measure the output and decide
  if the comparison is fair. `/convert` still uses one pass, so VP9 can overshoot there.
  *(Ex3, `agent_logs/p2_ex3_log.txt`)*
- **The proxy and real browsers.** Headless Chrome is not Colab, and passing tests did not mean that the GUI was
  finished. *(Ex5, Ex6, `agent_logs/p2_ex6_log.txt`)*
- **Scope.** It sometimes adds things that we did not ask for, such as `two_pass` (Ex3), and sometimes leaves
  a problem that it has seen, such as the API title (Ex1). It told us in both cases, so we have to read
  its summaries until the end. *(`agent_logs/p2_ex1_task_log.txt`, `agent_logs/p2_ex3_log.txt`)*
- **Our own analysis.** Deciding when AV1 is worth it, and defending the ladder, is our work. An agent can check
  the numbers, but we have to understand and explain them. *(Ex3, Ex4, `PROMPTS.md`)*

**What we would do differently**
- Fix one placeholder format in `AI_CONTEXT.md` from the first day. *(Ex1 - Ex8)*
- Save every piece of evidence in the repo, including the comparison script (Ex8).
- Write down our review time, and spend more of it on large changes such as Ex6 and Ex8.
