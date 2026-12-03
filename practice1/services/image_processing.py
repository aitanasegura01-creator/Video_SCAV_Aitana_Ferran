"""Image decoding, resizing, and chroma-subsampling helpers."""

from __future__ import annotations

from io import BytesIO
from typing import Literal

import numpy as np
from PIL import Image, UnidentifiedImageError


class ImageProcessingError(ValueError):
    """Raised when uploaded bytes are not a supported, valid image."""


# Bound decoded memory use as well as compressed upload size. 4096x4096 RGB
# pixels are ~48 MiB before temporary processing buffers.
MAX_IMAGE_PIXELS = 16_777_216


def load_image(content: bytes) -> np.ndarray:
    """Validate PNG/JPEG bytes and decode them into an RGB array."""
    limit_message = (
        f"Image dimensions exceed the {MAX_IMAGE_PIXELS:,}-pixel limit"
    )
    try:
        with Image.open(BytesIO(content)) as image:
            if image.format not in {"PNG", "JPEG"}:
                raise ImageProcessingError(
                    "Only PNG and JPEG images are supported"
                )
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise ImageProcessingError(limit_message)
            image.load()
            return np.asarray(image.convert("RGB"), dtype=np.uint8)
    except ImageProcessingError:
        raise
    except Image.DecompressionBombError as exc:
        # Pillow raises this inside open() for extremely large headers.
        raise ImageProcessingError(limit_message) from exc
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise ImageProcessingError(
            "Upload must contain a valid PNG or JPEG image"
        ) from exc


def resize_image(image: np.ndarray, width: int, height: int) -> np.ndarray:
    """Resize an RGB array with the Lanczos filter."""
    if width < 1 or height < 1:
        raise ValueError("width and height must be positive")
    resized = Image.fromarray(
        np.asarray(image, dtype=np.uint8), mode="RGB"
    ).resize((width, height), Image.Resampling.LANCZOS)
    return np.asarray(resized, dtype=np.uint8)


def subsample_chroma(
    image: np.ndarray, mode: Literal["4:4:4", "4:2:2", "4:2:0"]
) -> np.ndarray:
    """Downsample the Cb/Cr planes as requested and rebuild RGB."""
    if mode not in {"4:4:4", "4:2:2", "4:2:0"}:
        raise ValueError("subsampling must be 4:4:4, 4:2:2, or 4:2:0")
    source = Image.fromarray(np.asarray(image, dtype=np.uint8), mode="RGB")
    y, cb, cr = source.convert("YCbCr").split()
    width, height = source.size
    if mode == "4:4:4":
        return np.asarray(source, dtype=np.uint8)

    horizontal_factor = 2
    vertical_factor = 2 if mode == "4:2:0" else 1
    chroma_size = (
        max(1, (width + horizontal_factor - 1) // horizontal_factor),
        max(1, (height + vertical_factor - 1) // vertical_factor),
    )
    resample = Image.Resampling.BOX
    cb = cb.resize(chroma_size, resample).resize(
        (width, height), Image.Resampling.BILINEAR
    )
    cr = cr.resize(chroma_size, resample).resize(
        (width, height), Image.Resampling.BILINEAR
    )
    return np.asarray(
        Image.merge("YCbCr", (y, cb, cr)).convert("RGB"), dtype=np.uint8
    )
