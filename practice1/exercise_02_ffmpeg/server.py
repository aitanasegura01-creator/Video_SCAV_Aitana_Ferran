"""Small HTTP wrapper that lets the API ask this container to run FFmpeg."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import subprocess

SHARED_DIR = Path("/shared").resolve()
NAME_PATTERN = re.compile(r"^[0-9a-f]{32}(?:_resized)?\.png$")
MAX_BODY_BYTES = 4096
MAX_DIMENSION = 4096


class Handler(BaseHTTPRequestHandler):
    """Serve GET /health and POST /resize."""

    def _send(
        self,
        status: int,
        body: bytes,
        content_type: str = "text/plain; charset=utf-8",
    ) -> None:
        """Send a complete HTTP response."""
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        """Answer the Compose health check."""
        if self.path == "/health":
            self._send(200, b'{"status":"ok"}', "application/json")
            return
        self._send(404, b"not found")

    def do_POST(self) -> None:
        """Validate a resize job and run FFmpeg on the shared files."""
        if self.path != "/resize":
            self._send(404, b"not found")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > MAX_BODY_BYTES:
                raise ValueError("invalid request size")
            request = json.loads(self.rfile.read(length))
            input_name, output_name = request["input"], request["output"]
            width, height = request["width"], request["height"]
            if not NAME_PATTERN.fullmatch(
                input_name
            ) or not NAME_PATTERN.fullmatch(output_name):
                raise ValueError("invalid shared-volume filename")
            if input_name == output_name:
                raise ValueError("input and output must be different")
            if (
                type(width) is not int
                or type(height) is not int
                or not (
                    1 <= width <= MAX_DIMENSION
                    and 1 <= height <= MAX_DIMENSION
                )
            ):
                raise ValueError("width and height must be between 1 and 4096")
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            self._send(400, str(exc).encode())
            return

        input_path = SHARED_DIR / input_name
        output_path = SHARED_DIR / output_name
        if not input_path.is_file():
            self._send(404, b"input file not found in shared volume")
            return
        command = [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            str(input_path),
            "-vf",
            f"scale={width}:{height}:flags=lanczos",
            "-frames:v",
            "1",
            str(output_path),
        ]
        try:
            result = subprocess.run(
                command, capture_output=True, timeout=60, check=False
            )
        except subprocess.TimeoutExpired:
            output_path.unlink(missing_ok=True)
            self._send(504, b"FFmpeg timed out")
            return
        if result.returncode != 0 or not output_path.is_file():
            output_path.unlink(missing_ok=True)
            self._send(422, b"FFmpeg could not resize this image")
            return
        self._send(200, output_path.read_bytes(), "image/png")

    def log_message(self, format: str, *args: object) -> None:
        """Silence per-request logs."""
        # Keep routine HTTP requests out of the container logs.
        return


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8081), Handler).serve_forever()
