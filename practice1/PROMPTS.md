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

## Exercise 6 prompt

> Implement a FastAPI `POST /battle` endpoint for the S1 JPEG-versus-JPEG2000 image comparison. Accept an uploaded image and a target encoded file size in bytes. Encode the image using both JPEG and JPEG2000, choose for each codec the available quality/compression setting whose output size is closest to the target, decode each result, and return JSON with the actual byte size, PSNR, and SSIM for each codec. Validate uploads and parameters, add tests for the successful response and invalid size, include the required dependency in the API container, and document manual fixes here.

## Exercise 6 implementation and manual fixes

- Added `services/codec_battle.py`; JPEG and JPEG 2000 candidates are encoded in memory and the nearest attainable output size is selected for each codec. Results report the actual size and reconstruction metrics, rather than claiming the requested target is exact.
- Added `POST /battle`, which accepts multipart `file` and `target_size_bytes`; target size is limited to 64 bytes–10 MiB, and existing image validation/10 MiB upload cap are reused.
- Added PSNR and SSIM tests plus validation coverage. Added `scikit-image` as the SSIM implementation dependency so it is installed in the Docker image via `requirements.txt`.
- Verified the development environment with Pillow 13.0.0 and Python 3.14.2. The Pillow build supports JPEG 2000, and the endpoint test passed.
- Executed `python -m pytest tests/test_api.py -v`: **11 tests passed**. This includes the `/battle` success test and the rejected target-size test.
- No manual source-code fixes were required after running the Exercise 6 test suite.
- No `/battle` request was executed against the running Uvicorn server beyond the test suite, so no live PSNR or SSIM result has been recorded here.
- One Starlette deprecation warning appeared while running `TestClient`; it does not make the Exercise 6 tests fail.

## Implementation changes

- Kept the FastAPI application in `practice1/app/main.py`.
- Added `practice1/services/image_processing.py` for image decoding, resizing, and chroma subsampling.
- Added `practice1/services/mini_jpeg.py` for the educational DCT/quantization/RLE mini-JPEG pipeline.
- Exposed RGB conversion through the existing `ColorTranslator` service.
- Added API tests for JSON, image uploads, resize dimensions, all three chroma modes, mini-JPEG metrics, and invalid uploads.
- Added `Pillow` and `python-multipart` to `practice1/requirements.txt`.

## Manual changes

- Verified and installed the project dependencies locally.
- Captured `/docs` screenshots for `/color/rgb-to-yuv`, `/image/resize`, `/image/chroma`, and `/jpeg/encode`.
- Saved the screenshots in `practice1/screenshots/` and linked them in `practice1/README.md`.
- Kept the S1 classes and original compatibility tests separate from the new Exercise 4 API code.
- The existing `ex4_color.png.png` filename retains a duplicate `.png` extension; it can be renamed to `ex4_color.png` and the README link updated in a future cleanup.
