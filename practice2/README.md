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
- `POST /ladder` – encodes the uploaded video as an H.264 ABR ladder (MP4, AAC): 1080p at 4500,
  720p at 2500, 480p at 1000 and 360p at 600 kbit/s, with aligned keyframes every 4 s. It never
  upscales: the rungs taller than the video are skipped, and a video smaller than all of them
  gives one rendition with its own size at 600 kbit/s. The ladder is `ENCODING_LADDER` in
  `services/ladder.py`. It returns a JSON with the `path` of each file, which stays in the temp
  folder of the server, or a ZIP with `as_zip=true` (nothing is kept in the server).

  ```bash
  curl -F video=@input.mp4 http://localhost:8000/ladder
  curl -F video=@input.mp4 -F as_zip=true http://localhost:8000/ladder -o ladder.zip
  ```

## Experiments

- `scripts/ex3_codec_wars.py` – compares the 4 codecs at 1000 kbit/s (encoding time, file size,
  real bitrate and VMAF) and saves the results in `evidence/ex3_codec_wars.*`. It needs an FFmpeg
  build with `libvmaf`, by default `/content/ffmpeg-vmaf/ffmpeg`.

  ```bash
  FFMPEG_VMAF=/path/to/ffmpeg python scripts/ex3_codec_wars.py --video input.mp4
  ```
