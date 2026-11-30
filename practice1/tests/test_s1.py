"""Regression tests for the S1 image-processing service classes."""

from pathlib import Path
import sys

import numpy as np
import pytest

# Add practice1/ so these tests work both from the repository root and from
# inside practice1/ (as the exercise instructions require).
PRACTICE1_ROOT = Path(__file__).resolve().parents[1]
if str(PRACTICE1_ROOT) not in sys.path:
    sys.path.insert(0, str(PRACTICE1_ROOT))

from services import ColorTranslator, DWTProcessor, JPEGCompressor, MiniJPEGImage


@pytest.fixture
def ct() -> ColorTranslator:
    return ColorTranslator()


@pytest.fixture
def compressor() -> JPEGCompressor:
    return JPEGCompressor()


@pytest.fixture
def mini_jpeg() -> MiniJPEGImage:
    return MiniJPEGImage()


@pytest.fixture
def dwt() -> DWTProcessor:
    return DWTProcessor(wavelet="haar")


@pytest.fixture
def sample_image() -> np.ndarray:
    x = np.linspace(0, 255, 16, dtype=np.uint8)
    return np.tile(x, (16, 1))


def test_rgb_yuv_roundtrip(ct: ColorTranslator) -> None:
    rgb = (12, 200, 89)
    yuv = ct.rgb_to_yuv(*rgb)
    assert np.allclose(ct.yuv_to_rgb(*yuv), rgb, atol=1e-2)


def test_zigzag_logic(ct: ColorTranslator) -> None:
    matrix = [[1] * 8 for _ in range(8)]
    matrix[0][0] = 10
    result = ct.zigzag(matrix)
    assert len(result) == 64
    assert result[0] == 10


def test_quantization_table_scaling(compressor: JPEGCompressor) -> None:
    assert compressor.get_quantization_table(90)[0, 0] < compressor.get_quantization_table(10)[0, 0]


def test_dct_idct_roundtrip(compressor: JPEGCompressor) -> None:
    block = np.arange(64, dtype=float).reshape(8, 8)
    reconstructed = compressor.apply_idct(compressor.apply_dct(block))
    assert np.allclose(reconstructed, block, atol=1e-10)


def test_rle_encode_decode(compressor: JPEGCompressor) -> None:
    data = [12, 12, 15, 0, 0, 0, 0, 3, 3, 1]
    encoded = compressor.rle_encode(data)
    assert encoded == [[12, 2], [15, 1], [0, 4], [3, 2], [1, 1]]
    assert compressor.rle_decode(encoded) == data


def test_psnr_calculation(mini_jpeg: MiniJPEGImage, sample_image: np.ndarray) -> None:
    assert mini_jpeg.calculate_psnr(sample_image, sample_image) == 100.0


def test_dwt_subbands_shape(dwt: DWTProcessor, sample_image: np.ndarray) -> None:
    approximation, horizontal, vertical, diagonal = dwt.encode(sample_image)
    assert approximation.shape == (8, 8)
    assert horizontal.shape == (8, 8)


def test_dwt_reconstruction(dwt: DWTProcessor, sample_image: np.ndarray) -> None:
    bands = dwt.encode(sample_image)
    assert np.allclose(dwt.decode(*bands), sample_image, atol=1e-10)
