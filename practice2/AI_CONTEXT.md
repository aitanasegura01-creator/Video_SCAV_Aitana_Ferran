# AI_CONTEXT – Practice 2 (Codec Wars)

Context file for AI coding agents working on this repo. Read it before writing code.

## Project goal
- University course SCAV (UPF). Team: Aitana Segura & Ferran Puyol.
- Multi-codec video converter and streaming backend:
  - conversion to **VP8, VP9, H.265 (HEVC) and AV1**
  - an adaptive bitrate (ABR) **encoding ladder**
  - **HLS** packaging
  - a **web GUI** on top of the API
- `practice2/` started as a copy of `seminar2/`, so the Seminar 2 endpoints and services
  (resolution, chroma, tracks, GOP...) are already here and can be reused.
- **Only work in `practice2/`** (plus `.claude/` and the root `.gitignore` if needed).
  Never modify `seminar2/`, `practice1/` or `first_seminar/`.

## Folder structure (`practice2/`)
- `app/` – FastAPI endpoints (`main.py`). Only HTTP logic: parse and validate the input,
  call a service, return the output.
- `services/` – FFmpeg/ffprobe logic. Plain Python functions, no FastAPI imports, one module
  per topic. `services/ffmpeg.py` holds the wrappers that run the commands.
- `tests/` – pytest suites using FastAPI's `TestClient`, one file per topic.
- `evidence/` – screenshots and results that prove things work (deliverable).
- `agent_logs/` – exported agent conversations (deliverable).
- `PROMPTS.md` – prompt log, one section per exercise (deliverable).
- `README.md` – one line per endpoint + a curl example (create it with the first new endpoint).
- `requirements.txt`, `.flake8` – dependencies and PEP8 settings.

## Coding & repo rules
- All FFmpeg/ffprobe subprocess calls stay inside `services/`, and always go through the
  `services/ffmpeg.py` wrappers: a list of args, never `shell=True`.
- HTTP routing and validation stay inside `app/`. Services raise exceptions, not HTTP errors.
- Reuse existing helpers instead of duplicating code. Look here first:
  - `services/ffmpeg.py`: `run_ffmpeg`, `run_ffprobe`, `probe_json`, `FFmpegError`
  - `services/probe.py`: `check_is_video` (rejects images, text and audio-only files),
    `get_video_stream`, `get_duration`
  - `services/resolution.py`: `build_scale_filter`, `get_resolution`
  - `services/video_info.py`: `get_video_info`; `services/tracks.py`: `get_tracks`
  - `app/main.py`: `_open_upload` (saves the upload and deletes its temp folder), `_require_video`,
    and the handlers that turn `FFmpegError` into a 400
- Never commit video or audio files. The root `.gitignore` must cover every media extension
  we generate (including `.webm` and the HLS segments `.ts` / `.m4s`).
- PEP8 (checked with flake8, max line length 99), type hints and a docstring on every function.
- Clear, understandable comments: explain why, not what.
- Cite the source (URL) in a code comment for any snippet copied from the internet.
- Keep `requirements.txt` up to date.

## Endpoint conventions
- Inputs: `UploadFile` for videos, `Form`/query params for options.
- Work in a `tempfile.mkdtemp()` folder and delete it after the response (`BackgroundTask`),
  and also when there is an error.
- Bad option value or missing field -> HTTP 422. Invalid file or FFmpeg failure -> HTTP 400
  with the FFmpeg message.
- Outputs: a file (`FileResponse`) with the right media type, or JSON.

## Environment
- Google Colab (Linux), no Docker. FFmpeg 6.1 is installed system-wide.
- Encoders available: `libvpx` (VP8), `libvpx-vp9` (VP9), `libx265` (H.265),
  `libsvtav1` / `libaom-av1` (AV1).
- Big Buck Bunny is in Google Drive, outside the repo, for manual checks only:
  - `/content/drive/MyDrive/S2_videos/bbb_1080p.mp4` (full film, 1080p, h264 + mp3 + ac3)
  - `/content/drive/MyDrive/S2_videos/bbb_20s.mp4` (20 s clip)

## Testing
Install the dependencies once per Colab session, then run the suite, from the repo root:

```bash
pip install -r practice2/requirements.txt
cd practice2 && python -m pytest tests -v
```

- Every new endpoint needs a happy-path test and at least one error test.
- Tests must not depend on Big Buck Bunny: generate synthetic clips in a fixture
  (`ffmpeg -f lavfi -i testsrc=...`, plus `sine=` for audio).
- `/verify` runs the full suite, PEP8 and the media check. `/new-endpoint` is the checklist
  for adding an endpoint.

## Lessons learned from Seminar 2
- `run_ffprobe` returns a `CompletedProcess`, not a dict: parse its `.stdout` as JSON
  (`json.loads(run_ffprobe([..., "-of", "json", path]).stdout)`). For format + streams,
  `probe_json(path)` already does it. Never parse text output with regex.
- Always use short 1–2 second, low resolution clips in tests so the suite stays fast. This
  matters even more now: AV1 and H.265 encode slowly, so use their fast presets in tests.
- Validate inputs cleanly: an invalid file must give HTTP 400/422, never a 500. FFmpeg can
  open images and `.txt` files as if they were videos, so check with `check_is_video`.
- Decoding flags such as `-flags2 +export_mvs` go **before** `-i`. After it, they apply to
  the output.

## Git
- Conventional commits: `feat(practice2): ...`, `test(practice2): ...`, `docs(practice2): ...`,
  `fix(practice2): ...`. Small commits.
- **Do not commit or push**: the humans review and commit.
