"""Image decoding, resizing, and chroma-subsampling helpers."""

from __future__ import annotations

from io import BytesIO
from typing import Literal

import numpy as np
from PIL import Image, UnidentifiedImageError


class ImageProcessingError(ValueError):
    """Raised when uploaded bytes are not a supported, valid image."""


def load_image(content: bytes) -> np.ndarray:
    """Decode PNG/JPEG bytes and return an RGB uint8 array."""
    try:
        with Image.open(BytesIO(content)) as image:
            if image.format not in {"PNG", "JPEG"}:
                raise ImageProcessingError("Only PNG and JPEG images are supported")
            image.load()
            return np.asarray(image.convert("RGB"), dtype=np.uint8)
    except (UnidentifiedImageError, OSError) as exc:
        raise ImageProcessingError("Upload must contain a valid PNG or JPEG image") from exc


def resize_image(image: np.ndarray, width: int, height: int) -> np.ndarray:
    """Resize an RGB image with Lanczos filtering."""
    if width < 1 or height < 1:
        raise ValueError("width and height must be positive")
    resized = Image.fromarray(np.asarray(image, dtype=np.uint8), mode="RGB").resize(
        (width, height), Image.Resampling.LANCZOS
    )
    return np.asarray(resized, dtype=np.uint8)


def subsample_chroma(
    image: np.ndarray, mode: Literal["4:4:4", "4:2:2", "4:2:0"]
) -> np.ndarray:
    """Subsample and restore YCbCr chroma channels using the requested sampling mode."""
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
    cb = cb.resize(chroma_size, resample).resize((width, height), Image.Resampling.BILINEAR)
    cr = cr.resize(chroma_size, resample).resize((width, height), Image.Resampling.BILINEAR)
    return np.asarray(Image.merge("YCbCr", (y, cb, cr)).convert("RGB"), dtype=np.uint8)
