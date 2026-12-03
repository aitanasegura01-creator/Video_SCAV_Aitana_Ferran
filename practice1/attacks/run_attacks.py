"""Exercise 10: run the attacks for real against a local Compose stack.

Usage (standard library only):
    python3 attacks/run_attacks.py > evidence/attacks_after.md

Run it only against your own local API.
"""

from concurrent.futures import ThreadPoolExecutor
import struct
import sys
import time
import urllib.error
import urllib.request
import uuid
import zlib

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"


def chunk(kind: bytes, data: bytes) -> bytes:
    """Build one PNG chunk."""
    crc = struct.pack(">I", zlib.crc32(kind + data))
    return struct.pack(">I", len(data)) + kind + data + crc


def png(width: int, height: int, pixels: bool = True) -> bytes:
    """Build a flat grey RGB PNG, or only a header declaring its size."""
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    rows = (b"\0" + b"\x80" * width * 3) * height if pixels else b"\0" * 16
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


def send(path, data=None, fields=None, name="a.png", timeout=180):
    """Send a GET or a multipart POST; return (status, seconds, body)."""
    headers, body = {}, None
    if data is not None:
        mark = uuid.uuid4().hex
        parts = b""
        for key, value in (fields or {}).items():
            parts += (
                f"--{mark}\r\nContent-Disposition: form-data; "
                f'name="{key}"\r\n\r\n{value}\r\n'
            ).encode()
        parts += (
            f"--{mark}\r\nContent-Disposition: form-data; "
            f'name="file"; filename="{name}"\r\n'
            "Content-Type: image/png\r\n\r\n"
        ).encode()
        body = parts + data + f"\r\n--{mark}--\r\n".encode()
        headers["Content-Type"] = f"multipart/form-data; boundary={mark}"
    request = urllib.request.Request(BASE + path, body, headers)
    start = time.time()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status, text = response.status, response.read(300)
    except urllib.error.HTTPError as exc:
        status, text = exc.code, exc.read(300)
    except OSError as exc:
        status, text = 0, str(exc).encode()
    return status, time.time() - start, text


def row(attack: str, result: str, worked: bool) -> None:
    """Print one Markdown table row."""
    print(f"| {attack} | {result} | {'YES' if worked else 'no'} |", flush=True)


def single(attack: str, *args, **kwargs) -> None:
    """Run one request; a 5xx or a dropped connection means it worked."""
    status, seconds, text = send(*args, **kwargs)
    detail = "" if text.startswith(b"\x89PNG") else text[:120].decode("latin1")
    detail = detail.replace("|", "/").replace("\n", " ")
    worked = status == 0 or status >= 500
    row(attack, f"HTTP {status} in {seconds:.1f}s {detail}", worked)


def main() -> None:
    """Run every attack and print a Markdown report."""
    size = {"width": 10, "height": 10}
    resize = "/image/resize"
    print("| Attack | Observed result | Did it work? |\n|---|---|---|")
    single("11 MiB upload", resize, b"x" * (11 << 20), size)
    single("Corrupt image", resize, b"\x89PNG\r\n\x1a\nbroken", size)
    single("20000x20000 header", resize, png(20000, 20000, False), size)
    single(
        "../../etc/passwd name", resize, png(8, 8), size, "../../etc/passwd"
    )
    single("Zero width", resize, png(8, 8), {"width": 0, "height": 10})
    status, seconds, text = send(
        "/battle", png(64, 64), {"target_size_bytes": 100000}
    )
    row(
        "Flat image in /battle",
        f"HTTP {status} {text.decode('latin1')}",
        status != 200 or b"null" in text,
    )
    with ThreadPoolExecutor(100) as pool:
        codes = list(pool.map(lambda _: send("/health")[0], range(100)))
    row(
        "100 requests at once (/health)",
        f"{codes.count(200)}/100 returned 200",
        codes.count(200) != 100,
    )
    with ThreadPoolExecutor(1) as pool:
        job = pool.submit(send, "/jpeg/encode", png(2048, 2048))
        time.sleep(2)
        status, seconds, _ = send("/health")
        done = job.result()
    row(
        "2048x2048 mini-JPEG blocks the API",
        f"/health: HTTP {status} in {seconds:.1f}s; encode: HTTP {done[0]} "
        f"in {done[1]:.1f}s",
        status != 200 or seconds > 1,
    )
    big = png(1024, 1024)
    target = {"width": 2048, "height": 2048}
    with ThreadPoolExecutor(20) as pool:
        codes = list(
            pool.map(lambda _: send(resize, big, target)[0], range(20))
        )
    summary = {code: codes.count(code) for code in sorted(set(codes))}
    alive = send("/health")[0]
    row(
        "20 concurrent image jobs",
        f"status counts {summary}; /health afterwards: {alive}",
        alive != 200 or 0 in summary or 500 in summary,
    )


if __name__ == "__main__":
    main()
