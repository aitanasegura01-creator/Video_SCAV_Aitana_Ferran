# Practice 1 — Ten exercises

Exercise 3 reorganizes the S1 Python implementation and API into importable modules. The original notebook stays in `../first_seminar/` as the historical lab record; the S1 tests run against the extracted service classes.

## Structure

```text
practice1/
├── app/
│   └── main.py                 # FastAPI app and /health route
├── services/
│   ├── color.py                # RGB/YUV conversion and zigzag scan
│   ├── jpeg.py                 # DCT, quantization, RLE, PSNR helpers
│   └── dwt.py                  # Haar wavelet transform
├── tests/
│   ├── test_api.py
│   └── test_s1.py
├── exercise_01_fastapi/
├── exercise_02_ffmpeg/
├── Dockerfile
└── requirements.txt
```

## Run the tests

From the repository root:

```bash
python -m pip install -r practice1/requirements.txt
python -m pytest practice1/tests -v
```

The legacy S1 tests can also be run from the root using `python -m pytest first_seminar/test_first_seminar.py -v`; `first_seminar/first_seminar.py` is a compatibility export to the new service modules.

## Exercises

1. [Exercise 1 — FastAPI + Docker](exercise_01_fastapi/README.md): API with `GET /health` and interactive `/docs`.
2. [Exercise 2 — FFmpeg in its own container](exercise_02_ffmpeg/README.md): dedicated FFmpeg container and version check.
3. **Exercise 3 — Migrate S1**: clean `app/`, `services/`, and `tests/` structure with S1 regression tests.

## Screenshots

For now, keep manually captured screenshots in [`screenshots/`](screenshots/). Do not commit large image or video files.
