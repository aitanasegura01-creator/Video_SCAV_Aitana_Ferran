"""Compare JPEG and JPEG 2000 encodings at a requested output size."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO

import numpy as np
from PIL import Image, features
from skimage.metrics import structural_similarity


@dataclass(frozen=True)
class CodecResult:
    """Size, quality metrics and encoder setting of one codec."""

    size_bytes: int
    psnr_db: float
    ssim: float
    quality_parameter: int

    def as_dict(self) -> dict[str, int | float]:
        """Return the result as rounded, JSON-ready values."""
        return {
            "size_bytes": self.size_bytes,
            "psnr_db": round(self.psnr_db, 4),
            "ssim": round(self.ssim, 6),
            "quality_parameter": self.quality_parameter,
        }


def _encode_jpeg(image: Image.Image, quality: int) -> bytes:
    """Encode as JPEG without chroma subsampling."""
    stream = BytesIO()
    image.save(
        stream, format="JPEG", quality=quality, optimize=True, subsampling=0
    )
    return stream.getvalue()


def _encode_jpeg2000(image: Image.Image, rate: int) -> bytes:
    """Encode as lossy JPEG 2000 with a compression ratio."""
    stream = BytesIO()
    image.save(
        stream,
        format="JPEG2000",
        quality_mode="rates",
        quality_layers=[rate],
        irreversible=True,
    )
    return stream.getvalue()


def _metrics(
    reference: np.ndarray, encoded_bytes: bytes, fmt: str
) -> tuple[float, float]:
    """Decode the bytes and return (PSNR, SSIM) against the reference."""
    with Image.open(BytesIO(encoded_bytes)) as decoded:
        reconstructed = np.asarray(decoded.convert("RGB"), dtype=np.uint8)
    if reconstructed.shape != reference.shape:
        raise ValueError(
            "codec reconstruction dimensions did not match the input"
        )

    error = reference.astype(np.float64) - reconstructed.astype(np.float64)
    mse = float(np.mean(error * error))
    # Identical images use 100 dB (as in S1): infinity is not valid JSON.
    psnr = 100.0 if mse == 0 else 10.0 * np.log10((255.0 * 255.0) / mse)
    smallest_side = min(reference.shape[:2])
    win_size = min(
        7, smallest_side if smallest_side % 2 else smallest_side - 1
    )
    if win_size < 3:
        raise ValueError(
            "image must be at least 3 pixels wide and high to calculate SSIM"
        )
    ssim = float(
        structural_similarity(
            reference,
            reconstructed,
            channel_axis=2,
            data_range=255,
            win_size=win_size,
        )
    )
    return psnr, ssim


def _best_encoding(
    image: Image.Image,
    reference: np.ndarray,
    target_size: int,
    codec: str,
) -> CodecResult:
    """Binary-search the setting whose size is closest to the target."""
    if codec == "jpeg":
        low, high = 1, 95

        def encode(parameter: int) -> bytes:
            return _encode_jpeg(image, parameter)

        # Higher JPEG quality normally produces a larger file.
        increasing = True
    else:
        low, high = 1, 512

        def encode(parameter: int) -> bytes:
            return _encode_jpeg2000(image, parameter)

        # JPEG 2000 rate is a compression ratio: higher ratios are smaller.
        increasing = False

    best: tuple[int, bytes, int] | None = None
    seen: set[int] = set()

    def consider(parameter: int) -> None:
        nonlocal best
        if parameter in seen:
            return
        seen.add(parameter)
        payload = encode(parameter)
        candidate = (abs(len(payload) - target_size), payload, parameter)
        if best is None or candidate[0] < abs(len(best[1]) - target_size):
            best = candidate

    consider(low)
    consider(high)
    while low <= high:
        middle = (low + high) // 2
        consider(middle)
        current_size = len(encode(middle))
        if current_size == target_size:
            break
        moves_up = current_size < target_size
        if not increasing:
            moves_up = not moves_up
        if moves_up:
            low = middle + 1
        else:
            high = middle - 1

    assert best is not None
    payload, parameter = best[1], best[2]
    psnr, ssim = _metrics(reference, payload, codec)
    return CodecResult(len(payload), psnr, ssim, parameter)


def compare_codecs(
    image_array: np.ndarray, target_size: int
) -> dict[str, object]:
    """Return the JPEG and JPEG 2000 results closest to the target size."""
    if not features.check_codec("jpg_2000"):
        raise RuntimeError(
            "JPEG 2000 support is unavailable in this Pillow build"
        )
    image_array = np.asarray(image_array, dtype=np.uint8)
    if (
        image_array.ndim != 3
        or image_array.shape[2] != 3
        or image_array.size == 0
    ):
        raise ValueError("input must be a non-empty RGB image")
    if min(image_array.shape[:2]) < 3:
        raise ValueError(
            "image must be at least 3 pixels wide and high to calculate SSIM"
        )

    reference = np.ascontiguousarray(image_array)
    image = Image.fromarray(reference, mode="RGB")
    jpeg = _best_encoding(image, reference, target_size, "jpeg")
    jpeg2000 = _best_encoding(image, reference, target_size, "jpeg2000")
    return {
        "target_size_bytes": target_size,
        "jpeg": jpeg.as_dict(),
        "jpeg2000": jpeg2000.as_dict(),
    }
