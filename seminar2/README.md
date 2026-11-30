# Seminar 2 – MPEG-4 Lab API

FastAPI service that takes MP4 videos apart using FFmpeg (all calls go through `services/ffmpeg.py`).

Run: `cd seminar2 && uvicorn app.main:app --reload` · Tests: `pytest seminar2/tests -v` (from repo root)

## Endpoints

| Method | Path | What it does |
|---|---|---|
| GET | `/health` | Health check → `{"status": "ok"}` |
| POST | `/resolution` | Rescales an uploaded video. Give `width`, `height` or both (even, 1–7680); if only one is given the other keeps the aspect ratio (rounded to even). Neither → 422. Returns MP4 (H.264) with **all** audio tracks copied. |

```bash
curl http://localhost:8000/health
curl -X POST http://localhost:8000/resolution \
  -F "video=@/content/drive/MyDrive/S2_videos/bbb_20s.mp4" \
  -F width=640 -F height=360 -o bbb_640x360.mp4
# only width -> height computed keeping the aspect ratio (640x360 for 16:9)
curl -X POST http://localhost:8000/resolution \
  -F "video=@/content/drive/MyDrive/S2_videos/bbb_20s.mp4" \
  -F width=640 -o bbb_w640.mp4
```
