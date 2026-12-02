# PRACTICE 1 — Image and video processing API

FastAPI service for RGB/YUV conversion, image resizing and chroma subsampling, the educational mini-JPEG encoder, JPEG/JPEG-2000 comparison, and resizing through a separate FFmpeg container.

## Start from a fresh clone

Requirements: Git and Docker with the Compose plugin (`docker compose`). From the repository root:

```bash
git clone https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran.git
cd Video_SCAV_Aitana_Ferran/practice1
docker compose up --build
```

Open <http://localhost:8000/docs>. Check the API with `curl -fS http://localhost:8000/health`; expected response: `{"status":"ok"}`. Stop the stack with Ctrl+C and `docker compose down`.

## Architecture

```mermaid
flowchart LR
    Client[HTTP client / Swagger UI] --> API[FastAPI app<br/>app/main.py]
    API --> Color[services/color.py]
    API --> Image[services/image_processing.py]
    API --> Mini[services/mini_jpeg.py]
    API --> Battle[services/codec_battle.py]
    Battle --> Pillow[Pillow JPEG and JPEG 2000 codecs]
    Battle --> Metrics[NumPy PSNR and scikit-image SSIM]
    API --> FFC[services/ffmpeg_client.py]
    FFC -->|image bytes| Vol[(practice1_shared volume)]
    FFC -->|job metadata over Compose network| Bridge[exercise_02_ffmpeg/server.py]
    Bridge -->|image bytes| Vol
    Bridge --> FFmpeg[FFmpeg process]
    FFmpeg --> Vol
    Bridge -->|PNG response| FFC
    API --> Client
```

Only `/ffmpeg/resize` uses the FFmpeg service. Its file data is exchanged through the named volume `practice1_shared`; generated filenames and resize dimensions are sent to the private HTTP bridge. The bridge is not published to a host port. `/image/resize` and `/image/chroma` use the API's Pillow/NumPy helpers. `/jpeg/encode` returns metrics for an educational mini-JPEG stream, not a standards-compliant JPEG file. `/battle` reports the closest attainable output sizes, not an exact size guarantee; JPEG 2000 depends on Pillow codec support.

## Exercise 5 — communication design justification

The containers share the Compose named volume `practice1_shared` for image files, while a small HTTP request on the private Compose network carries only the generated filenames and resize dimensions. This keeps image bytes out of the metadata request and avoids exposing the FFmpeg bridge on a host port. The bridge validates generated filenames before using them. **Rewrite this paragraph in your own words before submission**, as the assignment explicitly asks for a personally written justification.

## API endpoints and curl examples

Run commands from `practice1/` while Compose is running. The bundled example image is `screenshots/ex4_resize.png`; binary responses are saved with `-o`.

### `GET /health`

```bash
curl -fS http://localhost:8000/health
```

### `POST /color/rgb-to-yuv`

```bash
curl -fS -X POST http://localhost:8000/color/rgb-to-yuv \
  -H 'Content-Type: application/json' \
  -d '{"r":12,"g":200,"b":89}'
```

### `POST /image/resize`

```bash
curl -fS -X POST http://localhost:8000/image/resize \
  -F 'file=@screenshots/ex4_resize.png' -F 'width=320' -F 'height=240' \
  -o resized.png
```

### `POST /image/chroma`

`subsampling` accepts `4:4:4`, `4:2:2`, or `4:2:0`.

```bash
curl -fS -X POST http://localhost:8000/image/chroma \
  -F 'file=@screenshots/ex4_resize.png' -F 'subsampling=4:2:0' \
  -o chroma.png
```

### `POST /jpeg/encode`

```bash
curl -fS -X POST 'http://localhost:8000/jpeg/encode?quality=50' \
  -F 'file=@screenshots/ex4_resize.png'
```

The JSON response includes `format`, `quality`, `size_bytes`, and `psnr_db`.

### `POST /ffmpeg/resize`

```bash
curl -fS -X POST http://localhost:8000/ffmpeg/resize \
  -F 'file=@screenshots/ex4_resize.png' -F 'width=320' -F 'height=240' \
  -o ffmpeg-resized.png
```

### `POST /battle`

`target_size_bytes` must be between 64 bytes and 10 MiB. Results include size, PSNR, SSIM, and the selected codec parameter for both formats.

```bash
curl -fS -X POST http://localhost:8000/battle \
  -F 'file=@screenshots/ex4_resize.png' -F 'target_size_bytes=5000'
```

## Exercise 2 — standalone FFmpeg container

The standalone CLI image and the Compose HTTP bridge are deliberately separate. From the repository root:

```bash
docker build -t practice1-ffmpeg -f practice1/exercise_02_ffmpeg/Dockerfile practice1/exercise_02_ffmpeg
docker run --rm practice1-ffmpeg -version
```

Compose uses `exercise_02_ffmpeg/Dockerfile.service` for the HTTP bridge. Capture the actual local output of `docker run --rm practice1-ffmpeg -version` as the exercise evidence; package version depends on the build environment.

## Tests and coverage

From `practice1/`:

```bash
docker compose run --rm api pytest
```

`pytest.ini` enables coverage for `app` and `services` and makes the test command fail below 70%. The checked-in screenshot is `screenshots/ex7_coverage.png`; rerun the command and record the current output when verifying a new checkout. The documented AI-generated test issue and manual correction are in `PROMPTS.md` (mock response headers were changed from a plain dict to `email.message.Message`, matching urllib's interface).

## Evidence and remaining local verification

- Exercise 1: `screenshots/ex1_docs.png`, `screenshots/ex1_health.png`.
- Exercise 4: `screenshots/ex4_color.png.png`, `screenshots/ex4_resize.png`, `screenshots/ex4_chroma.png`, `screenshots/ex4_jpeg.png`.
- Exercise 6: `screenshots/ex6_battle.png`.
- Exercise 7: `screenshots/ex7_coverage.png`.
- Exercises 9 and 10: review and attack notes are in `EXERCISE_09_REVIEW.md` and `AI_ATTACKS.md`. Their tables identify local Docker image-size measurements and attack/test execution that still need to be recorded. Do not treat those as completed measurements or executed attacks until you run them and add the real results.

## Project layout

```text
practice1/
├── app/main.py                 # FastAPI routes
├── services/                   # Image, color, JPEG, DWT, FFmpeg and codec logic
├── tests/                      # API, service and S1 regression tests
├── exercise_02_ffmpeg/
│   ├── Dockerfile              # Standalone FFmpeg CLI image
│   ├── Dockerfile.service      # Compose HTTP bridge image
│   └── server.py               # Bridge that invokes FFmpeg
├── exercise_05_compose/        # Exercise 5 notes
├── screenshots/                # Exercise screenshots and test evidence
├── docker-compose.yml          # API + bridge + named volume
├── Dockerfile                  # FastAPI image
├── pytest.ini                  # pytest-cov configuration
└── requirements.txt            # Python dependencies
```

The original S1 notebook and background are in [`../first_seminar/`](../first_seminar/). AI prompts and recorded manual changes are in [`PROMPTS.md`](PROMPTS.md).
