import pytest
import numpy as np
from scipy.fftpack import dct
from first_seminar import (
    ColorTranslator,
    DWTProcessor,
    JPEGCompressor,
    MiniJPEGImage
)

# --- FIXTURES ---
@pytest.fixture
def ct():
    return ColorTranslator()

@pytest.fixture
def compressor():
    return JPEGCompressor()

@pytest.fixture
def mini_jpeg():
    return MiniJPEGImage()

@pytest.fixture
def dwt():
    return DWTProcessor(wavelet="haar")

@pytest.fixture
def sample_image():
    # 16x16 smooth grayscale gradient in [0, 255]
    x = np.linspace(0, 255, 16, dtype=np.uint8)
    return np.tile(x, (16, 1))

# --- TESTS EXERCISE 2: ColorTranslator ---
def test_rgb_yuv_roundtrip(ct):
    rgb = (12, 200, 89)
    y, u, v = ct.rgb_to_yuv(*rgb)
    r_out, g_out, b_out = ct.yuv_to_rgb(y, u, v)
    # Using approx as suggested by AI to handle floating point
    assert np.allclose((r_out, g_out, b_out), rgb, atol=1e-2)

# --- TESTS EXERCISE 5 & 6: Zigzag & DCT ---
def test_zigzag_logic(ct):
    matrix = [[1]*8 for _ in range(8)]
    matrix[0][0] = 10
    result = ct.zigzag(matrix)
    assert len(result) == 64
    assert result[0] == 10

def test_quantization_table_scaling(compressor):
    q_high = compressor.get_quantization_table(90)
    q_low = compressor.get_quantization_table(10)
    # Lower quality (10) means higher quantization values
    assert q_high[0][0] < q_low[0][0]

def test_dct_idct_roundtrip(compressor):
    block = np.random.rand(8, 8) * 255
    dct_block = compressor.apply_dct(block)
    reconstructed = compressor.apply_idct(dct_block)
    assert np.allclose(reconstructed, block, atol=1e-10)

# --- TESTS EXERCISE 7: RLE ---
def test_rle_encode_decode(compressor):
    data = [12, 12, 15, 0, 0, 0, 0, 3, 3, 1]
    encoded = compressor.rle_encode(data)
    assert encoded == [[12, 2], [15, 1], [0, 4], [3, 2], [1, 1]]
    assert compressor.rle_decode(encoded) == data

# --- TESTS EXERCISE 8: MiniJPEGImage ---
def test_psnr_calculation(mini_jpeg, sample_image):
    assert mini_jpeg.calculate_psnr(sample_image, sample_image) == 100.0

# --- TESTS EXERCISE 9: DWT ---
def test_dwt_subbands_shape(dwt, sample_image):
    LL, LH, HL, HH = dwt.encode(sample_image)
    assert LL.shape == (8, 8)
    assert LH.shape == (8, 8)

def test_dwt_reconstruction(dwt, sample_image):
    LL, LH, HL, HH = dwt.encode(sample_image)
    reconstructed = dwt.decode(LL, LH, HL, HH)
    assert np.allclose(reconstructed, sample_image, atol=1e-10)
