# Exercise 2 — FFmpeg in its own container

This exercise creates a dedicated container whose only main purpose is running the FFmpeg command-line program. It uses Debian's FFmpeg package, so no application server or extra programming runtime is included.

## Build and run

Run these commands from the repository root:

```bash
docker build -t practice1-ffmpeg ./practice1/exercise_02_ffmpeg
docker run --rm practice1-ffmpeg -version
```

The image has `ffmpeg` as its entrypoint. The `-version` argument is passed directly to FFmpeg. The default command is also `-version`, so `docker run --rm practice1-ffmpeg` prints the same version information.

## Verified output

Capture the complete output, rather than only the first version line:

```bash
docker run --rm practice1-ffmpeg -version 2>&1 | tee ffmpeg-version.txt
```

The output in `ffmpeg-version.txt` is environment-specific because the FFmpeg version and build configuration may vary depending on the base image and Debian package available when the image is built.

For this image, the version line has been verified as:

```text
ffmpeg version 5.1.9
```
