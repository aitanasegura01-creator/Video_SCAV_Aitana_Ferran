"""Practice 1 API application and image-processing endpoints."""

from __future__ import annotations

from io import BytesIO
from typing import Annotated, Literal

import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from services.color import ColorTranslator
from services.image_processing import ImageProcessingError, load_image, resize_image, subsample_chroma
from services.mini_jpeg import MiniJPEGEncoder

app = FastAPI(
    title="Practice 1 API",
    description="S1 image-processing services exposed as four interactive endpoints.",
    version="1.1.0",
)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
color_translator = ColorTranslator()
mini_jpeg_encoder = MiniJPEGEncoder()


class RGBRequest(BaseModel):
    """RGB channel values on the standard 0–255 scale."""

    r: float = Field(ge=0, le=255, examples=[12])
    g: float = Field(ge=0, le=255, examples=[200])
    b: float = Field(ge=0, le=255, examples=[89])


class YUVResponse(BaseModel):
    y: float
    u: float
    v: float


async def _read_image(upload: UploadFile) -> np.ndarray:
    """Read and validate a bounded image upload as an RGB array."""
    content = await upload.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image upload exceeds the 10 MiB limit")
    try:
        return load_image(content)
    except ImageProcessingError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        await upload.close()


@app.get("/health")
def health_check() -> dict[str, str]:
    """Report that the API process is ready to receive requests."""
    return {"status": "ok"}


@app.post("/color/rgb-to-yuv", response_model=YUVResponse, summary="Convert RGB values to YUV")
def rgb_to_yuv(payload: RGBRequest) -> YUVResponse:
    """Convert one RGB triplet using the S1 BT.601 approximation."""
    y, u, v = color_translator.rgb_to_yuv(payload.r, payload.g, payload.b)
    return YUVResponse(y=y, u=u, v=v)


@app.post("/image/resize", response_class=Response, summary="Resize an uploaded image")
async def image_resize(
    file: Annotated[UploadFile, File(description="Image to resize (PNG or JPEG)")],
    width: Annotated[int, Form(ge=1, le=4096, description="Output width in pixels")],
    height: Annotated[int, Form(ge=1, le=4096, description="Output height in pixels")],
) -> Response:
    """Resize an image to the requested dimensions and return it as PNG."""
    image = await _read_image(file)
    output = resize_image(image, width, height)
    buffer = BytesIO()
    from PIL import Image

    Image.fromarray(output, mode="RGB").save(buffer, format="PNG")
    return Response(content=buffer.getvalue(), media_type="image/png")


@app.post("/image/chroma", response_class=Response, summary="Apply YCbCr chroma subsampling")
async def image_chroma(
    file: Annotated[UploadFile, File(description="Image to process (PNG or JPEG)")],
    subsampling: Annotated[
        Literal["4:4:4", "4:2:2", "4:2:0"],
        Form(description="Chroma sampling mode"),
    ],
) -> Response:
    """Apply the selected chroma subsampling and return a PNG image."""
    image = await _read_image(file)
    output = subsample_chroma(image, subsampling)
    buffer = BytesIO()
    from PIL import Image

    Image.fromarray(output, mode="RGB").save(buffer, format="PNG")
    return Response(content=buffer.getvalue(), media_type="image/png")


@app.post("/jpeg/encode", summary="Encode with the S1 mini-JPEG pipeline")
async def jpeg_encode(
    file: Annotated[UploadFile, File(description="Image to encode (PNG or JPEG)")],
    quality: Annotated[int, Query(ge=1, le=100, description="Quantization quality (1–100)")] = 50,
) -> dict[str, float | int | str]:
    """Return mini-JPEG stream size and reconstructed-image PSNR."""
    image = await _read_image(file)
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
