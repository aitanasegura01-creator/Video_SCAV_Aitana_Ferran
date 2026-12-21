"""Tests for the codec benchmark, the VMAF service and the exercise 3 script."""

import json
from pathlib import Path
import sys

import pytest

# Add practice2/ to the path so tests work from the repo root or from practice2/
PRACTICE2_ROOT = Path(__file__).resolve().parents[1]
if str(PRACTICE2_ROOT) not in sys.path:
    sys.path.insert(0, str(PRACTICE2_ROOT))

from scripts import ex3_codec_wars
from services import benchmark, vmaf
from services.ffmpeg import FFmpegError, run_ffmpeg

needs_vmaf = pytest.mark.skipif(
    not vmaf.is_vmaf_available(), reason="this machine has no FFmpeg with libvmaf"
)


@pytest.fixture(scope="module")
def sample_video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a 1 s, 320x240 video with noise and audio, at 30 fps like the real one."""
    path = tmp_path_factory.mktemp("media") / "sample.mp4"
    run_ffmpeg([
        "-f", "lavfi", "-i", "testsrc=size=320x240:rate=30:duration=1,noise=alls=20:allf=t",
        "-f", "lavfi", "-i", "sine=duration=1",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac",
        str(path),
    ])
    return path


def test_run_benchmark_measures_every_codec(
    sample_video: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The four codecs are encoded for real, with coherent measures (only VMAF is mocked)."""
    compared = []

    def fake_vmaf(distorted: str, reference: str) -> float:
        """Check that the encoded file still exists and return a fixed score."""
        assert Path(distorted).stat().st_size > 0
        compared.append((Path(distorted).name, reference))
        return 90.123

    monkeypatch.setattr(benchmark, "measure_vmaf", fake_vmaf)
    results = benchmark.run_benchmark(str(sample_video), 500)

    assert [row["codec"] for row in results] == ["vp8", "vp9", "h265", "av1"]
    names = ["vp8.webm", "vp9.webm", "h265.mp4", "av1.mp4"]
    assert compared == [(name, str(sample_video)) for name in names]
    for row in results:
        assert row["target_bitrate_kbps"] == 500
        # Only VP9 needs two passes and a limit to respect the target.
        rate_control = (row["passes"], row["maxrate_kbps"], row["bufsize_kbit"])
        assert rate_control == ((2, 750, 1000) if row["codec"] == "vp9" else (1, None, None))
        assert row["encoding_time_s"] > 0
        assert row["size_mb"] == pytest.approx(row["size_bytes"] / 1e6, abs=0.001)
        # The whole file also has the audio and the container.
        assert 0 < row["video_bitrate_kbps"] < row["overall_bitrate_kbps"]
        assert row["vmaf"] == 90.12


def test_video_bitrate_matches_ffprobe(sample_video: Path) -> None:
    """The bitrate from the packets is the one that MP4 files store in the video track."""
    expected = benchmark.get_video_info(str(sample_video))["bitrate"] / 1000
    assert benchmark.get_video_bitrate(str(sample_video), 1.0) == pytest.approx(expected, rel=0.01)


def test_benchmark_invalid_video_raises(tmp_path: Path) -> None:
    """A file that is not a video raises FFmpegError."""
    path = tmp_path / "fake.mp4"
    path.write_bytes(b"this is not a video")
    with pytest.raises(FFmpegError):
        benchmark.run_benchmark(str(path), 500)


@needs_vmaf
def test_vmaf_detects_quality_loss_and_scales(sample_video: Path, tmp_path: Path) -> None:
    """A smaller, very compressed copy is accepted and scores much lower than the original."""
    bad = tmp_path / "bad.mp4"
    run_ffmpeg(["-i", str(sample_video), "-vf", "scale=160:120", "-crf", "45", str(bad)])
    same = vmaf.measure_vmaf(str(sample_video), str(sample_video))
    assert same > 90
    assert 0 <= vmaf.measure_vmaf(str(bad), str(sample_video)) < same - 20


@needs_vmaf
def test_vmaf_ignores_timestamp_rounding(sample_video: Path, tmp_path: Path) -> None:
    """The same frames with the millisecond timestamps of WebM/MKV get the same score."""
    copy = tmp_path / "copy.mkv"
    run_ffmpeg(["-i", str(sample_video), "-map", "0:v", "-c", "copy", str(copy)])
    expected = vmaf.measure_vmaf(str(sample_video), str(sample_video))
    assert vmaf.measure_vmaf(str(copy), str(sample_video)) == pytest.approx(expected, abs=0.01)


def test_vmaf_binary_comes_from_the_environment(
    sample_video: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """FFMPEG_VMAF chooses the binary, and a missing one gives a clear error."""
    monkeypatch.delenv("FFMPEG_VMAF", raising=False)
    assert vmaf.get_vmaf_binary() == "/content/ffmpeg-vmaf/ffmpeg"
    monkeypatch.setenv("FFMPEG_VMAF", "/missing/ffmpeg")
    assert not vmaf.is_vmaf_available()
    with pytest.raises(FFmpegError, match="/missing/ffmpeg not found"):
        vmaf.measure_vmaf(str(sample_video), str(sample_video))


def test_script_writes_the_evidence(
    sample_video: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The script saves the JSON, the Markdown table and the chart."""
    monkeypatch.setattr(benchmark, "measure_vmaf", lambda *_: 90.0)
    monkeypatch.setattr(ex3_codec_wars, "is_vmaf_available", lambda: True)
    monkeypatch.setenv("FFMPEG_VMAF", "ffmpeg")  # only used to read its version
    ex3_codec_wars.main(["--video", str(sample_video), "--output-dir", str(tmp_path)])

    report = json.loads((tmp_path / "ex3_codec_wars.json").read_text())
    assert report["target_bitrate_kbps"] == 1000
    assert len(report["results"]) == 4
    table = (tmp_path / "ex3_codec_wars.md").read_text()
    assert all(f"| {name} |" in table for name in ("VP8", "VP9", "H.265", "AV1"))
    assert (tmp_path / "ex3_codec_wars.png").read_bytes().startswith(b"\x89PNG")


@pytest.mark.parametrize("video_exists", [True, False])
def test_script_stops_before_encoding(
    video_exists: bool, sample_video: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A missing video or a build without libvmaf stops the script and writes nothing."""
    monkeypatch.setattr(ex3_codec_wars, "is_vmaf_available", lambda: False)
    video = sample_video if video_exists else tmp_path / "missing.mp4"
    with pytest.raises(SystemExit):
        ex3_codec_wars.main(["--video", str(video), "--output-dir", str(tmp_path / "out")])
    assert not (tmp_path / "out").exists()
