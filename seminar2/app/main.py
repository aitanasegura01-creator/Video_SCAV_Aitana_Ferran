"""Seminar 2 API: MPEG-4 lab endpoints (FFmpeg in the backend)."""

from pathlib import Path
import shutil
import tempfile

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from services.video import FFmpegError, change_resolution

app = FastAPI(
    title="Seminar 2 API",
    description="MPEG-4 lab: containers, GOP, motion vectors, histograms...",
    version="1.0.0",
)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Report that the API process is ready to receive requests."""
    return {"status": "ok"}


@app.post("/video/resolution", response_class=FileResponse)
def change_video_resolution(
    file: UploadFile = File(..., description="Input video file"),
    width: int = Form(..., gt=0, description="Output width in pixels (even)"),
    height: int = Form(..., gt=0, description="Output height in pixels (even)"),
) -> FileResponse:
    """Re-encode the uploaded video at ``width``x``height`` and return it as MP4."""
    workdir = Path(tempfile.mkdtemp(prefix="s2_resolution_"))
    cleanup = BackgroundTask(shutil.rmtree, workdir, ignore_errors=True)
    suffix = Path(file.filename or "").suffix or ".mp4"
    input_path = workdir / f"input{suffix}"
    output_path = workdir / "output.mp4"

    try:
        with input_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        change_resolution(input_path, output_path, width, height)
    except ValueError as exc:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FFmpegError as exc:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=f"FFmpeg could not process the video: {exc}") from exc

    stem = Path(file.filename or "video").stem
    return FileResponse(
        output_path,
        media_type="video/mp4",
        filename=f"{stem}_{width}x{height}.mp4",
        background=cleanup,
    )
