# Exercise 2 — FFmpeg in its own container

This exercise creates a dedicated container whose main purpose is running the FFmpeg command-line program. It uses Debian's FFmpeg package, so no Python code or API server is included.

## Build and run

Run these commands from the repository root:

```bash
docker build -t practice1-ffmpeg ./practice1/exercise_02_ffmpeg
docker run --rm practice1-ffmpeg -version
```

The image has `ffmpeg` as its entrypoint. The `-version` argument is passed directly to it. The default command is also `-version`, so `docker run --rm practice1-ffmpeg` prints the version information.

## Expected output

Docker is not available in the repository editing environment, so this output has not been run or captured here. Run the command above to see the exact installed Debian package version. The output begins with lines similar to:

```text
ffmpeg version 5.1...
built with gcc ...
configuration: ...
```

The exact version, build options, and library versions depend on the Debian package available when the image is built. Include the real terminal output in your submission if required.
