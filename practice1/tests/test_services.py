"""Unit tests for image, DWT, JPEG, and FFmpeg-client service edge cases."""

from email.message import Message
from io import BytesIO
import json
from pathlib import Path
import sys
import urllib.error

import numpy as np
import pytest
from PIL import Image

PRACTICE1_ROOT = Path(__file__).resolve().parents[1]
if str(PRACTICE1_ROOT) not in sys.path:
    sys.path.insert(0, str(PRACTICE1_ROOT))

from services.dwt import DWTProcessor
from services.ffmpeg_client import FFmpegServiceError, resize_with_ffmpeg
from services.image_processing import ImageProcessingError, load_image, resize_image, subsample_chroma
from services.jpeg import JPEGCompressor, MiniJPEGImage
from services.mini_jpeg import MiniJPEGEncoder


def _png_bytes() -> bytes:
    stream = BytesIO()
    Image.new("RGB", (8, 8), (30, 80, 120)).save(stream, format="PNG")
    return stream.getvalue()


def test_load_image_rejects_invalid_and_unsupported_bytes() -> None:
    with pytest.raises(ImageProcessingError):
        load_image(b"not an image")
    unsupported = BytesIO()
    Image.new("RGB", (2, 2)).save(unsupported, format="BMP")
    with pytest.raises(ImageProcessingError):
        load_image(unsupported.getvalue())


def test_resize_image_rejects_zero_dimensions() -> None:
    with pytest.raises(ValueError, match="positive"):
        resize_image(np.zeros((2, 2, 3), dtype=np.uint8), 0, 2)


def test_subsample_chroma_rejects_unknown_mode() -> None:
    with pytest.raises(ValueError, match="subsampling"):
        subsample_chroma(np.zeros((4, 4, 3), dtype=np.uint8), "4:1:1")  # type: ignore[arg-type]


def test_dwt_rejects_non_grayscale_input() -> None:
    with pytest.raises(ValueError, match="two-dimensional"):
        DWTProcessor().encode(np.zeros((4, 4, 3)))


def test_jpeg_compressor_validates_block_quality_and_rle() -> None:
    compressor = JPEGCompressor()
    with pytest.raises(ValueError, match="shape"):
        compressor.apply_dct(np.zeros((4, 4)))
    with pytest.raises(ValueError, match="quality"):
        compressor.get_quantization_table(0)
    with pytest.raises(ValueError, match="negative"):
        compressor.rle_decode([[1, -1]])


def test_psnr_rejects_different_shapes() -> None:
    with pytest.raises(ValueError, match="same shape"):
        MiniJPEGImage.calculate_psnr(np.zeros((2, 2)), np.zeros((3, 3)))


def test_mini_jpeg_rejects_invalid_input_and_quality() -> None:
    encoder = MiniJPEGEncoder()
    with pytest.raises(ValueError, match="RGB image"):
        encoder.encode(np.zeros((4, 4), dtype=np.uint8))
    with pytest.raises(ValueError, match="quality"):
        encoder.encode(np.zeros((8, 8, 3), dtype=np.uint8), quality=0)
    with pytest.raises(ValueError, match="4096"):
        encoder.encode(np.zeros((1, 4097, 3), dtype=np.uint8))


def test_ffmpeg_client_writes_shared_file_calls_service_and_cleans_up(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import services.ffmpeg_client as client_module

    monkeypatch.setenv("PRACTICE1_SHARED_DIR", str(tmp_path))
    requests: list[object] = []

    class FakeResponse:
        headers = Message()
        headers["Content-Type"] = "image/png"

        def __enter__(self) -> "FakeResponse":
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def read(self) -> bytes:
            return b"png-output"

    def fake_urlopen(request: object, timeout: int) -> FakeResponse:
        requests.append(request)
        assert timeout == 90
        return FakeResponse()

    monkeypatch.setattr(client_module.urllib.request, "urlopen", fake_urlopen)
    assert resize_with_ffmpeg(_png_bytes(), 12, 9) == b"png-output"
    request = requests[0]
    payload = json.loads(request.data)  # type: ignore[attr-defined]
    assert (tmp_path / payload["input"]).exists() is False
    assert (tmp_path / payload["output"]).exists() is False
    assert payload["width"] == 12
    assert payload["height"] == 9


def test_ffmpeg_client_converts_http_errors_to_service_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import services.ffmpeg_client as client_module

    monkeypatch.setenv("PRACTICE1_SHARED_DIR", str(tmp_path))

    def failed_urlopen(*args: object, **kwargs: object) -> None:
        raise urllib.error.HTTPError("http://ffmpeg/resize", 422, "bad", {}, BytesIO(b"invalid input"))

    monkeypatch.setattr(client_module.urllib.request, "urlopen", failed_urlopen)
    with pytest.raises(FFmpegServiceError, match="422"):
        resize_with_ffmpeg(_png_bytes(), 12, 9)
    assert list(tmp_path.iterdir()) == []


def test_ffmpeg_client_rejects_unexpected_content_type(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import services.ffmpeg_client as client_module

    monkeypatch.setenv("PRACTICE1_SHARED_DIR", str(tmp_path))

    class TextResponse:
        headers = Message()
        headers["Content-Type"] = "text/plain"

        def __enter__(self) -> "TextResponse":
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def read(self) -> bytes:
            return b"error"

    monkeypatch.setattr(client_module.urllib.request, "urlopen", lambda *a, **k: TextResponse())
    with pytest.raises(FFmpegServiceError, match="content type"):
        resize_with_ffmpeg(_png_bytes(), 12, 9)
