"""Color conversion and zigzag scanning helpers used in S1."""

from __future__ import annotations

from typing import Sequence


class ColorTranslator:
    """BT.601 RGB/YUV conversion and 8x8 zigzag scan operations."""

    def rgb_to_yuv(
        self, r: float, g: float, b: float
    ) -> tuple[float, float, float]:
        """Convert RGB values (0–255) to YUV with BT.601 coefficients."""
        y = 0.299 * r + 0.587 * g + 0.114 * b
        u = -0.14713 * r - 0.28886 * g + 0.436 * b
        v = 0.615 * r - 0.51499 * g - 0.10001 * b
        return y, u, v

    def yuv_to_rgb(
        self, y: float, u: float, v: float
    ) -> tuple[float, float, float]:
        """Convert YUV back to RGB with the inverse BT.601 approximation."""
        r = y + 1.13983 * v
        g = y - 0.39465 * u - 0.58060 * v
        b = y + 2.03211 * u
        return r, g, b

    @staticmethod
    def zigzag(matrix: Sequence[Sequence[float]]) -> list[float]:
        """Return the elements of a square matrix in JPEG zigzag order."""
        size = len(matrix)
        if size == 0 or any(len(row) != size for row in matrix):
            raise ValueError("zigzag expects a non-empty square matrix")
        result: list[float] = []
        for diagonal in range(2 * size - 1):
            low = max(0, diagonal - size + 1)
            high = min(diagonal, size - 1)
            coordinates = (
                [(row, diagonal - row) for row in range(low, high + 1)]
                if diagonal % 2 == 1
                else [
                    (row, diagonal - row) for row in range(high, low - 1, -1)
                ]
            )
            result.extend(matrix[row][column] for row, column in coordinates)
        return result
