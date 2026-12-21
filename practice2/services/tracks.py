"""Exercise: count and describe the tracks of an MP4 container with ffprobe."""

from typing import Any

from services.ffmpeg import FFmpegError, probe_json


def get_tracks(path: str) -> dict[str, Any]:
    """Return the number of tracks of an MP4 file and a description of each one.

    ``codec_name`` is ``None`` when ffprobe does not know the codec (e.g. the
    timecode tracks written by some cameras).
    """
    info = probe_json(path)
    # ffprobe also opens images and even .txt files, so check the container.
    # The whole MP4/MOV family shares the name "mov,mp4,m4a,3gp,3g2,mj2".
    if "mp4" not in info["format"]["format_name"].split(","):
        raise FFmpegError("the file is not an MP4 container")
    tracks = [
        {
            "index": stream["index"],
            "codec_type": stream.get("codec_type"),
            "codec_name": stream.get("codec_name"),
        }
        for stream in info["streams"]
    ]
    return {"track_count": len(tracks), "tracks": tracks}
