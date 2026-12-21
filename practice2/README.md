# Practice 2 – Codec Wars

Multi-codec video converter and streaming backend (FastAPI + FFmpeg).

## Run

From `practice2/`:

```bash
pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000
```

The interactive documentation of every endpoint, including the ones inherited from Seminar 2,
is at `http://localhost:8000/docs`.

## Endpoints

- `GET /codecs` – target codecs (VP8, VP9, H.265, AV1), the FFmpeg encoder of each one and
  whether it is available in this FFmpeg build.

  ```bash
  curl http://localhost:8000/codecs
  ```
- `POST /convert` – converts the uploaded video to `codec`: `vp8` or `vp9` (WebM, Opus), `h265`
  or `av1` (MP4, AAC). Optional: `bitrate` (kbit/s) and `height` (even, keeps the aspect ratio).
  Only the first audio track is kept, as stereo.

  ```bash
  curl -F video=@input.mp4 -F codec=vp9 http://localhost:8000/convert -o output.webm
  curl -F video=@input.mp4 -F codec=av1 -F bitrate=1000 -F height=720 \
    http://localhost:8000/convert -o output.mp4
  ```

## Experiments

- `scripts/ex3_codec_wars.py` – compares the 4 codecs at 1000 kbit/s (encoding time, file size,
  real bitrate and VMAF) and saves the results in `evidence/ex3_codec_wars.*`. It needs an FFmpeg
  build with `libvmaf`, by default `/content/ffmpeg-vmaf/ffmpeg`.

  ```bash
  FFMPEG_VMAF=/path/to/ffmpeg python scripts/ex3_codec_wars.py --video input.mp4
  ```
