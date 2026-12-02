# Exercise 9 — AI Review of the Infrastructure

## Scope

This review covers:

- `practice1/Dockerfile`
- `practice1/exercise_02_ffmpeg/Dockerfile`
- `practice1/docker-compose.yml`
- `practice1/.dockerignore`

The API uses `python:3.12-slim`; the FFmpeg service uses `debian:bookworm-slim`.

## AI suggestions and decisions

| Suggestion | Decision | Why |
|---|---|---|
| Exclude caches, virtual environments, and local artifacts from the build context. | **Accepted** | `.dockerignore` excludes Python bytecode/cache directories, pytest cache, and virtual environments, reducing context transfer and avoiding copying local artifacts into the build. |
| Copy `requirements.txt` and install dependencies before copying source code. | **Accepted — already implemented** | The API Dockerfile has this order, so application-code changes do not invalidate the dependency-install layer. |
| Run the API and FFmpeg application as non-root. | **Accepted and applied** | Both images now create an unprivileged account with UID/GID 10001 and switch to it using `USER 10001:10001`. The matching IDs allow both services to access files created in the shared named volume. |
| Add `init: true` to each Compose service. | **Accepted and applied** | Compose now uses a small init process to help reap child processes and forward signals correctly. |
| Use Alpine to reduce image size. | **Rejected** | The API depends on NumPy, SciPy, Pillow, and scikit-image. Alpine's musl environment can introduce native-wheel compatibility issues or require compiling scientific dependencies. Debian slim is a more predictable size/compatibility tradeoff here. |
| Add a multi-stage build and remove test dependencies from the runtime image. | **Partially accepted; deferred** | Separating test dependencies and test files from the production runtime image would be beneficial for a production deployment. This educational Compose setup uses the API image to run its test suite, so removing those dependencies now would break the documented `docker compose run --rm api pytest` workflow. A dedicated test stage/image is a better follow-up than removing test tooling without replacing that workflow. |
| Pin every package and base image to an exact version or digest. | **Partially accepted; deferred** | Reproducible production deployments should pin dependencies and image digests. Exact digests create update-maintenance work and are not necessary for this local exercise. The existing Python requirements have some version ranges, but not every package is fully locked; that limitation should be addressed before production use. |
| Add Docker secrets or move configuration to secrets. | **Rejected for this application** | Compose has no credentials, passwords, API keys, or private keys to protect. The environment entries are non-secret service configuration. Introducing a secrets mechanism without a secret adds complexity; use it if credentials are added later. |
| Combine API and FFmpeg in one container. | **Rejected** | Separate services preserve isolation and independent health checks. Combining them would couple the deployments and put the scientific Python and FFmpeg dependency sets into one runtime image. |
| Replace the named shared volume with a bind mount. | **Rejected** | The named volume is portable across developer machines and avoids exposing host paths. The two services need the shared volume for media exchange. |
| Make the container root filesystems read-only. | **Deferred** | This is a useful hardening step, but it requires confirming all writable locations and FFmpeg temporary-file behavior. It should be implemented and tested as a separate change rather than enabling it blindly. |

## Changes applied

- Preserved the dependency-first copy order in the API Dockerfile for layer caching.
- Kept Debian slim bases instead of switching scientific Python dependencies to Alpine.
- Kept the `.dockerignore` exclusions for generated caches and virtual environments.
- Added non-root users to both Dockerfiles. Both use UID/GID 10001 so the API and FFmpeg service can share files.
- Added `init: true` to both Compose services.
- Kept the services separate and retained the named media volume.
- Did not add secrets because the current configuration contains no credentials.

### Shared volume note

The FFmpeg image creates `/shared` owned by UID/GID 10001. A brand-new Compose named volume is initialized from that directory. If you already have a volume created by the previous root-running image, its existing ownership may prevent the non-root services from writing. For this development project, after preserving any files you need, recreate that generated volume with `docker compose down -v` and then rebuild. **This removes the Compose volume and its contents.**

## Image-size measurements

Image sizes depend on the Docker engine, platform, and built image. They cannot be measured from GitHub source alone, and no local Docker build was available when this review was written. No measurements are invented here. Fill in the results from the commands below on the machine used for the exercise.

From `practice1/`, capture the original images before rebuilding the updated Dockerfiles (for example, from the parent revision), then capture the updated images:

```bash
docker compose build
docker compose images
docker images --format 'table {{.Repository}}\t{{.Tag}}\t{{.Size}}'
```

Record the actual sizes shown by Docker:

| Image | Before | After | Change |
|---|---:|---:|---:|
| API | Pending local measurement | Pending local measurement | Pending local measurement |
| FFmpeg | Pending local measurement | Pending local measurement | Pending local measurement |

The non-root account and Compose `init` changes should have little effect on image size, but the actual difference must be measured rather than estimated. The additional image size is dominated by the application dependencies (API) and FFmpeg/OS packages (FFmpeg). `docker compose images` provides the Compose service images; use `docker images` to check image tags and sizes directly.

## Verification checklist

Run locally after rebuilding:

```bash
cd practice1
docker compose build
docker compose up -d
docker compose ps
curl -fS http://localhost:8000/health
docker compose run --rm api pytest
docker compose down
```

Expected health response: `{"status":"ok"}`. Record whether the test command passes after running it; this document does not claim a local test run that has not been performed.

## Conclusion

The non-root change and Compose init processes were accepted and applied. Alpine was rejected because of the scientific Python dependencies, and secrets were rejected because there are no credentials to manage. The two containers remain separate and continue to share a named volume. Actual before/after image sizes and local verification results remain to be filled in after running the commands above.
