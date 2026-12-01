"""A compact educational JPEG-like DCT/quantization encoder."""

from __future__ import annotations

from dataclasses import dataclass
import struct
import zlib

import numpy as np

from .color import ColorTranslator
from .jpeg import JPEGCompressor, MiniJPEGImage


@dataclass(frozen=True)
class MiniJPEGResult:
    """Encoded-stream size and reconstruction quality for a mini-JPEG image."""

    size_bytes: int
    psnr_db: float


class MiniJPEGEncoder:
    """Encode RGB images using 8x8 DCT, quantization, zigzag, and run-length coding.

    This is an educational mini-JPEG stream, not a standards-compliant JPEG file.
    The stream includes image dimensions and quality followed by zlib-compressed
    signed-value/run-length pairs. Quantization tables are derived from quality.
    """

    def __init__(self) -> None:
        self.compressor = JPEGCompressor()
        self.image_metrics = MiniJPEGImage()
        self.color = ColorTranslator()

    def encode(self, image: np.ndarray, quality: int = 50) -> MiniJPEGResult:
        """Encode an RGB uint8 array and compute PSNR against its reconstruction."""
        source = np.asarray(image, dtype=np.uint8)
        if source.ndim != 3 or source.shape[2] != 3 or not source.size:
            raise ValueError("mini-JPEG input must be a non-empty RGB image")
        height, width, _ = source.shape
        if width > 4096 or height > 4096:
            raise ValueError("image dimensions cannot exceed 4096 pixels")
        table = self.compressor.get_quantization_table(quality)
        reconstructed = np.empty_like(source)
        payload = bytearray(struct.pack("!HHB", width, height, quality))

        for channel in range(3):
            plane = source[:, :, channel].astype(float) - 128.0
            padded_height = ((height + 7) // 8) * 8
            padded_width = ((width + 7) // 8) * 8
            padded = np.pad(plane, ((0, padded_height - height), (0, padded_width - width)), mode="edge")
            restored = np.zeros_like(padded)
            for row in range(0, padded_height, 8):
                for column in range(0, padded_width, 8):
                    block = padded[row : row + 8, column : column + 8]
                    coefficients = np.rint(self.compressor.apply_dct(block) / table).astype(np.int32)
                    quantized_order = self.color.zigzag(coefficients.tolist())
                    runs = self.compressor.rle_encode(quantized_order)
                    payload.extend(struct.pack("!H", len(runs)))
                    for value, run_length in runs:
                        payload.extend(struct.pack("!hH", value, run_length))
                    dequantized = coefficients * table
                    restored[row : row + 8, column : column + 8] = self.compressor.apply_idct(dequantized)
            reconstructed[:, :, channel] = np.clip(
                np.rint(restored[:height, :width] + 128.0), 0, 255
            ).astype(np.uint8)

        compressed_stream = zlib.compress(bytes(payload), level=9)
        psnr = self.image_metrics.calculate_psnr(source, reconstructed)
        return MiniJPEGResult(size_bytes=len(compressed_stream), psnr_db=psnr)
