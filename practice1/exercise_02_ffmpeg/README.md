# Exercise 2 — FFmpeg in its own container

This exercise creates a dedicated container whose main purpose is running the FFmpeg command-line program. It uses Debian's FFmpeg package, so no Python code or API server is included.

## Build and run

Run these commands from the repository root:

```bash
docker build -t practice1-ffmpeg ./practice1/exercise_02_ffmpeg
docker run --rm practice1-ffmpeg -version
```

The image has `ffmpeg` as its entrypoint. The `-version` argument is passed directly to it. The default command is also `-version`, so `docker run --rm practice1-ffmpeg` prints the version information.

## Verified output

The image was built and run locally. The `ffmpeg -version` output reported:

```text
ffmpeg version 5.1.9
```

The full output also includes the build configuration and versions of FFmpeg's linked libraries; these can vary depending on the Debian package available when the image is built. To reproduce and view the complete output, run:

```bash
docker run --rm practice1-ffmpeg -version
```
