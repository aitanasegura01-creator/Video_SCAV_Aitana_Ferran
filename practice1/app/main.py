"""Practice 1 API application and image-processing endpoints."""

from __future__ import annotations

from contextlib import contextmanager
from io import BytesIO
from threading import BoundedSemaphore
from typing import Annotated, Iterator, Literal

import numpy as np
from fastapi import (
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
)
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from PIL import Image

from services.codec_battle import compare_codecs
from services.color import ColorTranslator
from services.ffmpeg_client import FFmpegServiceError, resize_with_ffmpeg
from services.image_processing import (
    ImageProcessingError,
    load_image,
    resize_image,
    subsample_chroma,
)
from services.mini_jpeg import MiniJPEGEncoder

app = FastAPI(
    title="Practice 1 API",
    description="S1 image-processing services as interactive endpoints.",
    version="1.3.0",
)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
# Room for the multipart boundaries and the other form fields.
MAX_REQUEST_BYTES = MAX_UPLOAD_BYTES + 64 * 1024
# A rejected body is read and discarded up to this size, so clients that are
# still sending can receive the 413 instead of a broken connection.
MAX_DRAIN_BYTES = 50 * 1024 * 1024
# The mini-JPEG loops over 8x8 blocks in Python, so its input is smaller.
MAX_MINI_JPEG_PIXELS = 4_194_304
# Number of image jobs processed at once; extra requests get a 503.
MAX_PARALLEL_JOBS = 4
job_slots = BoundedSemaphore(MAX_PARALLEL_JOBS)
color_translator = ColorTranslator()
mini_jpeg_encoder = MiniJPEGEncoder()


class RGBRequest(BaseModel):
    """RGB input color, each channel in 0-255."""

    r: float = Field(ge=0, le=255, examples=[12])
    g: float = Field(ge=0, le=255, examples=[200])
    b: float = Field(ge=0, le=255, examples=[89])


class YUVResponse(BaseModel):
    """YUV output color."""

    y: float
    u: float
    v: float


@app.middleware("http")
async def limit_request_size(request: Request, call_next):
    """Reject oversized bodies before the multipart parser stores them."""
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > MAX_REQUEST_BYTES:
        received = 0
        async for part in request.stream():
            received += len(part)  # discarded, never stored
            if received > MAX_DRAIN_BYTES:
                break
        return JSONResponse(
            status_code=413,
            content={"detail": "Request exceeds the 10 MiB upload limit"},
        )
    return await call_next(request)


@contextmanager
def _job_slot() -> Iterator[None]:
    """Reserve one of the image-processing slots, or answer 503."""
    if not job_slots.acquire(blocking=False):
        raise HTTPException(
            status_code=503,
            detail="Server busy, retry later",
            headers={"Retry-After": "2"},
        )
    try:
        yield
    finally:
        job_slots.release()


def _read_image(upload: UploadFile) -> np.ndarray:
    """Read a bounded upload and decode it into an RGB array."""
    content = upload.file.read(MAX_UPLOAD_BYTES + 1)
    upload.file.close()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413, detail="Image upload exceeds the 10 MiB limit"
        )
    try:
        return load_image(content)
    except ImageProcessingError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _png_response(image: np.ndarray) -> Response:
    """Serialize an RGB array as a PNG response."""
    buffer = BytesIO()
    Image.fromarray(image, mode="RGB").save(buffer, format="PNG")
    return Response(content=buffer.getvalue(), media_type="image/png")


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Report that the API is running (never waits for image jobs)."""
    return {"status": "ok"}


@app.post(
    "/color/rgb-to-yuv",
    response_model=YUVResponse,
    summary="Convert RGB values to YUV",
)
def rgb_to_yuv(payload: RGBRequest) -> YUVResponse:
    """Convert one RGB color to YUV (BT.601)."""
    y, u, v = color_translator.rgb_to_yuv(payload.r, payload.g, payload.b)
    return YUVResponse(y=y, u=u, v=v)


@app.post(
    "/image/resize",
    response_class=Response,
    summary="Resize an uploaded image",
)
def image_resize(
    file: Annotated[
        UploadFile, File(description="Image to resize (PNG or JPEG)")
    ],
    width: Annotated[
        int, Form(ge=1, le=4096, description="Output width in pixels")
    ],
    height: Annotated[
        int, Form(ge=1, le=4096, description="Output height in pixels")
    ],
) -> Response:
    """Resize the uploaded image and return it as PNG."""
    with _job_slot():
        image = _read_image(file)
        return _png_response(resize_image(image, width, height))


@app.post(
    "/image/chroma",
    response_class=Response,
    summary="Apply YCbCr chroma subsampling",
)
def image_chroma(
    file: Annotated[
        UploadFile, File(description="Image to process (PNG or JPEG)")
    ],
    subsampling: Annotated[
        Literal["4:4:4", "4:2:2", "4:2:0"],
        Form(description="Chroma sampling mode"),
    ],
) -> Response:
    """Apply the selected chroma subsampling and return a PNG."""
    with _job_slot():
        image = _read_image(file)
        return _png_response(subsample_chroma(image, subsampling))


@app.post("/jpeg/encode", summary="Encode with the S1 mini-JPEG pipeline")
def jpeg_encode(
    file: Annotated[
        UploadFile, File(description="Image to encode (PNG or JPEG)")
    ],
    quality: Annotated[
        int, Query(ge=1, le=100, description="Quantization quality (1–100)")
    ] = 50,
) -> dict[str, float | int | str]:
    """Run the mini-JPEG and report its size and PSNR."""
    with _job_slot():
        image = _read_image(file)
        if image.shape[0] * image.shape[1] > MAX_MINI_JPEG_PIXELS:
            raise HTTPException(
                status_code=413,
                detail=(
                    "The mini-JPEG accepts at most "
                    f"{MAX_MINI_JPEG_PIXELS:,} pixels"
                ),
            )
        try:
            result = mini_jpeg_encoder.encode(image, quality=quality)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "format": "mini-jpeg",
        "quality": quality,
        "size_bytes": result.size_bytes,
        "psnr_db": result.psnr_db,
    }


@app.post(
    "/ffmpeg/resize",
    response_class=Response,
    summary="Resize an image in the FFmpeg container",
)
def ffmpeg_resize(
    file: Annotated[
        UploadFile, File(description="PNG or JPEG image to resize with FFmpeg")
    ],
    width: Annotated[
        int, Form(ge=1, le=4096, description="Output width in pixels")
    ],
    height: Annotated[
        int, Form(ge=1, le=4096, description="Output height in pixels")
    ],
) -> Response:
    """Resize an image using the separate FFmpeg container."""
    with _job_slot():
        image = _read_image(file)
        normalized = BytesIO()
        Image.fromarray(image, mode="RGB").save(normalized, format="PNG")
        try:
            resized = resize_with_ffmpeg(normalized.getvalue(), width, height)
        except FFmpegServiceError as exc:
            raise HTTPException(
                status_code=502, detail=f"FFmpeg service failed: {exc}"
            ) from exc
    return Response(content=resized, media_type="image/png")


@app.post(
    "/battle", summary="Compare JPEG and JPEG 2000 at a target file size"
)
def jpeg_jpeg2000_battle(
    file: Annotated[
        UploadFile, File(description="PNG or JPEG image to compare")
    ],
    target_size_bytes: Annotated[
        int,
        Form(
            ge=64,
            le=10 * 1024 * 1024,
            description="Desired encoded size in bytes",
        ),
    ],
) -> dict[str, object]:
    """Compare JPEG and JPEG 2000 (PSNR, SSIM) near a target size."""
    with _job_slot():
        image = _read_image(file)
        try:
            return compare_codecs(image, target_size_bytes)
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
