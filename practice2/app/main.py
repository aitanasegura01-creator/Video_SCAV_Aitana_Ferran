"""Practice 2 (Codec Wars) API: HTTP endpoints, with FFmpeg in the backend."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import mimetypes
import shutil
import tempfile
import uuid
import zipfile
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.background import BackgroundTask

from services.chroma import PIXEL_FORMATS, change_chroma, compare_chroma_sizes
from services.codecs import CODEC_CONFIGS, get_codecs
from services.container import build_container
from services.ffmpeg import FFmpegError, StepCallback
from services.gop import get_gop
from services.histogram import check_is_video, draw_histogram
from services.hls import MASTER_PLAYLIST, build_hls
from services.jobs import JobRunner, JobStatus, process_video
from services.ladder import build_ladder
from services.motion import draw_motion_vectors
from services.resolution import change_resolution, get_resolution
from services.thumbnail import TimestampError, extract_thumbnail
from services.tracks import get_tracks
from services.transcode import transcode
from services.video_info import get_video_info

jobs = JobRunner()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Stop the jobs, and their FFmpeg process, when the server stops."""
    yield
    jobs.stop()


app = FastAPI(
    lifespan=lifespan,
    title="Practice 2 - Codec Wars API",
    description="Multi-codec video converter and streaming backend (VP8, VP9, H.265, AV1).",
    version="1.0.0",
)

# Upper bound for the output size (8K) to avoid absurd requests.
MAX_DIMENSION = 7680

# Longest clip (seconds) that /bbb-container can generate.
MAX_CLIP_DURATION = 600

# Highest video bitrate (kbit/s) that /convert accepts: the limit of SVT-AV1.
MAX_BITRATE = 100_000

APP_DIR = Path(__file__).resolve().parent

# Every stream of POST /hls is a subfolder of this one (ignored by git). They are kept, because
# the player downloads the segments after the response. Delete the folder to free the space.
HLS_DIR = APP_DIR.parent / "hls_output"
HLS_DIR.mkdir(exist_ok=True)  # StaticFiles needs it when the app starts

# The files of POST /jobs (convert and ladder), one subfolder per job. Kept for the same reason.
JOBS_DIR = APP_DIR.parent / "jobs_output"
JOBS_DIR.mkdir(exist_ok=True)

# Python takes the types from the system, and in Linux .ts can be a Qt translation file.
mimetypes.add_type("video/mp2t", ".ts")
mimetypes.add_type("application/vnd.apple.mpegurl", ".m3u8")

# It only gets the requests under /hls/, so it does not hide POST /hls.
hls_files = StaticFiles(directory=HLS_DIR)
app.mount("/hls", hls_files, name="hls")
job_files = StaticFiles(directory=JOBS_DIR)
app.mount("/outputs", job_files, name="outputs")
# CSS and JavaScript of the web pages
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")


@app.get("/", response_class=FileResponse)
def show_gui() -> FileResponse:
    """Return the web GUI: upload a video, choose what to do, and watch the result."""
    return FileResponse(APP_DIR / "static" / "index.html", media_type="text/html")


@app.get("/health")
def health_check() -> dict[str, str]:
    """Report that the API process is ready to receive requests."""
    return {"status": "ok"}


@app.get("/codecs")
def list_codecs() -> dict[str, Any]:
    """Return the target codecs, the FFmpeg encoder of each one and its availability."""
    try:
        return {"codecs": get_codecs()}
    except FFmpegError as exc:
        raise HTTPException(status_code=400, detail=f"FFmpeg error: {exc.stderr}") from exc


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


@app.post("/convert", response_class=FileResponse)
def convert_video(
    # Optional only for FastAPI: a missing file must give 400, not its automatic 422.
    video: UploadFile | None = File(None, description="Video to convert (required)"),
    codec: Literal["vp8", "vp9", "h265", "av1"] = Form(..., description="Target codec"),
    bitrate: int | None = Form(
        None, gt=0, le=MAX_BITRATE,
        description="Video bitrate in kbit/s. Optional: constant quality without it.",
    ),
    height: int | None = Form(
        None, gt=0, le=MAX_DIMENSION, multiple_of=2,
        description="Output height (even). Optional: the size is kept without it.",
    ),
) -> FileResponse:
    """Return the uploaded video converted to VP8, VP9, H.265 or AV1.

    VP8 and VP9 are returned as WebM with Opus audio, H.265 and AV1 as MP4 with AAC audio.
    Only the first audio track is kept, converted to stereo.
    """
    if video is None or not video.filename:
        raise HTTPException(status_code=400, detail="no video file was uploaded")

    config = CODEC_CONFIGS[codec]
    workdir = tempfile.mkdtemp(prefix="p2_convert_")
    cleanup = BackgroundTask(shutil.rmtree, workdir, ignore_errors=True)
    try:
        input_path = _save_upload(video, workdir)
        output_path = str(Path(workdir) / f"output{config.extension}")
        transcode(input_path, output_path, codec, bitrate, height)
    except FFmpegError as exc:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=f"FFmpeg error: {exc.stderr}") from exc

    return FileResponse(
        output_path,
        media_type=config.media_type,
        filename=f"{Path(video.filename).stem}_{codec}{config.extension}",
        background=cleanup,  # delete the temp folder after sending the file
    )


@app.post("/ladder", response_model=None)  # the response can be JSON or a file
def create_ladder(
    # Optional only for FastAPI: a missing file must give 400, not its automatic 422.
    video: UploadFile | None = File(None, description="Video to encode (required)"),
    as_zip: bool = Form(
        False, description="Return a ZIP with the renditions instead of the JSON"
    ),
) -> dict[str, Any] | FileResponse:
    """Encode the video as an H.264 ladder: up to 1080p, 720p, 480p and 360p (MP4, AAC).

    The rungs taller than the video are skipped. If it is smaller than all of them, there is
    a single rendition with the size of the video and the bitrate of the lowest rung.

    By default it returns a JSON with the name, size, bitrate and path of each rendition. The
    files stay in the temp folder of the server, because their paths would be useless
    otherwise. With ``as_zip`` they are returned in a ZIP and deleted from the server.
    """
    if video is None or not video.filename:
        raise HTTPException(status_code=400, detail="no video file was uploaded")

    workdir = tempfile.mkdtemp(prefix="p2_ladder_")
    try:
        input_path = _save_upload(video, workdir)
        renditions = build_ladder(input_path, workdir)
    except FFmpegError as exc:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=f"FFmpeg error: {exc.stderr}") from exc

    if not as_zip:
        Path(input_path).unlink()  # only the renditions are kept
        return {"renditions": renditions}

    # Without compression (the default of zipfile): the videos are already compressed.
    zip_path = str(Path(workdir) / "ladder.zip")
    with zipfile.ZipFile(zip_path, "w") as archive:
        for rendition in renditions:
            archive.write(rendition["path"], Path(rendition["path"]).name)
    return FileResponse(
        zip_path,
        media_type="application/zip",
        filename=f"{Path(video.filename).stem}_ladder.zip",
        # delete the temp folder after sending the file
        background=BackgroundTask(shutil.rmtree, workdir, ignore_errors=True),
    )


def _describe_stream(stream_id: str, renditions: list[dict[str, Any]]) -> dict[str, Any]:
    """Return the JSON of a stream of ``HLS_DIR``, with the URLs of its playlists."""
    # Without the host: the URLs also work behind a proxy, like the one of Google Colab.
    base_url = f"/hls/{stream_id}"
    master_url = f"{base_url}/{MASTER_PLAYLIST}"
    return {
        "stream_id": stream_id,
        "master_url": master_url,
        "player_url": f"/player?src={master_url}",
        "renditions": [
            {**rendition, "playlist_url": f"{base_url}/{rendition['playlist']}"}
            for rendition in renditions
        ],
    }


@app.post("/hls")
def create_hls(
    # Optional only for FastAPI: a missing file must give 400, not its automatic 422.
    video: UploadFile | None = File(None, description="Video to stream (required)"),
) -> dict[str, Any]:
    """Encode the video with the H.264 ladder and package it as an HLS stream.

    The renditions are the ones of ``/ladder``, split into .ts segments of about 4 seconds.
    The stream stays in the server, under ``/hls/<stream_id>/``. The JSON has the URL of its
    master playlist, the URL of the web player and the data of each rendition.
    """
    if video is None or not video.filename:
        raise HTTPException(status_code=400, detail="no video file was uploaded")

    stream_id = uuid.uuid4().hex
    workdir = tempfile.mkdtemp(prefix="p2_hls_")
    try:
        input_path = _save_upload(video, workdir)
        stream_dir = Path(workdir) / "stream"
        stream_dir.mkdir()
        renditions = build_hls(input_path, workdir, str(stream_dir))
        # Published only when it is complete, so an error never leaves half a stream.
        shutil.move(stream_dir, HLS_DIR / stream_id)
    except FFmpegError as exc:
        raise HTTPException(status_code=400, detail=f"FFmpeg error: {exc.stderr}") from exc
    finally:  # the uploaded video and the MP4 files of the ladder are not needed any more
        shutil.rmtree(workdir, ignore_errors=True)

    return _describe_stream(stream_id, renditions)


@app.get("/player", response_class=FileResponse)
def show_player() -> FileResponse:
    """Return the web player. The query ``src`` is the URL of the master playlist to load."""
    return FileResponse(APP_DIR / "static" / "player.html", media_type="text/html")


@app.post("/jobs", status_code=202)  # 202 Accepted: the work is not finished yet
def create_job(
    # Optional only for FastAPI: a missing file must give 400, not its automatic 422.
    video: UploadFile | None = File(None, description="Video to process (required)"),
    action: Literal["convert", "ladder", "hls"] = Form(..., description="What to do with it"),
    codec: Literal["vp8", "vp9", "h265", "av1"] | None = Form(
        None, description="Target codec. Required by convert, ignored by the others."
    ),
) -> dict[str, Any]:
    """Queue the work of ``/convert``, ``/ladder`` or ``/hls`` and answer without waiting.

    The response has the ``job_id`` to ask for the progress and the result in
    ``GET /jobs/{job_id}``. A file that is not a video is rejected here with a 400. The files
    stay in the server, under ``/outputs/<job_id>/`` or ``/hls/<job_id>/``.
    """
    if action == "convert" and codec is None:
        raise HTTPException(status_code=422, detail="codec is required when action is convert")
    if video is None or not video.filename:
        raise HTTPException(status_code=400, detail="no video file was uploaded")

    job_id = uuid.uuid4().hex
    workdir = tempfile.mkdtemp(prefix="p2_job_")
    try:
        input_path = _save_upload(video, workdir)
        check_is_video(input_path)  # now, so the client does not wait to know it
    except FFmpegError as exc:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=f"FFmpeg error: {exc.stderr}") from exc

    def work(on_progress: StepCallback) -> dict[str, Any]:
        """Create the files, publish them and return their URLs. It runs in the worker."""
        try:
            output_dir = Path(workdir) / "output"
            output_dir.mkdir()
            renditions = process_video(
                action, input_path, workdir, str(output_dir), codec, on_progress
            )
            # Published only when it is complete, the same as in POST /hls
            shutil.move(output_dir, (HLS_DIR if action == "hls" else JOBS_DIR) / job_id)
        finally:
            shutil.rmtree(workdir, ignore_errors=True)
        if action == "hls":
            return _describe_stream(job_id, renditions)
        return {
            "renditions": [
                {**rendition, "url": f"/outputs/{job_id}/{rendition['file']}"}
                for rendition in renditions
            ]
        }

    return jobs.submit(job_id, action, work)


@app.get("/jobs")
def list_jobs(
    status: JobStatus | None = Query(None, description="Only the jobs with this status"),
) -> list[dict[str, Any]]:
    """Return all the jobs, newest first, with the same fields as ``GET /jobs/{job_id}``.

    ``created_at`` is in ISO 8601 (UTC). ``result`` and ``error`` are null when they do not
    apply. The list is empty if there are no jobs, or none with the given ``status``.
    """
    return jobs.list_jobs(status)


@app.get("/jobs/{job_id}")
def get_job(job_id: str) -> dict[str, Any]:
    """Return the status, progress (0-100), current step, result and error of a job.

    ``status`` is ``queued``, ``running``, ``completed`` or ``failed``. A failed job is also a
    200 response: the request worked, and ``error`` says what happened.
    """
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="unknown job_id")
    return job


@app.post("/resolution", response_class=FileResponse)
def resize_video(
    video: UploadFile = File(..., description="Video to rescale"),
    width: int | None = Form(
        None, gt=0, le=MAX_DIMENSION, description="Output width (even). Optional."
    ),
    height: int | None = Form(
        None, gt=0, le=MAX_DIMENSION, description="Output height (even). Optional."
    ),
) -> FileResponse:
    """Return the uploaded video rescaled (MP4, H.264, all audio tracks kept).

    Give ``width``, ``height`` or both. If only one is given, the other is
    computed keeping the aspect ratio (rounded to an even number).
    """
    if width is None and height is None:
        raise HTTPException(status_code=422, detail="give at least width or height")
    # H.264 with yuv420p chroma subsampling needs even width and height.
    if (width is not None and width % 2) or (height is not None and height % 2):
        raise HTTPException(status_code=422, detail="width and height must be even numbers")

    workdir = tempfile.mkdtemp(prefix="s2_resolution_")
    cleanup = BackgroundTask(shutil.rmtree, workdir, ignore_errors=True)
    try:
        input_path = _save_upload(video, workdir)
        output_path = str(Path(workdir) / "output.mp4")
        change_resolution(input_path, output_path, width, height)
        out_w, out_h = get_resolution(output_path)  # real size (one may be computed)
    except FFmpegError as exc:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=f"FFmpeg error: {exc.stderr}") from exc

    stem = Path(video.filename or "video").stem
    return FileResponse(
        output_path,
        media_type="video/mp4",
        filename=f"{stem}_{out_w}x{out_h}.mp4",
        background=cleanup,  # delete the temp folder after sending the file
    )


@app.post("/chroma", response_class=FileResponse)
def convert_chroma(
    video: UploadFile = File(..., description="Video to convert"),
    subsampling: Literal["4:4:4", "4:2:2", "4:2:0"] = Form(
        ..., description="Output chroma subsampling format"
    ),
) -> FileResponse:
    """Return the uploaded video with another chroma subsampling (MP4, H.264)."""
    workdir = tempfile.mkdtemp(prefix="s2_chroma_")
    cleanup = BackgroundTask(shutil.rmtree, workdir, ignore_errors=True)
    try:
        input_path = _save_upload(video, workdir)
        output_path = str(Path(workdir) / "output.mp4")
        change_chroma(input_path, output_path, subsampling)
    except FFmpegError as exc:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=f"FFmpeg error: {exc.stderr}") from exc

    stem = Path(video.filename or "video").stem
    return FileResponse(
        output_path,
        media_type="video/mp4",
        filename=f"{stem}_{PIXEL_FORMATS[subsampling]}.mp4",
        background=cleanup,  # delete the temp folder after sending the file
    )


@app.post("/chroma/compare")
def compare_chroma(
    video: UploadFile = File(..., description="Video to convert to the three formats"),
) -> dict[str, Any]:
    """Generate the 4:4:4, 4:2:2 and 4:2:0 versions and return their sizes as JSON.

    Sizes are given in bytes and MB (10^6 bytes), with the percentage
    difference relative to the uploaded file.
    """
    workdir = tempfile.mkdtemp(prefix="s2_chroma_")
    try:
        input_path = _save_upload(video, workdir)
        return compare_chroma_sizes(input_path, workdir)
    except FFmpegError as exc:
        raise HTTPException(status_code=400, detail=f"FFmpeg error: {exc.stderr}") from exc
    finally:  # only JSON is returned, so the files can be deleted right away
        shutil.rmtree(workdir, ignore_errors=True)


@app.post("/video-info")
def video_info(
    video: UploadFile = File(..., description="Video to inspect"),
) -> dict[str, Any]:
    """Return the technical metadata of the uploaded video as JSON.

    Fields: codec, profile, level, bitrate (video stream and whole file, bit/s),
    fps, pixel format, resolution and duration (s). Unknown values are null.
    """
    workdir = tempfile.mkdtemp(prefix="s2_info_")
    try:
        return get_video_info(_save_upload(video, workdir))
    except FFmpegError as exc:
        raise HTTPException(status_code=400, detail=f"FFmpeg error: {exc.stderr}") from exc
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


@app.post("/bbb-container", response_class=FileResponse)
def create_bbb_container(
    video: UploadFile = File(..., description="Video with at least one audio track"),
    duration: float = Form(
        20, ge=1, le=MAX_CLIP_DURATION, description="Clip length in seconds"
    ),
) -> FileResponse:
    """Return the first ``duration`` seconds as an MP4 with 4 tracks.

    Tracks: the original video, AAC mono, MP3 stereo (96 kb/s) and AC3.
    The audio is first exported to three files, which are then packaged with
    the video. Those files are temporary: only the MP4 is returned.
    """
    workdir = tempfile.mkdtemp(prefix="s2_container_")
    cleanup = BackgroundTask(shutil.rmtree, workdir, ignore_errors=True)
    try:
        input_path = _save_upload(video, workdir)
        output_path = str(Path(workdir) / "output.mp4")
        build_container(input_path, output_path, workdir, duration)
    except FFmpegError as exc:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=f"FFmpeg error: {exc.stderr}") from exc

    stem = Path(video.filename or "video").stem
    return FileResponse(
        output_path,
        media_type="video/mp4",
        filename=f"{stem}_container.mp4",
        background=cleanup,  # delete the temp folder after sending the file
    )


@app.post("/tracks")
def count_tracks(
    video: UploadFile = File(..., description="MP4 file to inspect"),
) -> dict[str, Any]:
    """Return how many tracks the uploaded MP4 has, with the type and codec of each."""
    workdir = tempfile.mkdtemp(prefix="s2_tracks_")
    try:
        return get_tracks(_save_upload(video, workdir))
    except FFmpegError as exc:
        raise HTTPException(status_code=400, detail=f"FFmpeg error: {exc.stderr}") from exc
    finally:  # only JSON is returned, so the file can be deleted right away
        shutil.rmtree(workdir, ignore_errors=True)


@app.post("/motion-vectors", response_class=FileResponse)
def show_motion_vectors(
    video: UploadFile = File(..., description="H.264, MPEG-4 or MPEG-2 video"),
) -> FileResponse:
    """Return the video with its macroblock grid and motion vectors drawn (MP4, H.264).

    The grid is a fixed 16x16 one: it does not show the smaller partitions.
    Other codecs return 400, because FFmpeg cannot export their motion vectors.
    """
    workdir = tempfile.mkdtemp(prefix="s2_motion_")
    cleanup = BackgroundTask(shutil.rmtree, workdir, ignore_errors=True)
    try:
        input_path = _save_upload(video, workdir)
        output_path = str(Path(workdir) / "output.mp4")
        draw_motion_vectors(input_path, output_path)
    except FFmpegError as exc:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=f"FFmpeg error: {exc.stderr}") from exc

    stem = Path(video.filename or "video").stem
    return FileResponse(
        output_path,
        media_type="video/mp4",
        filename=f"{stem}_motion_vectors.mp4",
        background=cleanup,  # delete the temp folder after sending the file
    )


@app.post("/histogram", response_class=FileResponse)
def show_histogram(
    video: UploadFile = File(..., description="Video to analyse"),
) -> FileResponse:
    """Return the video with its real-time YUV histogram on the right (MP4, H.264).

    The panel has three separate plots, from top to bottom: Y, U and V. The output
    has the height of the input and is wider by half of that height.
    """
    workdir = tempfile.mkdtemp(prefix="s2_histogram_")
    cleanup = BackgroundTask(shutil.rmtree, workdir, ignore_errors=True)
    try:
        input_path = _save_upload(video, workdir)
        output_path = str(Path(workdir) / "output.mp4")
        draw_histogram(input_path, output_path)
    except FFmpegError as exc:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=f"FFmpeg error: {exc.stderr}") from exc

    stem = Path(video.filename or "video").stem
    return FileResponse(
        output_path,
        media_type="video/mp4",
        filename=f"{stem}_histogram.mp4",
        background=cleanup,  # delete the temp folder after sending the file
    )


@app.post("/gop")
def explore_gop(
    video: UploadFile = File(..., description="Video to analyse"),
) -> dict[str, Any]:
    """Return the type (I, P, B) and size in bytes of every frame, with statistics.

    Frames are in display order. The statistics are the number of frames and the
    average size of each type, and the total size of the video frames.
    """
    workdir = tempfile.mkdtemp(prefix="s2_gop_")
    try:
        return get_gop(_save_upload(video, workdir))
    except FFmpegError as exc:
        raise HTTPException(status_code=400, detail=f"FFmpeg error: {exc.stderr}") from exc
    finally:  # only JSON is returned, so the file can be deleted right away
        shutil.rmtree(workdir, ignore_errors=True)


@app.post("/thumbnail", response_class=FileResponse)
def create_thumbnail(
    video: UploadFile = File(..., description="Video to take the frame from"),
    timestamp: float = Form(
        1.0, ge=0, allow_inf_nan=False, description="Position of the frame in seconds"
    ),
) -> FileResponse:
    """Return the frame at ``timestamp`` seconds as a JPEG with the video's size.

    A negative timestamp or one after the end of the video returns 422.
    """
    workdir = tempfile.mkdtemp(prefix="s2_thumbnail_")
    cleanup = BackgroundTask(shutil.rmtree, workdir, ignore_errors=True)
    try:
        input_path = _save_upload(video, workdir)
        output_path = str(Path(workdir) / "output.jpg")
        extract_thumbnail(input_path, output_path, timestamp)
    except TimestampError as exc:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FFmpegError as exc:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=f"FFmpeg error: {exc.stderr}") from exc

    stem = Path(video.filename or "video").stem
    return FileResponse(
        output_path,
        media_type="image/jpeg",
        filename=f"{stem}_thumbnail.jpg",
        background=cleanup,  # delete the temp folder after sending the file
    )
