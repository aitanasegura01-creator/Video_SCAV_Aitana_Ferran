"""Extra Exercise 10 attacks. Run only against your own local API."""

from concurrent.futures import ThreadPoolExecutor
import http.client
import os
import time
import zlib

from run_attacks import chunk, png, row, send

SIZE = {"width": 10, "height": 10}


def chunked_upload(total_mib: int = 100) -> None:
    """Upload a big body without Content-Length."""
    sent = 0

    def body():
        nonlocal sent
        yield (
            b"--x\r\nContent-Disposition: form-data; "
            b'name="file"; filename="a.png"\r\n\r\n'
        )
        for _ in range(total_mib):
            yield b"x" * (1 << 20)
            sent += 1
        yield b"\r\n--x--\r\n"

    conn = http.client.HTTPConnection("localhost", 8000, timeout=180)
    headers = {"Content-Type": "multipart/form-data; boundary=x"}
    try:
        try:
            conn.request(
                "POST",
                "/image/resize",
                body(),
                headers,
                encode_chunked=True,
            )
        except OSError:
            pass  # the server may answer and close before we finish
        status = conn.getresponse().status
    except (OSError, http.client.HTTPException):
        status = 0
    finally:
        conn.close()
    row(
        f"{total_mib} MiB chunked upload",
        f"HTTP {status} after sending {sent} MiB",
        sent == total_mib or status in (0, 500),
    )


def parallel_uploads(count: int = 30) -> None:
    """Send many uploads just under the limit and watch /health."""
    data = b"x" * (9 << 20)
    with ThreadPoolExecutor(count) as pool:
        jobs = [
            pool.submit(send, "/image/resize", data, SIZE)
            for _ in range(count)
        ]
        time.sleep(0.5)
        status, seconds, _ = send("/health")
        codes = [job.result()[0] for job in jobs]
    summary = {code: codes.count(code) for code in sorted(set(codes))}
    row(
        f"{count} parallel 9 MiB uploads",
        f"status counts {summary}; /health: HTTP {status} in {seconds:.1f}s",
        status != 200 or seconds > 1 or 0 in summary or 500 in summary,
    )


def noise_png(side: int) -> bytes:
    """Build a random PNG, which is slow to compress."""
    rows = b"".join(b"\0" + os.urandom(side * 3) for _ in range(side))
    header = png(side, side)[:33]  # signature and IHDR chunk
    data = chunk(b"IDAT", zlib.compress(rows, 1))
    return header + data + chunk(b"IEND", b"")


def battle_slots() -> None:
    """Occupy the four job slots and then ask for a tiny resize."""
    big = noise_png(1800)
    fields = {"target_size_bytes": 500000}
    with ThreadPoolExecutor(4) as pool:
        jobs = [pool.submit(send, "/battle", big, fields) for _ in range(4)]
        time.sleep(2)
        status = send("/image/resize", png(8, 8), SIZE)[0]
        done = [job.result() for job in jobs]
    times = ", ".join(f"{code} in {secs:.1f}s" for code, secs, _ in done)
    row(
        "Four large /battle jobs",
        f"small resize: HTTP {status}; battles: {times}",
        status == 503,
    )


if __name__ == "__main__":
    print("| Attack | Observed result | Did it work? |\n|---|---|---|")
    chunked_upload()
    parallel_uploads()
    battle_slots()
