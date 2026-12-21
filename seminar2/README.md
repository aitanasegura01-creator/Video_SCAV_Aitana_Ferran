# Seminar 2 – MPEG-4 Lab API

FastAPI service that takes MP4 videos apart using FFmpeg (all calls go through `services/ffmpeg.py`).

Run: `cd seminar2 && uvicorn app.main:app --reload` · Tests: `pytest seminar2/tests -v` (from repo root)

## Endpoints

| Method | Path | What it does |
|---|---|---|
| GET | `/health` | Health check → `{"status": "ok"}` |
| POST | `/resolution` | Rescales an uploaded video. Give `width`, `height` or both (even, 1–7680); if only one is given the other keeps the aspect ratio (rounded to even). Neither → 422. Returns MP4 (H.264) with **all** audio tracks copied. |
| POST | `/chroma` | Changes the chroma subsampling. `subsampling` = `4:4:4`, `4:2:2` or `4:2:0` (anything else → 422). Returns MP4 (H.264) with all audio tracks copied. |
| POST | `/chroma/compare` | Generates the three versions and returns JSON with the size of each one (bytes and MB = 10^6 bytes) and the % difference relative to the original. |
| POST | `/video-info` | Returns JSON with the video's codec, profile, level, bitrate (video stream and whole file, bit/s), fps, pixel format, resolution and duration (s). Values the file does not provide are `null`. |
| POST | `/bbb-container` | Cuts the first `duration` seconds (default 20, 1–600, anything else → 422) and returns one MP4 with 4 tracks: the original video (copied) + AAC mono + MP3 stereo 96 kb/s + AC3, all encoded from the first audio track. The audio is first exported to three temporary files (`.aac`, `.mp3`, `.ac3`), which are then packaged with the video. |
| POST | `/tracks` | Returns JSON with the number of tracks of an MP4 (`track_count`) and the `index`, `codec_type` and `codec_name` of each one. Files that are not MP4/MOV → 400. |
| POST | `/motion-vectors` | Returns the video (MP4, H.264, audio copied) with a 16x16 macroblock grid and its motion vectors drawn as arrows. The grid is fixed: it does not show the real partitions. Only H.264, MPEG-4 and MPEG-2 videos; other codecs → 400. |
| POST | `/histogram` | Returns the video (MP4, H.264, audio copied) with its real-time YUV histogram on the right: three separate plots, from top to bottom Y, U and V. The output is wider than the input by half of its height (1920x1080 → 2460x1080). Images, text and audio-only files → 400. |
| POST | `/gop` | Returns JSON with the type (`I`, `P`, `B`) and size in bytes of every video frame, in display order, plus the number of frames and average size of each type (`null` if there are none) and the total size of the video frames (no audio or container). Images, text and audio-only files → 400. |
| POST | `/thumbnail` | Returns one frame of the video as a JPEG with the video's size. `timestamp` = position in seconds (default 1.0). Negative, non-numeric or after the end of the video track → 422. Images, text and audio-only files → 400. |

```bash
curl http://localhost:8000/health
curl -X POST http://localhost:8000/resolution \
  -F "video=@/content/drive/MyDrive/S2_videos/bbb_20s.mp4" \
  -F width=640 -F height=360 -o bbb_640x360.mp4
# only width -> height computed keeping the aspect ratio (640x360 for 16:9)
curl -X POST http://localhost:8000/resolution \
  -F "video=@/content/drive/MyDrive/S2_videos/bbb_20s.mp4" \
  -F width=640 -o bbb_w640.mp4
# chroma subsampling: one version, or the size comparison of the three
curl -X POST http://localhost:8000/chroma \
  -F "video=@/content/drive/MyDrive/S2_videos/bbb_20s.mp4" \
  -F subsampling=4:2:2 -o bbb_yuv422p.mp4
curl -X POST http://localhost:8000/chroma/compare \
  -F "video=@/content/drive/MyDrive/S2_videos/bbb_20s.mp4"
# technical metadata as JSON
curl -X POST http://localhost:8000/video-info \
  -F "video=@/content/drive/MyDrive/S2_videos/bbb_20s.mp4"
# 20 s container with 1 video + 3 audio tracks
curl -X POST http://localhost:8000/bbb-container \
  -F "video=@/content/drive/MyDrive/S2_videos/bbb_1080p.mp4" \
  -F duration=20 -o bbb_container.mp4
# number of tracks, with the type and codec of each one
curl -X POST http://localhost:8000/tracks -F "video=@bbb_container.mp4"
# macroblock grid and motion vectors
curl -X POST http://localhost:8000/motion-vectors \
  -F "video=@/content/drive/MyDrive/S2_videos/bbb_20s.mp4" -o bbb_motion_vectors.mp4
# YUV histogram next to the video
curl -X POST http://localhost:8000/histogram \
  -F "video=@/content/drive/MyDrive/S2_videos/bbb_20s.mp4" -o bbb_histogram.mp4
# type and size of every frame (GOP)
curl -X POST http://localhost:8000/gop \
  -F "video=@/content/drive/MyDrive/S2_videos/bbb_20s.mp4"
# frame at second 10 as JPEG
curl -X POST http://localhost:8000/thumbnail \
  -F "video=@/content/drive/MyDrive/S2_videos/bbb_20s.mp4" \
  -F timestamp=10 -o bbb_thumbnail.jpg
```

## GOP experiment (exercise 9)

`python seminar2/scripts/ex9_gop_experiment.py clip.mp4` (from the repo root) encodes a clip with `-g` 12/60/250 and
`-bf` 0/2, sends each version to `/gop` and writes `screenshots/ex9_gop_comparison.json` and `screenshots/ex9_gop_chart.png`.
