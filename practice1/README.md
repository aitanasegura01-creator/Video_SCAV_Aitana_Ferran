# PRACTICE 1 — Image and video processing API

A FastAPI service for experimenting with image color conversion, resizing, chroma subsampling, a small educational JPEG-like encoder, JPEG-versus-JPEG-2000 quality comparison, and resizing through a separate FFmpeg container.

## What you need

- Git
- Docker with the Compose plugin (`docker compose`)
- An image in PNG or JPEG format for the upload examples. The repository includes `screenshots/ex4_resize.png` for testing.

## Start from a fresh clone

Run these commands from the repository root:

```bash
git clone https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran.git
cd Video_SCAV_Aitana_Ferran/practice1
docker compose up --build
```

Compose builds and starts the API and FFmpeg service. Leave this terminal running. Open <http://localhost:8000/docs> for interactive Swagger documentation, or check the API health with:

```bash
curl http://localhost:8000/health
```

Expected response:

```json
{"status":"ok"}
```

To stop the stack, press Ctrl+C, then run `docker compose down` from `practice1/`.

## Architecture

This diagram describes the checked-in implementation: FastAPI routes call the Python service modules; the FFmpeg resize route uses an HTTP metadata request and a shared volume for image bytes; and `/battle` encodes/decodes both formats in the API process to calculate metrics.

```mermaid
flowchart LR
    Client[HTTP client / Swagger UI]
    API[FastAPI app<br/>app/main.py]
    Color[ColorTranslator<br/>services/color.py]
    Image[Image helpers<br/>services/image_processing.py]
    MiniJPEG[Mini-JPEG encoder<br/>services/mini_jpeg.py]
    Battle[Codec battle<br/>services/codec_battle.py]
    Metrics[NumPy PSNR<br/>scikit-image SSIM]
    FFClient[FFmpeg HTTP client<br/>services/ffmpeg_client.py]
    Volume[(Docker named volume<br/>practice1_shared)]
    FFServer[HTTP bridge<br/>exercise_02_ffmpeg/server.py]
    FFmpeg[FFmpeg process]

    Client -->|JSON / multipart upload| API
    API --> Color
    API --> Image
    API --> MiniJPEG
    API -->|POST /battle| Battle
    Battle -->|JPEG + JPEG 2000 encode/decode| Pillow[Pillow codecs]
    Battle --> Metrics
    API -->|POST /ffmpeg/resize| FFClient
    FFClient -->|write input PNG| Volume
    FFClient -->|HTTP metadata request| FFServer
    FFServer -->|read input / write output| Volume
    FFServer --> FFmpeg
    FFmpeg --> Volume
    FFServer -->|response PNG| FFClient
    FFClient --> API
    API -->|JSON or image response| Client
```

## Implementation notes

- `/image/resize` and `/image/chroma` use Pillow/NumPy helpers within the API container.
- `/jpeg/encode` is an educational mini-JPEG pipeline; it does not produce a standards-compliant JPEG file.
- `/battle` uses Pillow's JPEG and JPEG 2000 codecs. It selects the closest available output size to the requested target and reports the actual encoded size, PSNR, and SSIM for each codec. Encoded file sizes are discrete, so the target is not guaranteed to match exactly. The endpoint returns 503 if the Pillow build lacks JPEG 2000 support.
- `/ffmpeg/resize` asks the FFmpeg container to resize an image. The API and FFmpeg service exchange file contents through a Compose named volume and communicate the job metadata over the Compose network.

## Exercise 5 — Communication design justification

We have used Docker Compose to start the two containers and allow them to work together. So that the API can communicate with the FFmpeg container, we have chosen to use a shared volume and HTTP requests. In this way, the two containers can access the same files: the API saves the files that have to be processed in the shared volume and sends an HTTP request to FFmpeg with the necessary information. FFmpeg then accesses the files to perform the required operations. Once the process is finished, FFmpeg saves the result in the same volume so that the API can retrieve it. We have chosen this option because it is a simple and practical solution, as it allows containers to share files and communicate without having to implement other more complex systems. In addition, each container maintains its own function independently.

## Limits and error codes

| Limit | Response |
|---|---|
| Upload or request body over 10 MiB | 413 |
| Image over 16,777,216 pixels | 400 |
| `/jpeg/encode` image over 4,194,304 pixels | 413 |
| More than 4 image jobs at the same time | 503 with `Retry-After` |
| FFmpeg service failure | 502 |

Identical images report a PSNR of 100 dB, as in S1.

## API endpoints and curl examples

Run the examples from `practice1/` while Compose is running. They use the bundled `screenshots/ex4_resize.png` image. `curl -o` writes the binary image responses to local files.

### GET `/health`

```bash
curl -fS http://localhost:8000/health
```

### POST `/color/rgb-to-yuv`

JSON input; returns JSON YUV channels:

```bash
curl -fS -X POST http://localhost:8000/color/rgb-to-yuv \
  -H 'Content-Type: application/json' \
  -d '{"r":12,"g":200,"b":89}'
```

### POST `/image/resize`

Multipart image and output dimensions; saves the returned PNG:

```bash
curl -fS -X POST http://localhost:8000/image/resize \
  -F 'file=@screenshots/ex4_resize.png' \
  -F 'width=320' \
  -F 'height=240' \
  -o resized.png
```

### POST `/image/chroma`

Choose one of `4:4:4`, `4:2:2`, or `4:2:0`:

```bash
curl -fS -X POST http://localhost:8000/image/chroma \
  -F 'file=@screenshots/ex4_resize.png' \
  -F 'subsampling=4:2:0' \
  -o chroma.png
```

### POST `/jpeg/encode`

The quality is a query parameter from 1 to 100; the image is multipart form data:

```bash
curl -fS -X POST 'http://localhost:8000/jpeg/encode?quality=50' \
  -F 'file=@screenshots/ex4_resize.png'
```

The JSON response includes `format`, `quality`, `size_bytes`, and `psnr_db`.

### POST `/ffmpeg/resize`

The API forwards this request to the FFmpeg container and returns a PNG:

```bash
curl -fS -X POST http://localhost:8000/ffmpeg/resize \
  -F 'file=@screenshots/ex4_resize.png' \
  -F 'width=320' \
  -F 'height=240' \
  -o ffmpeg-resized.png
```

### POST `/battle`

Compare JPEG and JPEG 2000 at a target file size in bytes (allowed range: 64 bytes to 10 MiB). The response contains each codec's actual size, PSNR, SSIM, and selected quality/compression parameter:

```bash
curl -fS -X POST http://localhost:8000/battle \
  -F 'file=@screenshots/ex4_resize.png' \
  -F 'target_size_bytes=5000'
```

## Exercise 7 — AI test failures and Docker coverage

**Wrong AI test 1.** The AI-generated FFmpeg response mocks represented `response.headers` as a dictionary, but `resize_with_ffmpeg()` calls `response.headers.get_content_type()`. The test raised `AttributeError` before reaching the behavior under test. The mocks now use `email.message.Message`.

**Wrong AI test 2.** `test_image_with_excessive_pixel_dimensions_is_rejected_before_decode` built a PNG with no `IDAT` chunk. Pillow rejected it as invalid, so the expected "pixel limit" message never appeared (reproduced with Pillow 13.0.0). The fake PNG now includes an `IDAT` chunk, and a 20000×20000 case covers Pillow's `DecompressionBombError`, which the code did not catch.

Latest Docker run (commit `08e8dbf`): **47 tests passed, 97.39% coverage** ([output](evidence/coverage.txt)).

![Docker test coverage](screenshots/ex7_coverage.png)

## Evidence

| Exercise | Evidence |
|---|---|
| 1 | [`/docs`](screenshots/ex1_docs.png), [`/health`](screenshots/ex1_health.png) |
| 2 | [`ffmpeg -version`](evidence/ffmpeg-version.txt) |
| 4 | [color](screenshots/ex4_color.png), [resize](screenshots/ex4_resize.png), [chroma](screenshots/ex4_chroma.png), [mini-JPEG](screenshots/ex4_jpeg.png) |
| 5 | [Compose run](evidence/compose.txt) |
| 6 | [`/battle`](screenshots/ex6_battle.png) |
| 7 | [coverage screenshot](screenshots/ex7_coverage.png), [full test output](evidence/coverage.txt) |
| 9 | [image sizes](evidence/image-sizes.txt) |
| 10 | attacks [before](evidence/attacks_before.md) and [after](evidence/attacks_after.md) |

On a machine with Docker and the full Git history (for example Codespaces), run from `practice1/`:

```bash
bash collect_evidence.sh
```

It saves the FFmpeg version, image sizes before and after, test coverage, and the attack results before and after the fixes.

## Run the test suite and coverage in Docker

The API image includes pytest, pytest-cov, and the tests. From `practice1/`:

```bash
docker compose run --rm api pytest
```

Coverage is collected for `app` and `services`; `pytest.ini` makes the command fail if total coverage is below 70%.

To run the tests directly on your machine instead, install the project requirements and run pytest from this directory:

```bash
python -m pip install -r requirements.txt
python -m pytest
```

## Project layout

```text
practice1/
├── app/main.py                 # FastAPI routes
├── services/
│   ├── codec_battle.py         # JPEG/JPEG 2000 comparison and metrics
│   ├── color.py                # RGB/YUV conversion and zigzag scan
│   ├── dwt.py                  # Haar wavelet helpers
│   ├── ffmpeg_client.py        # API-side FFmpeg HTTP client
│   ├── image_processing.py     # Loading, resizing, chroma subsampling
│   ├── jpeg.py                 # DCT, quantization, RLE, PSNR helpers
│   └── mini_jpeg.py            # Educational mini-JPEG encoder
├── tests/                      # API, service and S1 regression tests
├── exercise_01_fastapi/        # Snapshot of the minimal Exercise 1 API
├── exercise_02_ffmpeg/         # FFmpeg CLI image and Compose HTTP bridge
├── exercise_05_compose/        # Exercise 5 run notes
├── attacks/run_attacks.py      # Exercise 10 attacks
├── screenshots/                # Swagger and coverage screenshots
├── collect_evidence.sh         # Generates the files in evidence/
├── docker-compose.yml          # API + FFmpeg services and shared volume
├── Dockerfile                  # FastAPI image
├── pytest.ini                  # pytest-cov configuration (70% minimum)
├── requirements.txt            # Python dependencies
├── PROMPTS.md                  # AI prompts, fixes and verification
├── AI_REVIEW.md                # Exercise 9
└── AI_ATTACKS.md               # Exercise 10
```

The original S1 seminar is in [`../first_seminar/`](../first_seminar/).
