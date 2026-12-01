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

To stop the stack, press `Ctrl+C`, then run `docker compose down` from `practice1/`.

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

### Implementation notes

- `/image/resize` and `/image/chroma` use Pillow/NumPy helpers within the API container.
- `/jpeg/encode` is an educational mini-JPEG pipeline; it does not produce a standards-compliant JPEG file.
- `/battle` uses Pillow's JPEG and JPEG 2000 codecs. It selects the closest available output size to the requested target and reports the actual encoded size, PSNR, and SSIM for each codec. Encoded file sizes are discrete, so the target is not guaranteed to match exactly. The endpoint returns `503` if the Pillow build lacks JPEG 2000 support.
- `/ffmpeg/resize` asks the FFmpeg container to resize an image. The API and FFmpeg service exchange file contents through a Compose named volume and communicate the job metadata over the Compose network.

## Exercise 5 — Communication design justification

For the communication design between the API and the FFmpeg container, we have employed a hybrid architecture: a shared Docker volume (`shared_media`) for file exchange, combined with a lightweight HTTP request to notify the system of an event.
The primary reason for this is efficiency; transferring large video files or images via HTTP requests between containers consumes significant bandwidth and memory.
By using a shared volume, both containers gain direct access to the same file system, making read and write operations instantaneous.
Meanwhile, we use an HTTP request (POST `/process`) solely to transmit metadata, such as the file name.
We opted against more complex alternatives—such as using message queues or executing commands directly from the API via `docker exec`—because the latter would require exposing the Docker socket, which poses a security risk. Therefore, this combination offers us a decoupled, safe and highly efficient system.

## API endpoints and curl examples

Run the examples from `practice1/` while Compose is running. They use the bundled `screenshots/ex4_resize.png` image. `curl -o` writes the binary image responses to local files.

### `GET /health`

```bash
curl -fS http://localhost:8000/health
```

### `POST /color/rgb-to-yuv`

JSON input; returns JSON YUV channels:

```bash
curl -fS -X POST http://localhost:8000/color/rgb-to-yuv \
  -H 'Content-Type: application/json' \
  -d '{"r":12,"g":200,"b":89}'
```

### `POST /image/resize`

Multipart image and output dimensions; saves the returned PNG:

```bash
curl -fS -X POST http://localhost:8000/image/resize \
  -F 'file=@screenshots/ex4_resize.png' \
  -F 'width=320' \
  -F 'height=240' \
  -o resized.png
```

### `POST /image/chroma`

Choose one of `4:4:4`, `4:2:2`, or `4:2:0`:

```bash
curl -fS -X POST http://localhost:8000/image/chroma \
  -F 'file=@screenshots/ex4_resize.png' \
  -F 'subsampling=4:2:0' \
  -o chroma.png
```

### `POST /jpeg/encode`

The `quality` is a query parameter from 1 to 100; the image is multipart form data:

```bash
curl -fS -X POST 'http://localhost:8000/jpeg/encode?quality=50' \
  -F 'file=@screenshots/ex4_resize.png'
```

The JSON response includes `format`, `quality`, `size_bytes`, and `psnr_db`.

### `POST /ffmpeg/resize`

The API forwards this request to the FFmpeg container and returns a PNG:

```bash
curl -fS -X POST http://localhost:8000/ffmpeg/resize \
  -F 'file=@screenshots/ex4_resize.png' \
  -F 'width=320' \
  -F 'height=240' \
  -o ffmpeg-resized.png
```

### `POST /battle`

Compare JPEG and JPEG 2000 at a target file size in bytes (allowed range: 64 bytes to 10 MiB). The response contains each codec's actual size, PSNR, SSIM, and selected quality/compression parameter:

```bash
curl -fS -X POST http://localhost:8000/battle \
  -F 'file=@screenshots/ex4_resize.png' \
  -F 'target_size_bytes=5000'
```

## Exercise 7 — AI test failure and Docker coverage

The AI-generated FFmpeg response mocks represented `response.headers` as a dictionary. The real `urllib` response supplies header methods, and `resize_with_ffmpeg()` calls `response.headers.get_content_type()`. This caused an `AttributeError` and the test failed before reaching the behavior under test.

The mocks were corrected to use `email.message.Message`, assign `Content-Type`, and consequently provide `get_content_type()` as the production code expects.

Docker verification: **36 tests passed** and **96.19% total coverage**.

![pytest and coverage output in Docker](screenshots/ex7_coverage.png)

## Exercise 4 API screenshots

### RGB to YUV

![RGB to YUV Swagger endpoint](screenshots/ex4_color.png.png)

### Resize

![Resize Swagger endpoint](screenshots/ex4_resize.png)

### Chroma subsampling

![Chroma Swagger endpoint](screenshots/ex4_chroma.png)

### Mini-JPEG

![Mini-JPEG Swagger endpoint](screenshots/ex4_jpeg.png)

## Exercise 6 — JPEG versus JPEG 2000

![Battle Swagger endpoint](screenshots/ex6_battle.png)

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
│   ├── codec_battle.py         # JPEG/JPEG 2000 comparison and quality metrics
│   ├── color.py                # RGB/YUV conversion and zigzag operations
│   ├── dwt.py                  # Haar wavelet helpers
│   ├── ffmpeg_client.py        # API-side FFmpeg HTTP client
│   ├── image_processing.py     # Image loading, resizing, chroma subsampling
│   ├── jpeg.py                 # DCT, quantization, RLE, PSNR helpers
│   └── mini_jpeg.py            # Educational mini-JPEG encoder
├── exercise_02_ffmpeg/
│   ├── Dockerfile              # FFmpeg service image
│   └── server.py               # Small HTTP bridge that invokes FFmpeg
├── exercise_05_compose/        # Exercise 5 notes
├── screenshots/                # Exercise screenshots and test evidence
├── tests/                      # API, service, and S1 regression tests
├── docker-compose.yml          # API + FFmpeg services and shared volume
├── Dockerfile                  # FastAPI image
├── pytest.ini                  # pytest-cov configuration (70% minimum)
└── requirements.txt            # Python dependencies
```

The original S1 seminar notebook and its background are in [`../first_seminar/`](../first_seminar/). The AI prompts and recorded manual fixes for the API exercises are in [`PROMPTS.md`](PROMPTS.md).
