"""Client for the FFmpeg HTTP service, exchanging files through a shared volume."""

from __future__ import annotations

import os
from pathlib import Path
import urllib.error
import urllib.request
import uuid
import json


class FFmpegServiceError(RuntimeError):
    """Raised when the FFmpeg container cannot process an image."""


def resize_with_ffmpeg(png_bytes: bytes, width: int, height: int) -> bytes:
    """Write an image into the shared volume and request a resize from FFmpeg."""
    shared_dir = Path(os.environ.get("PRACTICE1_SHARED_DIR", "/shared"))
    shared_dir.mkdir(parents=True, exist_ok=True)
    request_id = uuid.uuid4().hex
    input_name = f"{request_id}.png"
    output_name = f"{request_id}_resized.png"
    input_path = shared_dir / input_name
    input_path.write_bytes(png_bytes)

    payload = json.dumps({"input": input_name, "output": output_name, "width": width, "height": height}).encode()
    request = urllib.request.Request(
        f"{os.environ.get('FFMPEG_SERVICE_URL', 'http://ffmpeg:8081')}/resize",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            if response.headers.get_content_type() != "image/png":
                raise FFmpegServiceError("FFmpeg service returned an unexpected content type")
            return response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read(2048).decode("utf-8", errors="replace")
        raise FFmpegServiceError(f"HTTP {exc.code}: {detail}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise FFmpegServiceError(f"Cannot reach FFmpeg service: {exc}") from exc
    finally:
        input_path.unlink(missing_ok=True)
        (shared_dir / output_name).unlink(missing_ok=True)
