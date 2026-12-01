# Practice 1 — From RGB to JPEG

This practice explores the main stages of image and video processing, from color conversion to compression. The original S1 notebook is kept in [`../first_seminar/`](../first_seminar/) as the detailed lab record. Its Python classes have also been reorganized into reusable modules under `services/`, with a FastAPI application under `app/` and regression tests under `tests/`.

## The ten exercises

| # | Exercise | Explanation |
|---|---|---|
| 1 | Install and inspect FFmpeg | Install FFmpeg and inspect its version and available codecs. |
| 2 | RGB and YUV color spaces | Convert RGB values to YUV and back using BT.601 coefficients. |
| 3 | Chroma subsampling | Compare 4:4:4, 4:2:2, 4:2:0, and 4:1:1 sampling, and observe how reducing chroma resolution affects image detail. |
| 4 | Resize with FFmpeg | Resize an image to different scales and compare bicubic and Lanczos interpolation. |
| 5 | Zigzag scan | Reorder the coefficients of an 8×8 block in JPEG zigzag order and implement the inverse operation. |
| 6 | DCT and quantization | Apply the two-dimensional DCT and inverse DCT, and examine how a quality-scaled quantization table affects coefficients. |
| 7 | Run-length encoding | Encode and decode consecutive repeated values using run-length pairs. |
| 8 | Mini-JPEG and FFmpeg comparison | Run a simplified JPEG pipeline and compare its output size and PSNR with FFmpeg. |
| 9 | DWT: JPEG and JPEG 2000 | Apply a Haar wavelet transform, inspect its subbands, and compare reconstruction quality using image metrics. |
| 10 | AI review and automated tests | Review AI suggestions, record which were accepted or rejected, and run regression tests for the image-processing classes. |

Detailed explanations and exercise answers are in the [S1 notebook](../first_seminar/first_seminar.ipynb) and its [seminar README](../first_seminar/README_first_seminar.md). The AI review is recorded in [`../first_seminar/AI_REVIEW.md`](../first_seminar/AI_REVIEW.md).

## Project structure

```text
practice1/
├── app/
│   └── main.py                 # FastAPI health check and image-processing API
├── services/
│   ├── color.py                # RGB/YUV conversion and zigzag scan
│   ├── dwt.py                  # Haar wavelet transform
│   ├── image_processing.py     # Image loading, resizing, chroma subsampling
│   ├── jpeg.py                 # DCT, quantization, RLE, and PSNR helpers
│   └── mini_jpeg.py            # Educational mini-JPEG encoder
├── tests/
│   ├── test_api.py             # API endpoint tests
│   └── test_s1.py              # S1 service regression tests
├── exercise_01_fastapi/
├── exercise_02_ffmpeg/
├── requirements.txt
└── PROMPTS.md
```

## FastAPI endpoints

The API exposes the S1 image-processing operations through four endpoints:

- `POST /color/rgb-to-yuv` accepts RGB channel values as JSON and returns YUV values.
- `POST /image/resize` accepts a PNG or JPEG upload and requested dimensions, then returns a resized PNG.
- `POST /image/chroma` accepts an image and a `subsampling` mode (`4:4:4`, `4:2:2`, or `4:2:0`), then returns a PNG.
- `POST /jpeg/encode` accepts an image and optional quality, then returns the mini-JPEG stream size and PSNR. This is an educational format, not a standards-compliant JPEG file.

## Install, run, and test

From the repository root:

```bash
python -m pip install -r practice1/requirements.txt
cd practice1
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open <http://127.0.0.1:8000/docs> locally, or open port 8000 in Codespaces and append `/docs` to its forwarded URL.

Run the API and legacy S1 tests from the repository root:

```bash
python -m pytest practice1/tests first_seminar/test_first_seminar.py -v
```

See the exercise-specific READMEs for instructions on the [FastAPI exercise](exercise_01_fastapi/README.md) and [FFmpeg container exercise](exercise_02_ffmpeg/README.md).
