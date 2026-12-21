"""Exercise: package a short clip with three audio tracks in one MP4 container.

Pipeline: trim the video -> export three audio files -> package everything.
"""

from pathlib import Path

from services.ffmpeg import run_ffmpeg

# Exported audio file -> FFmpeg encoding options, in the final track order.
AUDIO_EXPORTS: dict[str, list[str]] = {
    "audio_aac_mono.aac": ["-c:a", "aac", "-ac", "1"],
    "audio_mp3_stereo.mp3": ["-c:a", "libmp3lame", "-ac", "2", "-b:a", "96k"],
    "audio_ac3.ac3": ["-c:a", "ac3"],
}


def trim_video(input_path: str, clip_path: str, duration: float) -> None:
    """Step 1: keep the first ``duration`` seconds (first video + first audio).

    The streams are copied, not re-encoded: the cut starts at 0, which is
    already a keyframe. If the input is shorter, it is kept whole.
    """
    run_ffmpeg([
        "-i", input_path,
        "-t", str(duration),
        "-map", "0:V:0",  # first video stream ("V" ignores cover art)
        "-map", "0:a:0",  # first audio stream (error if there is none)
        "-c", "copy",
        clip_path,
    ])


def export_audio_files(clip_path: str, workdir: str) -> list[str]:
    """Step 2: export the clip's audio to the three files of ``AUDIO_EXPORTS``.

    Raw audio files do not store a start time, so if the audio starts later
    than the video, ``aresample`` fills the gap with silence to keep the sync.
    """
    paths = []
    for name, options in AUDIO_EXPORTS.items():
        path = str(Path(workdir) / name)
        run_ffmpeg([
            "-i", clip_path,
            "-map", "0:a:0",
            "-af", "aresample=async=1:first_pts=0",
            *options,
            path,
        ])
        paths.append(path)
    return paths


def package_tracks(clip_path: str, audio_paths: list[str], output_path: str) -> None:
    """Step 3: put the clip's video and every audio file in one MP4 (no re-encoding)."""
    inputs = ["-i", clip_path]  # input 0: video
    maps = ["-map", "0:V:0"]
    for index, path in enumerate(audio_paths, start=1):  # inputs 1, 2, 3: audio
        inputs += ["-i", path]
        maps += ["-map", f"{index}:a:0"]
    run_ffmpeg([*inputs, *maps, "-c", "copy", "-movflags", "+faststart", output_path])


def build_container(
    input_path: str, output_path: str, workdir: str, duration: float = 20
) -> None:
    """Run the whole pipeline, writing the intermediate files in ``workdir``."""
    clip_path = str(Path(workdir) / "clip.mp4")
    trim_video(input_path, clip_path, duration)
    audio_paths = export_audio_files(clip_path, workdir)
    package_tracks(clip_path, audio_paths, output_path)
