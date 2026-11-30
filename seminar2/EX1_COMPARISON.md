# Exercise 1 - Same task, with and without context

**Agent:** Claude Code (Opus 5.5), running in the Google Colab terminal.

**Task (identical prompt both times):**
> Add an endpoint to the seminar2 API that changes the resolution of a video using FFmpeg. Add tests for it.

- Run A: branch `ex1-no-context` (no CLAUDE.md / AI_CONTEXT.md in the repo). Log: `agent_logs/ex1_log_no_context.txt`
- Run B: branch `ex1-with-context` (fresh session, `CLAUDE.md` imports `seminar2/AI_CONTEXT.md`). Log: `agent_logs/ex1_log_with_context.txt`

## Results

| | A - without context | B - with context |
|---|---|---|
| Endpoint | `POST /video/resolution` | `POST /resolution` |
| Where FFmpeg is called | inside `services/video.py` | single wrapper `services/ffmpeg.py` (as the context asks) |
| Files touched | 3 | 8 |
| Lines of code (app + services + tests) | 205 | 220 |
| Tests | 13 / 13 pass (all in `test_api.py`) | 11 / 11 pass (own file `test_resolution.py`) |
| Synthetic test video (no BBB in tests) | yes | yes |
| `requirements.txt` | no (only warned it was missing) | created |
| `README.md` with curl example | no | yes |
| `PROMPTS.md` entry | no | yes |
| Checked on the real Big Buck Bunny | no (didn't know where it was) | yes, `bbb_20s.mp4` from Drive |
| Extra safety | no | max size 7680, safe file names (no `../`) |
| Committed by itself? | no | no, and suggested our commit format |
| Time | 53 s | 1 min 29 s |

## What changed

Both runs produced a working endpoint with passing tests, so the context file is not
needed to get code that *works*. What changes is whether the code *fits our project*:
without context the agent guessed the structure from `practice1/` and stopped at the code,
while with `AI_CONTEXT.md` it followed our conventions (single FFmpeg wrapper, one test file
per topic), also produced the deliverables (requirements, README, PROMPTS.md) and verified the
result on the real Big Buck Bunny because it knew where the video was. The cost is time:
run B took about 70% longer because it did more work. Conclusion: the context file turns the
agent from a "code generator" into a teammate that follows the project rules.

## Possible bias

- Claude Code had "auto-memory" on, so run B could remember something from run A.
- The agent also reads `practice1/`, so even "without context" it copied part of our structure.
