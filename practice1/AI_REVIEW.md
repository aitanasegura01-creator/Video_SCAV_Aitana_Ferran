# Exercise 9 — AI review of the infrastructure

Reviewed: `Dockerfile`, `exercise_02_ffmpeg/Dockerfile`, `exercise_02_ffmpeg/Dockerfile.service`, `docker-compose.yml` and `.dockerignore`.

## Suggestions and decisions

| Suggestion | Decision | Why |
|---|---|---|
| Add `.dockerignore` | Accepted | Keeps caches and virtual environments out of the build context. |
| Copy `requirements.txt` before the source | Accepted (already done) | The dependency layer stays cached when only source code changes. |
| Run the containers as non-root | Accepted | Neither service needs root. Both use UID/GID 10001 so they can share the volume. |
| Add `init: true` in Compose | Accepted | Proper signal handling and reaping of child processes. |
| Separate the FFmpeg CLI image from the HTTP bridge | Accepted | Exercise 2 asks for a container whose only job is FFmpeg; the bridge also needs Python. |
| Multi-stage build without test dependencies | Rejected for now | Exercise 7 runs `docker compose run api pytest` in this image. A separate test target would be a possible improvement. |
| Use Alpine | Rejected | Scientific Python packages can be hard to install on musl; `slim` is safer. |
| Pin every image by digest | Rejected for now | Better reproducibility, but digests need regular maintenance, which is not justified for this local project. |
| Use Docker secrets | Rejected | The project has no passwords, keys or tokens. |
| Merge API and FFmpeg into one container | Rejected | Loses isolation and the independent health check, and contradicts exercises 2 and 5. |
| Bind mounts instead of the named volume | Rejected | They expose host paths and behave differently between operating systems. |
| Read-only root filesystem | Rejected for now | Needs explicit writable paths (`/shared`, temporary upload files) and its own testing. |

## Image sizes (`docker images`)

Measured in Codespaces on 3 December 2026 ([output](evidence/image-sizes.txt)). "Before" is commit `6b95c2d`; "after" is commit `264fad9`.

| Image | Before | After |
|---|---:|---:|
| API | 664 MB | 664 MB |
| FFmpeg bridge | 814 MB | 814 MB |
| FFmpeg CLI | did not exist as a separate image | 763 MB |

The sizes of the two services did not change at this precision. That is expected: the accepted changes target security and process handling (non-root user, `init`), and none of them removes packages. The suggestions aimed at size (Alpine, multi-stage without test dependencies) were not applied, for the reasons above.

## Verification

- `docker compose up` started both services, FFmpeg reported healthy and `/ffmpeg/resize` returned HTTP 200 ([output](evidence/compose.txt)).
- `docker compose run --rm api pytest`: 47 passed, 97.60% coverage ([output](evidence/coverage.txt)).
