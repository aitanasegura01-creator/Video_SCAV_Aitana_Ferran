# Prompts log – Seminar 2

## Exercise: change resolution (`POST /resolution`)

**Prompt used**
> Add an endpoint to the seminar2 API that changes the resolution of a video using FFmpeg. Add tests for it.

**What the agent did**
- Created `services/ffmpeg.py`: `run_ffmpeg` / `run_ffprobe` wrappers (list args, no `shell=True`,
  `-y -hide_banner`, raise `FFmpegError(stderr)` on non-zero exit) + `probe_json` helper (`ffprobe -of json`).
- Created `services/resolution.py`: `change_resolution()` (`-vf scale=W:H`, libx264 + yuv420p, audio copied,
  `+faststart`) and `get_resolution()` (via ffprobe JSON).
- Added `POST /resolution` in `app/main.py`: `UploadFile` + `width`/`height` form fields (1–7680, must be even
  because yuv420p halves chroma resolution → 422 otherwise), temp folder removed by a `BackgroundTask`,
  FFmpeg failure → 400 with FFmpeg's message.
- Added `tests/test_resolution.py`: synthetic 320x240 `testsrc` + `sine` clip fixture; tests for downscale,
  upscale, invalid sizes (0, negative, huge, non-numeric, odd → 422), missing file (422), non-video file (400).
- Created `requirements.txt` and `README.md`.

**What we had to fix by hand**
- _(fill in after review)_

**How it was verified**
- `pytest seminar2/tests -v` → 11 passed.
- Manual check with `bbb_20s.mp4` + ffprobe on the output (see `screenshots/`).
