# Exercise 2 — FFmpeg in its own container

This Dockerfile builds a dedicated image whose entrypoint is the FFmpeg CLI. The separate `Dockerfile.service` is used by Compose for the HTTP bridge that Exercise 5 needs; it does not change the standalone Exercise 2 image.

## Build and verify

From the repository root:

```bash
docker build -t practice1-ffmpeg-cli -f practice1/exercise_02_ffmpeg/Dockerfile practice1/exercise_02_ffmpeg
docker run --rm practice1-ffmpeg-cli -version
```

The Dockerfile defaults to `ffmpeg -version`, and arguments after the image name are passed directly to FFmpeg. To save the complete output as evidence:

```bash
docker run --rm practice1-ffmpeg-cli -version 2>&1 | tee practice1/evidence/ffmpeg-version.txt
```

The exact version and build configuration depend on the Debian package available at build time. Record the output produced by your own Docker build rather than relying on a version string copied from another environment.

## Compose service

Exercise 5 builds the companion HTTP bridge with `Dockerfile.service`. That service accepts bounded resize metadata from the API, reads and writes image files in the Compose shared volume, and invokes FFmpeg. It is intentionally a different image role from the standalone CLI container above.
