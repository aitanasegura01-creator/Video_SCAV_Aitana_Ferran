"""Exercise 5: package the H.264 ladder as an HLS stream for adaptive playback."""

from pathlib import Path
from typing import Any

from services.ffmpeg import FFmpegError, StepCallback, probe_json, run_ffmpeg
from services.ladder import KEYFRAME_INTERVAL, build_ladder

MASTER_PLAYLIST = "master.m3u8"

# Start of the H.264 codec string: profile and constraint flags in hexadecimal. The level goes
# after it. See RFC 6381, section 3.3: https://www.rfc-editor.org/rfc/rfc6381#section-3.3
H264_PROFILES = {"Constrained Baseline": "42C0", "Main": "4D40", "High": "6400"}
AAC_LC_CODEC = "mp4a.40.2"

# Part of the progress that is encoding the ladder. The rest is packaging, which is only a copy.
LADDER_SHARE = 0.95


def _package_rendition(input_path: str, output_dir: Path, name: str) -> Path:
    """Split an MP4 into .ts segments without encoding, and return its variant playlist.

    FFmpeg can only cut at keyframes, so the segments have the keyframe interval of the ladder.
    """
    playlist = output_dir / f"{name}.m3u8"
    run_ffmpeg([
        "-i", input_path,
        "-c", "copy",
        "-f", "hls",
        "-hls_time", str(KEYFRAME_INTERVAL),
        "-hls_playlist_type", "vod",
        "-hls_flags", "independent_segments",  # every segment starts with a keyframe
        "-hls_segment_filename", str(output_dir / f"{name}_%03d.ts"),
        str(playlist),
    ])
    return playlist


def _read_segments(playlist: Path) -> list[tuple[float, int]]:
    """Return the duration (s) and the size (bytes) of each segment of a variant playlist."""
    segments = []
    duration = 0.0
    for line in playlist.read_text().splitlines():
        if line.startswith("#EXTINF:"):  # "#EXTINF:<duration>,": it describes the next line
            duration = float(line.removeprefix("#EXTINF:").split(",")[0])
        elif line and not line.startswith("#"):
            segments.append((duration, (playlist.parent / line).stat().st_size))
    return segments


def _get_peak_bitrate(segments: list[tuple[float, int]]) -> float:
    """Return the largest bitrate (bit/s) of the groups of segments that HLS considers."""
    # The longest segment, and not the rounded #EXT-X-TARGETDURATION, so there is always at
    # least one valid group, also in clips shorter than a second.
    target = max(duration for duration, _ in segments)
    peak = 0.0
    for start in range(len(segments)):
        group_duration, group_size = 0.0, 0
        for duration, size in segments[start:]:
            group_duration += duration
            group_size += size
            if group_duration > 1.5 * target:
                break
            if group_duration >= 0.5 * target:
                peak = max(peak, group_size * 8 / group_duration)
    return peak


def get_bandwidth(segments: list[tuple[float, int]]) -> tuple[int, int]:
    """Return the peak and the average bitrate (bit/s) of a list of (duration, size).

    They are measured in the real segments, so they include the audio and the .ts overhead,
    which the target bitrate of the ladder does not. The peak is the one that HLS defines for
    BANDWIDTH: the largest bitrate of any group of consecutive segments that lasts between 0.5
    and 1.5 times the target duration. A very short last segment is not a peak by itself.
    See https://www.rfc-editor.org/rfc/rfc8216#section-4.1
    """
    total_duration = sum(duration for duration, _ in segments)
    if total_duration <= 0:
        raise FFmpegError("the video is too short to be segmented")
    average = sum(size for _, size in segments) * 8 / total_duration
    return round(_get_peak_bitrate(segments)), round(average)


def _get_codecs(path: str) -> str | None:
    """Return the CODECS value of a rendition, or ``None`` if its profile is not known."""
    streams = {stream["codec_type"]: stream for stream in probe_json(path)["streams"]}
    video = streams["video"]
    if video.get("profile") not in H264_PROFILES:
        return None  # the attribute is optional: better without it than wrong
    codecs = f"avc1.{H264_PROFILES[video['profile']]}{video['level']:02X}"
    return f"{codecs},{AAC_LC_CODEC}" if "audio" in streams else codecs


def build_master_playlist(renditions: list[dict[str, Any]]) -> str:
    """Return the text of the master playlist, with one variant per rendition."""
    lines = ["#EXTM3U", "#EXT-X-VERSION:6", "#EXT-X-INDEPENDENT-SEGMENTS"]
    for rendition in renditions:
        attributes = [
            f"BANDWIDTH={rendition['bandwidth']}",
            f"AVERAGE-BANDWIDTH={rendition['average_bandwidth']}",
            f"RESOLUTION={rendition['width']}x{rendition['height']}",
        ]
        if rendition["codecs"]:
            attributes.append(f'CODECS="{rendition["codecs"]}"')
        lines += [f"#EXT-X-STREAM-INF:{','.join(attributes)}", rendition["playlist"]]
    return "\n".join(lines) + "\n"


def build_hls(
    input_path: str,
    ladder_dir: str,
    output_dir: str,
    on_progress: StepCallback | None = None,
) -> list[dict[str, Any]]:
    """Write in ``output_dir`` the HLS stream of ``input_path`` and describe its renditions.

    The MP4 files of the ladder are written in ``ladder_dir`` and are not needed afterwards.
    ``output_dir`` gets ``master.m3u8`` and, for each rendition, ``<name>.m3u8`` and its
    segments ``<name>_000.ts``, ``<name>_001.ts``... Both folders must exist.

    Each rendition has its name, size, target bitrate (kbit/s), measured bandwidths (bit/s),
    codecs, number of segments and playlist name. Raises ``FFmpegError`` if the input is not a
    video or FFmpeg fails.

    ``on_progress`` is called with the part already done, from 0 to 1, and the current step.
    """
    def report_ladder(fraction: float, step: str) -> None:
        """Report the progress of the ladder as a part of the whole work."""
        if on_progress:
            on_progress(fraction * LADDER_SHARE, step)

    # Without a callback the ladder gets None, so it runs FFmpeg without measuring anything
    rungs = build_ladder(input_path, ladder_dir, report_ladder if on_progress else None)
    renditions = []
    for index, rung in enumerate(rungs):
        if on_progress:
            on_progress(
                LADDER_SHARE + (1 - LADDER_SHARE) * index / len(rungs),
                f"Packaging {rung['name']} ({index + 1}/{len(rungs)})",
            )
        playlist = _package_rendition(rung["path"], Path(output_dir), rung["name"])
        segments = _read_segments(playlist)
        bandwidth, average_bandwidth = get_bandwidth(segments)
        renditions.append({
            "name": rung["name"],
            "width": rung["width"],
            "height": rung["height"],
            "target_bitrate_kbps": rung["target_bitrate_kbps"],
            "bandwidth": bandwidth,
            "average_bandwidth": average_bandwidth,
            "codecs": _get_codecs(rung["path"]),
            "segments": len(segments),
            "playlist": playlist.name,
        })
    (Path(output_dir) / MASTER_PLAYLIST).write_text(build_master_playlist(renditions))
    return renditions
