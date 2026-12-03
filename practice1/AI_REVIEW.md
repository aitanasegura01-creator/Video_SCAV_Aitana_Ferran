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

> **PENDING:** run `bash collect_evidence.sh` and copy the values from `evidence/image-sizes.txt`.

"Before" is commit `6b95c2d` (previous to the changes); "after" is the current version.

| Image | Before | After |
|---|---:|---:|
| API | pending | pending |
| FFmpeg bridge | pending | pending |
| FFmpeg CLI | did not exist as a separate image | pending |

## Verification

> **PENDING:** `docker compose up --build`, `docker compose ps` and `docker compose run --rm api pytest`.
