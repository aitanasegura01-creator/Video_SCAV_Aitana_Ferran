"""Tests for the Practice 1 API."""

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import struct
from threading import BoundedSemaphore
import zlib

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image, features

from app.main import MAX_UPLOAD_BYTES, app
from services.image_processing import ImageProcessingError, load_image

client = TestClient(app)


def _png_upload(width: int = 20, height: int = 16) -> tuple[str, bytes, str]:
    pixels = np.zeros((height, width, 3), dtype=np.uint8)
    pixels[:, : width // 2] = (240, 30, 20)
    pixels[:, width // 2 :] = (10, 50, 230)
    buffer = BytesIO()
    Image.fromarray(pixels, mode="RGB").save(buffer, format="PNG")
    return "sample.png", buffer.getvalue(), "image/png"


def _oversized_png_header(width: int, height: int) -> bytes:
    """A tiny PNG that declares large dimensions, to test the size guard."""
    payload = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    chunk_type = b"IHDR"
    chunk = struct.pack(">I", len(payload)) + chunk_type + payload
    chunk += struct.pack(">I", zlib.crc32(chunk_type + payload) & 0xFFFFFFFF)
    # Pillow needs an IDAT chunk to recognise the file as a PNG.
    data = zlib.compress(b"\0" * 16)
    idat = struct.pack(">I", len(data)) + b"IDAT" + data
    idat += struct.pack(">I", zlib.crc32(b"IDAT" + data) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + chunk + idat


def test_health_returns_ok_status() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_rgb_to_yuv_returns_json() -> None:
    response = client.post(
        "/color/rgb-to-yuv", json={"r": 12, "g": 200, "b": 89}
    )
    assert response.status_code == 200
    assert set(response.json()) == {"y", "u", "v"}
    assert response.json()["y"] == pytest.approx(131.134)


def test_rgb_to_yuv_rejects_out_of_range_input() -> None:
    response = client.post(
        "/color/rgb-to-yuv", json={"r": 300, "g": 200, "b": 89}
    )
    assert response.status_code == 422


def test_resize_returns_requested_png_dimensions() -> None:
    response = client.post(
        "/image/resize",
        data={"width": "10", "height": "8"},
        files={"file": _png_upload()},
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    with Image.open(BytesIO(response.content)) as result:
        assert result.size == (10, 8)


def test_resize_rejects_invalid_dimensions() -> None:
    response = client.post(
        "/image/resize",
        data={"width": "0", "height": "8"},
        files={"file": _png_upload()},
    )
    assert response.status_code == 422


@pytest.mark.parametrize("mode", ["4:4:4", "4:2:2", "4:2:0"])
def test_chroma_returns_png(mode: str) -> None:
    response = client.post(
        "/image/chroma",
        data={"subsampling": mode},
        files={"file": _png_upload()},
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    with Image.open(BytesIO(response.content)) as result:
        assert result.size == (20, 16)


def test_chroma_rejects_unknown_mode() -> None:
    response = client.post(
        "/image/chroma",
        data={"subsampling": "4:1:1"},
        files={"file": _png_upload()},
    )
    assert response.status_code == 422


def test_jpeg_encode_returns_size_and_psnr() -> None:
    response = client.post(
        "/jpeg/encode?quality=50", files={"file": _png_upload()}
    )
    assert response.status_code == 200
    result = response.json()
    assert result["format"] == "mini-jpeg"
    assert result["quality"] == 50
    assert result["size_bytes"] > 0
    assert result["psnr_db"] > 0


def test_jpeg_encode_rejects_invalid_quality() -> None:
    response = client.post(
        "/jpeg/encode?quality=101", files={"file": _png_upload()}
    )
    assert response.status_code == 422


def test_invalid_image_is_rejected_by_resize() -> None:
    response = client.post(
        "/image/resize",
        data={"width": "10", "height": "8"},
        files={"file": ("bad.png", b"not an image", "image/png")},
    )
    assert response.status_code == 400


def test_upload_over_10_mib_is_rejected() -> None:
    data = b"x" * (MAX_UPLOAD_BYTES + 1)
    response = client.post(
        "/image/resize",
        data={"width": "10", "height": "8"},
        files={"file": ("large.png", data, "image/png")},
    )
    assert response.status_code == 413


@pytest.mark.parametrize("side", [4097, 20000])
def test_image_with_excessive_pixel_dimensions_is_rejected_before_decode(
    side: int,
) -> None:
    with pytest.raises(ImageProcessingError, match="pixel limit"):
        load_image(_oversized_png_header(side, side))


def test_traversal_filename_is_not_used_as_a_server_path() -> None:
    # The API treats the supplied filename as multipart metadata, not a path.
    response = client.post(
        "/image/resize",
        data={"width": "10", "height": "8"},
        files={"file": ("../../etc/passwd", _png_upload()[1], "image/png")},
    )
    assert response.status_code == 200


def test_one_hundred_parallel_health_requests_complete() -> None:
    # Local in-process regression probe only; not a production load benchmark.
    with ThreadPoolExecutor(max_workers=20) as pool:
        responses = list(pool.map(lambda _: client.get("/health"), range(100)))
    assert all(response.status_code == 200 for response in responses)


def test_ffmpeg_resize_route_calls_container_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    output = BytesIO()
    Image.new("RGB", (7, 5), (10, 20, 30)).save(output, format="PNG")
    calls: list[tuple[bytes, int, int]] = []

    def fake_resize(image: bytes, width: int, height: int) -> bytes:
        calls.append((image, width, height))
        return output.getvalue()

    monkeypatch.setattr("app.main.resize_with_ffmpeg", fake_resize)
    response = client.post(
        "/ffmpeg/resize",
        data={"width": "7", "height": "5"},
        files={"file": _png_upload()},
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert len(calls) == 1
    assert calls[0][1:] == (7, 5)
    with Image.open(BytesIO(response.content)) as result:
        assert result.size == (7, 5)


def test_ffmpeg_resize_maps_service_failure_to_502(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from services.ffmpeg_client import FFmpegServiceError

    def fail(*args: object, **kwargs: object) -> bytes:
        raise FFmpegServiceError("service unavailable")

    monkeypatch.setattr("app.main.resize_with_ffmpeg", fail)
    response = client.post(
        "/ffmpeg/resize",
        data={"width": "7", "height": "5"},
        files={"file": _png_upload()},
    )
    assert response.status_code == 502


@pytest.mark.skipif(
    not features.check_codec("jpg_2000"),
    reason="Pillow lacks JPEG 2000 support",
)
def test_battle_returns_quality_metrics_for_both_codecs() -> None:
    response = client.post(
        "/battle",
        data={"target_size_bytes": "500"},
        files={"file": _png_upload()},
    )
    assert response.status_code == 200
    result = response.json()
    assert result["target_size_bytes"] == 500
    for codec in ("jpeg", "jpeg2000"):
        assert result[codec]["size_bytes"] > 0
        assert result[codec]["psnr_db"] > 0
        assert -1 <= result[codec]["ssim"] <= 1
        assert result[codec]["quality_parameter"] >= 1


def test_battle_rejects_too_small_target_size() -> None:
    response = client.post(
        "/battle",
        data={"target_size_bytes": "1"},
        files={"file": _png_upload()},
    )
    assert response.status_code == 422


def test_battle_returns_503_if_jpeg2000_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "services.codec_battle.features.check_codec", lambda name: False
    )
    response = client.post(
        "/battle",
        data={"target_size_bytes": "500"},
        files={"file": _png_upload()},
    )
    assert response.status_code == 503


def test_battle_rejects_too_small_image_for_ssim() -> None:
    response = client.post(
        "/battle",
        data={"target_size_bytes": "500"},
        files={"file": _png_upload(2, 2)},
    )
    assert response.status_code == 400


@pytest.mark.skipif(
    not features.check_codec("jpg_2000"), reason="Pillow lacks JPEG 2000"
)
def test_battle_with_flat_image_returns_finite_psnr() -> None:
    buffer = BytesIO()
    Image.new("RGB", (64, 64), (128, 128, 128)).save(buffer, format="PNG")
    response = client.post(
        "/battle",
        data={"target_size_bytes": "100000"},
        files={"file": ("flat.png", buffer.getvalue(), "image/png")},
    )
    assert response.status_code == 200
    for codec in ("jpeg", "jpeg2000"):
        assert 0 < response.json()[codec]["psnr_db"] <= 100


def test_mini_jpeg_rejects_too_many_pixels() -> None:
    response = client.post(
        "/jpeg/encode", files={"file": _png_upload(2049, 2048)}
    )
    assert response.status_code == 413


def test_busy_server_answers_503_but_health_still_works(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    slots = BoundedSemaphore(1)
    slots.acquire()
    monkeypatch.setattr("app.main.job_slots", slots)
    response = client.post("/jpeg/encode", files={"file": _png_upload()})
    assert response.status_code == 503
    assert client.get("/health").status_code == 200


def test_oversized_request_is_rejected_by_content_length() -> None:
    response = client.post(
        "/image/resize",
        data={"width": "10", "height": "8"},
        files={"file": ("big.png", b"x" * (11 * 1024 * 1024), "image/png")},
    )
    assert response.status_code == 413
    assert "Request exceeds" in response.json()["detail"]
