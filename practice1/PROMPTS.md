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
