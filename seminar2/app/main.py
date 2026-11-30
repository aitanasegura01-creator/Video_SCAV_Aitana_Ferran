"""Seminar 2 API: MPEG-4 lab endpoints (FFmpeg in the backend)."""

import shutil
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from services.ffmpeg import FFmpegError
from services.resolution import change_resolution

app = FastAPI(
    title="Seminar 2 API",
    description="MPEG-4 lab: containers, GOP, motion vectors, histograms...",
    version="1.0.0",
)

# Upper bound for the output size (8K) to avoid absurd requests.
MAX_DIMENSION = 7680


@app.get("/health")
def health_check() -> dict[str, str]:
    """Report that the API process is ready to receive requests."""
    return {"status": "ok"}


def _save_upload(upload: UploadFile, workdir: str) -> str:
    """Save an uploaded file inside ``workdir`` and return its path.

    The client filename is only used for its extension, so a malicious name
    (e.g. ``../../x``) cannot write outside the temp folder.
    """
    suffix = Path(upload.filename or "").suffix or ".mp4"
    input_path = str(Path(workdir) / f"input{suffix}")
    with open(input_path, "wb") as buffer:
        shutil.copyfileobj(upload.file, buffer)
    return input_path


@app.post("/resolution", response_class=FileResponse)
def resize_video(
    video: UploadFile = File(..., description="Video to rescale"),
    width: int = Form(..., gt=0, le=MAX_DIMENSION, description="Output width (even)"),
    height: int = Form(..., gt=0, le=MAX_DIMENSION, description="Output height (even)"),
) -> FileResponse:
    """Return the uploaded video rescaled to ``width`` x ``height`` (MP4, H.264)."""
    # H.264 with yuv420p chroma subsampling needs even width and height.
    if width % 2 or height % 2:
        raise HTTPException(status_code=422, detail="width and height must be even numbers")

    workdir = tempfile.mkdtemp(prefix="s2_resolution_")
    cleanup = BackgroundTask(shutil.rmtree, workdir, ignore_errors=True)
    try:
        input_path = _save_upload(video, workdir)
        output_path = str(Path(workdir) / f"output_{width}x{height}.mp4")
        change_resolution(input_path, output_path, width, height)
    except FFmpegError as exc:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=f"FFmpeg error: {exc.stderr}") from exc

    stem = Path(video.filename or "video").stem
    return FileResponse(
        output_path,
        media_type="video/mp4",
        filename=f"{stem}_{width}x{height}.mp4",
        background=cleanup,  # delete the temp folder after sending the file
    )
