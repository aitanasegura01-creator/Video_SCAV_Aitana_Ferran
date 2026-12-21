"""Exercise: show the YUV histogram next to the video with FFmpeg."""

from services.ffmpeg import FFmpegError, probe_json, run_ffmpeg

# 8-bit YUV formats. The histogram is computed in one of these, so RGB, gray and
# 10-bit videos also give three plots (Y, U, V) with 256 levels.
YUV_FORMATS = "yuv420p|yuv422p|yuv444p|yuvj420p|yuvj422p|yuvj444p"


def _label(text: str, position: int) -> str:
    """Return a drawtext filter naming one of the three stacked plots (0 = top)."""
    return f"drawtext=text={text}:x=h/60:y=h*{position}/3+h/60:fontsize=h/18:fontcolor=white"


FILTER_GRAPH = ";".join([
    # H.264 yuv420p needs even dimensions. V (not v) ignores audio cover images.
    "[0:V:0]pad=ceil(iw/2)*2:ceil(ih/2)*2,split=2[video][copy]",
    # stack: one plot per component, from top to bottom Y, U and V
    f"[copy]format={YUV_FORMATS},histogram=display_mode=stack:colors_mode=coloronblack[hist]",
    # hstack needs equal heights: the panel gets the video height and half of it as width
    # (area: with small videos, neighbor skips levels and thin bars disappear)
    "[hist][video]scale2ref=w=trunc(ih/4)*2:h=ih:flags=area[scaled][original]",
    f"[scaled]{_label('Y', 0)},{_label('U', 1)},{_label('V', 2)}[panel]",
    "[original][panel]hstack,format=yuv420p[out]",
])


def check_is_video(path: str) -> None:
    """Raise ``FFmpegError`` if the file is an image, a text or has no video track.

    FFmpeg can open images and .txt files as if they were videos.
    """
    info = probe_json(path)
    format_name = info["format"]["format_name"]
    if format_name in ("image2", "tty") or format_name.endswith("_pipe"):
        raise FFmpegError(f"the file is not a video (format {format_name!r})")
    has_video = any(
        stream.get("codec_type") == "video"
        and not stream.get("disposition", {}).get("attached_pic")  # cover image
        for stream in info["streams"]
    )
    if not has_video:
        raise FFmpegError("the file has no video track")


def draw_histogram(input_path: str, output_path: str) -> None:
    """Write an H.264 MP4 with the video and, on its right, its YUV histogram.

    The histogram is computed for every frame. Each plot is scaled to its own
    maximum, so heights cannot be compared between Y, U and V. Audio is copied.
    """
    check_is_video(input_path)
    run_ffmpeg([
        "-i", input_path,
        "-filter_complex", FILTER_GRAPH,
        "-map", "[out]", "-map", "0:a?",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-c:a", "copy", "-movflags", "+faststart",
        output_path,
    ])
