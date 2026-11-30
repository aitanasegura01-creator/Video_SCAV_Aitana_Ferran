# AI_CONTEXT – Seminar 2 (MPEG-4 Lab)

Context file for AI coding agents working on this repo. Read it before writing code.

## Project
- University course SCAV (UPF). Team: Aitana Segura & Ferran Puyol.
- `practice1/` = previous practice (FastAPI + Docker, JPEG). **Do not modify it.**
- `seminar2/` = current work: an API that takes MP4 videos apart
  (resolution, chroma subsampling, containers, tracks, motion vectors, histograms, GOP).
- Each exercise = one or more new endpoints in the same API.

## Architecture (`seminar2/`)
- `app/main.py` – FastAPI app. Only HTTP logic here (parse input, call a service, return output).
- `services/` – plain Python functions, no FastAPI imports. One module per topic.
- `services/ffmpeg.py` – the ONLY place that runs FFmpeg/ffprobe (see below).
- `tests/` – pytest tests with FastAPI `TestClient`.
- `agent_logs/` – exported agent conversations (deliverable).
- `screenshots/` – proof that things work (deliverable).

## How we call FFmpeg
- Environment: **Google Colab** (Linux). No Docker here. FFmpeg 6.1 is installed system-wide.
- Always through `services/ffmpeg.py`: `run_ffmpeg(args)` / `run_ffprobe(args)` wrappers that use
  `subprocess.run([...], capture_output=True, text=True)` with a **list of args (never shell=True)**,
  add `-y -hide_banner`, and raise `FFmpegError(stderr)` if the return code is not 0.
- Keeping all calls in one module makes it easy to later swap to the FFmpeg Docker container from P1.
- Use `ffprobe -of json` and parse with `json`, never parse text output with regex.

## Endpoint conventions
- Inputs: `UploadFile` for videos, `Form`/query params for options, validated (bad value -> 422).
- Work in a `tempfile.mkdtemp()` folder; clean it up after the response (BackgroundTask).
- FFmpeg failure -> HTTP 400 with the FFmpeg message.
- Outputs: a file (`FileResponse`, video/mp4 or image/png) or JSON (dict).
- Docstrings + comments on every function. PEP8. Type hints.
- If code is copied from the internet, cite the source in a comment.

## Media files
- Big Buck Bunny lives OUTSIDE the repo, in Google Drive:
  - `/content/drive/MyDrive/S2_videos/bbb_1080p.mp4` (full film, 1080p, h264 + mp3 + ac3)
  - `/content/drive/MyDrive/S2_videos/bbb_20s.mp4` (20 s clip used for manual checks)
- **Never commit media** (.mp4, .mov, .mp3, .aac, .ac3…). `.gitignore` already blocks them.

## Tests
- Run: `pytest seminar2/tests -v` from the repo root.
- Tests must NOT depend on Big Buck Bunny: generate tiny synthetic videos with
  `ffmpeg -f lavfi -i testsrc=...` (+ `sine=` for audio) in a pytest fixture.
- One test file per topic is fine (e.g. `tests/test_resolution.py`).
- Every new endpoint needs: a happy-path test + at least one error test.

## Dependencies
- Keep `seminar2/requirements.txt` up to date (fastapi, uvicorn, python-multipart, pytest, httpx…).

## Deliverables the agent must also update
- `seminar2/PROMPTS.md`: append a section per exercise with the prompt used,
  what the agent did, what we had to fix by hand and how it was verified.
- `seminar2/README.md`: one line per endpoint + a curl example.

## Git
- Conventional commits: `feat(seminar2): ...`, `test(seminar2): ...`, `docs(seminar2): ...`, `fix(seminar2): ...`.
- Small commits. **Do not commit or push**: the humans review and commit.
