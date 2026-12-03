"""Haar discrete wavelet transform helpers used by the S1 tests."""

from __future__ import annotations

import numpy as np
import pywt


class DWTProcessor:
    """Single-level 2-D wavelet transform and reconstruction."""

    def __init__(self, wavelet: str = "haar") -> None:
        self.wavelet = wavelet

    def encode(
        self, image: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Return approximation and three detail subbands."""
        array = np.asarray(image, dtype=float)
        if array.ndim != 2:
            raise ValueError(
                "DWT input must be a two-dimensional grayscale image"
            )
        approximation, (horizontal, vertical, diagonal) = pywt.dwt2(
            array, self.wavelet, mode="periodization"
        )
        return approximation, horizontal, vertical, diagonal

    def decode(
        self,
        approximation: np.ndarray,
        horizontal: np.ndarray,
        vertical: np.ndarray,
        diagonal: np.ndarray,
    ) -> np.ndarray:
        """Reconstruct an image from its four wavelet subbands."""
        return pywt.idwt2(
            (approximation, (horizontal, vertical, diagonal)),
            self.wavelet,
            mode="periodization",
        )
