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
