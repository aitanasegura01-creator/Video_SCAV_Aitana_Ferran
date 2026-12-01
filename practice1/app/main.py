"""Practice 1 API application and image-processing endpoints."""

from __future__ import annotations

from io import BytesIO
from typing import Annotated, Literal

import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from PIL import Image

from services.codec_battle import compare_codecs
from services.color import ColorTranslator
from services.ffmpeg_client import FFmpegServiceError, resize_with_ffmpeg
from services.image_processing import ImageProcessingError, load_image, resize_image, subsample_chroma
from services.mini_jpeg import MiniJPEGEncoder

app = FastAPI(
    title="Practice 1 API",
    description="S1 image-processing services exposed as interactive endpoints.",
    version="1.3.0",
)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
color_translator = ColorTranslator()
mini_jpeg_encoder = MiniJPEGEncoder()


class RGBRequest(BaseModel):
    r: float = Field(ge=0, le=255, examples=[12])
    g: float = Field(ge=0, le=255, examples=[200])
    b: float = Field(ge=0, le=255, examples=[89])


class YUVResponse(BaseModel):
    y: float
    u: float
    v: float


async def _read_image(upload: UploadFile) -> np.ndarray:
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
    return {"status": "ok"}


@app.post("/color/rgb-to-yuv", response_model=YUVResponse, summary="Convert RGB values to YUV")
def rgb_to_yuv(payload: RGBRequest) -> YUVResponse:
    y, u, v = color_translator.rgb_to_yuv(payload.r, payload.g, payload.b)
    return YUVResponse(y=y, u=u, v=v)


@app.post("/image/resize", response_class=Response, summary="Resize an uploaded image")
async def image_resize(
    file: Annotated[UploadFile, File(description="Image to resize (PNG or JPEG)")],
    width: Annotated[int, Form(ge=1, le=4096, description="Output width in pixels")],
    height: Annotated[int, Form(ge=1, le=4096, description="Output height in pixels")],
) -> Response:
    image = await _read_image(file)
    output = resize_image(image, width, height)
    buffer = BytesIO()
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
    image = await _read_image(file)
    output = subsample_chroma(image, subsampling)
    buffer = BytesIO()
    Image.fromarray(output, mode="RGB").save(buffer, format="PNG")
    return Response(content=buffer.getvalue(), media_type="image/png")


@app.post("/jpeg/encode", summary="Encode with the S1 mini-JPEG pipeline")
async def jpeg_encode(
    file: Annotated[UploadFile, File(description="Image to encode (PNG or JPEG)")],
    quality: Annotated[int, Query(ge=1, le=100, description="Quantization quality (1–100)")] = 50,
) -> dict[str, float | int | str]:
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


@app.post("/ffmpeg/resize", response_class=Response, summary="Resize an image in the FFmpeg container")
def ffmpeg_resize(
    file: Annotated[UploadFile, File(description="PNG or JPEG image to resize with FFmpeg")],
    width: Annotated[int, Form(ge=1, le=4096, description="Output width in pixels")],
    height: Annotated[int, Form(ge=1, le=4096, description="Output height in pixels")],
) -> Response:
    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    file.file.close()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image upload exceeds the 10 MiB limit")
    try:
        image = load_image(content)
    except ImageProcessingError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    normalized = BytesIO()
    Image.fromarray(image, mode="RGB").save(normalized, format="PNG")
    try:
        resized_png = resize_with_ffmpeg(normalized.getvalue(), width, height)
    except FFmpegServiceError as exc:
        raise HTTPException(status_code=502, detail=f"FFmpeg service failed: {exc}") from exc
    return Response(content=resized_png, media_type="image/png")


@app.post("/battle", summary="Compare JPEG and JPEG 2000 at a target file size")
async def jpeg_jpeg2000_battle(
    file: Annotated[UploadFile, File(description="PNG or JPEG image to compare")],
    target_size_bytes: Annotated[int, Form(ge=64, le=10 * 1024 * 1024, description="Desired encoded size in bytes")],
) -> dict[str, object]:
    image = await _read_image(file)
    try:
        return compare_codecs(image, target_size_bytes)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
