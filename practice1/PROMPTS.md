# AI prompts and manual changes — Practice 1

## Exercise 1 prompt

> Use Python only. Create a project called `practice1` in the existing SCAV repository. Build a FastAPI API with `GET /health`, Docker support, tests, a README, and interactive Swagger documentation.

## Exercise 3 prompt

> Move the S1 implementation into a clean structure with `app/`, `services/`, and `tests/`; split the code into meaningful modules and keep the S1 tests passing.

## Exercise 4 prompt

> Add four FastAPI endpoints:
>
> - `POST /color/rgb-to-yuv` with JSON input and JSON output.
> - `POST /image/resize` with an uploaded image and width/height parameters, returning the resized image.
> - `POST /image/chroma` with an uploaded image and `4:4:4`, `4:2:2`, or `4:2:0` subsampling selection, returning the processed image.
> - `POST /jpeg/encode` with an uploaded image, returning the encoded size and PSNR.
>
> Add tests and capture one `/docs` screenshot for each endpoint.

## Exercise 5 prompt

> Implement Docker Compose for the API and FFmpeg containers. Use a shared volume and a lightweight HTTP bridge for metadata, and document why this communication design is appropriate and safe.

For the communication design between the API and the FFmpeg container, we have employed a hybrid architecture: a shared Docker volume (`shared_media`) for file exchange, combined with a lightweight HTTP request to notify the system of an event.
The primary reason for this is efficiency; transferring large video files or images via HTTP requests between containers consumes significant bandwidth and memory.
By using a shared volume, both containers gain direct access to the same file system, making read and write operations instantaneous.
Meanwhile, we use an HTTP request (POST `/process`) solely to transmit metadata, such as the file name.
We opted against more complex alternatives—such as using message queues or executing commands directly from the API via `docker exec`—because the latter would require exposing the Docker socket, which poses a security risk. Therefore, this combination offers us a decoupled, safe and highly efficient system.

## Exercise 6 prompt

> Implement a FastAPI `POST /battle` endpoint for the S1 JPEG-versus-JPEG2000 image comparison. Accept an uploaded image and a target encoded file size in bytes. Encode the image using both JPEG and JPEG2000, choose for each codec the available quality/compression setting whose output size is closest to the target, decode each result, and return JSON with the actual byte size, PSNR, and SSIM for each codec. Validate uploads and parameters, add tests for the successful response and invalid size, include the required dependency in the API container, and document manual fixes here.

## Exercise 6 implementation and manual fixes

- Added `services/codec_battle.py`; JPEG and JPEG 2000 candidates are encoded in memory and the nearest attainable output size is selected for each codec. Results report the actual size and reconstruction metrics, rather than claiming the requested target is exact.
- Added `POST /battle`, which accepts multipart `file` and `target_size_bytes`; target size is limited to 64 bytes–10 MiB, and existing image validation/10 MiB upload cap are reused.
- Added PSNR and SSIM tests plus validation coverage. Added `scikit-image` as the SSIM implementation dependency so it is installed in the Docker image via `requirements.txt`.
- Verified in Codespaces with Pillow 13.0.0 / Python 3.14.2; JPEG 2000 was available. `python -m pytest tests/test_api.py -v` reported **11 passed**.
- No manual source-code fixes were required after running that Exercise 6 test suite. A Starlette deprecation warning appeared but did not fail tests.

## Exercise 7 prompt

> Use FastAPI TestClient to generate and run automated tests for every endpoint in the Practice 1 API, including happy paths and invalid requests. Make the suite run inside the API Docker image with `docker compose run api pytest`. Add pytest-cov and configure a minimum of 70% coverage. Include tests for helper/service failure paths, and document one AI-generated test that was incorrect and the correction made to it.

## Exercise 7 implementation and manual fixes

- Added `pytest-cov` and `pytest.ini` so the requested Docker command automatically runs coverage for `app` and `services`, prints a terminal report, and fails if total coverage is below 70%.
- Updated the API image to copy the tests and pytest configuration into the container. `docker compose run --rm api pytest` is the verification command.
- Expanded endpoint tests for success, validation errors, invalid uploads, codec support errors, and FFmpeg-service failures; added service tests for image helpers, DWT/JPEG validation, and FFmpeg HTTP-client success/error cleanup paths.
- **AI-generated test that was wrong:** the FFmpeg-client mocks represented `response.headers` as a normal dictionary. The production client calls `response.headers.get_content_type()`, so the test raised `AttributeError` before checking the intended behavior.
- **Manual fix:** replaced the mock dictionaries with `email.message.Message` objects and assigned their `Content-Type` headers. This provides the same interface used by `urllib` responses while preserving the original assertions.
- Docker verification completed: **36 passed**, **96.19% total coverage**, exceeding the required 70%. One Starlette deprecation warning appeared, but no tests failed.

## Exercise 8 prompt

> Inspect the actual Practice 1 source code and generate a Mermaid architecture diagram for the README. Check every diagram connection against the FastAPI routes, service imports, Docker Compose file, FFmpeg HTTP bridge, shared volume, and codec battle implementation. Create a beginner-friendly README explaining what the project does, prerequisites, setup/run commands, every endpoint with a curl example, tests/coverage, and project layout. Correct any diagram details that do not match the implementation.

## Exercise 8 architecture review and manual corrections

- Checked the diagram against `app/main.py`, the `services/` modules, `docker-compose.yml`, `services/ffmpeg_client.py`, and `exercise_02_ffmpeg/server.py`.
- The diagram shows that only `/ffmpeg/resize` crosses to the FFmpeg service; its input/output file bytes use the named shared volume while job metadata travels over HTTP. The other image routes and `/battle` run in the API container.
- Clarified in the README that `/jpeg/encode` is an educational mini-JPEG stream, and that `/battle` returns the closest attainable target size rather than promising an exact byte match. JPEG 2000 availability depends on the Pillow build.
- README command examples use paths relative to `practice1/` and include curl examples for every current API route.
- The README now embeds Exercise 4 Swagger captures, the Exercise 6 battle capture, and the Exercise 7 terminal coverage capture directly.

## Implementation changes

- Kept the FastAPI application in `practice1/app/main.py`.
- Added `practice1/services/image_processing.py` for image decoding, resizing, and chroma subsampling.
- Added `practice1/services/mini_jpeg.py` for the educational DCT/quantization/RLE mini-JPEG pipeline.
- Exposed RGB conversion through the existing `ColorTranslator` service.
- Added API tests for JSON, image uploads, resize dimensions, all three chroma modes, mini-JPEG metrics, and invalid uploads.
- Added `Pillow`, `scikit-image`, `pytest-cov`, and `python-multipart` to `practice1/requirements.txt`.

## Manual changes

- Verified and installed the project dependencies locally.
- Captured `/docs` screenshots for `/color/rgb-to-yuv`, `/image/resize`, `/image/chroma`, and `/jpeg/encode`.
- Saved the screenshots in `practice1/screenshots/` and linked them in `practice1/README.md`.
- Embedded the Exercise 6 battle screenshot and Exercise 7 Docker coverage screenshot in the README.
- Kept the S1 classes and original compatibility tests separate from the new API code.
- The existing `ex4_color.png.png` filename retains a duplicate `.png` extension; it can be renamed to `ex4_color.png` and the README link updated in a future cleanup.
