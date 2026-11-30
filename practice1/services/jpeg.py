"""JPEG DCT, quantization, RLE, and image-quality helpers for S1."""

from __future__ import annotations

import math
from typing import Iterable

import numpy as np
from scipy.fftpack import dct, idct


_LUMA_QUANTIZATION_TABLE = np.array(
    [
        [16, 11, 10, 16, 24, 40, 51, 61],
        [12, 12, 14, 19, 26, 58, 60, 55],
        [14, 13, 16, 24, 40, 57, 69, 56],
        [14, 17, 22, 29, 51, 87, 80, 62],
        [18, 22, 37, 56, 68, 109, 103, 77],
        [24, 35, 55, 64, 81, 104, 113, 92],
        [49, 64, 78, 87, 103, 121, 120, 101],
        [72, 92, 95, 98, 112, 100, 103, 99],
    ],
    dtype=np.int32,
)


class JPEGCompressor:
    """Core 8x8 DCT/IDCT, quantization-table, and run-length operations."""

    def apply_dct(self, block: np.ndarray) -> np.ndarray:
        """Apply an orthonormal 2-D DCT to an 8x8 block."""
        values = np.asarray(block, dtype=float)
        if values.shape != (8, 8):
            raise ValueError("DCT input must have shape (8, 8)")
        return dct(dct(values.T, norm="ortho").T, norm="ortho")

    def apply_idct(self, block: np.ndarray) -> np.ndarray:
        """Apply the inverse orthonormal 2-D DCT to an 8x8 block."""
        values = np.asarray(block, dtype=float)
        if values.shape != (8, 8):
            raise ValueError("IDCT input must have shape (8, 8)")
        return idct(idct(values.T, norm="ortho").T, norm="ortho")

    def get_quantization_table(self, quality: int = 50) -> np.ndarray:
        """Return a JPEG luminance quantization table scaled for quality 1–100."""
        if not 1 <= quality <= 100:
            raise ValueError("quality must be between 1 and 100")
        scale = 5000 / quality if quality < 50 else 200 - 2 * quality
        table = np.floor((_LUMA_QUANTIZATION_TABLE * scale + 50) / 100)
        return np.clip(table, 1, 255).astype(np.int32)

    @staticmethod
    def rle_encode(data: Iterable[int]) -> list[list[int]]:
        """Encode consecutive equal values as [value, run_length] pairs."""
        values = list(data)
        if not values:
            return []
        encoded: list[list[int]] = []
        current = values[0]
        count = 1
        for value in values[1:]:
            if value == current:
                count += 1
            else:
                encoded.append([int(current), count])
                current, count = value, 1
        encoded.append([int(current), count])
        return encoded

    @staticmethod
    def rle_decode(encoded: Iterable[Iterable[int]]) -> list[int]:
        """Expand [value, run_length] pairs back into the original sequence."""
        decoded: list[int] = []
        for pair in encoded:
            value, count = pair
            if count < 0:
                raise ValueError("run length cannot be negative")
            decoded.extend([int(value)] * int(count))
        return decoded


class MiniJPEGImage:
    """Image-quality metrics used to evaluate the S1 mini-JPEG pipeline."""

    @staticmethod
    def calculate_psnr(original: np.ndarray, reconstructed: np.ndarray) -> float:
        """Calculate PSNR, using 100 dB for identical images as in the S1 tests."""
        original_array = np.asarray(original, dtype=float)
        reconstructed_array = np.asarray(reconstructed, dtype=float)
        if original_array.shape != reconstructed_array.shape:
            raise ValueError("images must have the same shape")
        mse = float(np.mean((original_array - reconstructed_array) ** 2))
        if mse == 0:
            return 100.0
        peak = float(np.max(original_array))
        if peak <= 0:
            peak = 255.0
        return 20.0 * math.log10(peak / math.sqrt(mse))
