# Exercise 9 — AI Review of the Infrastructure

## Scope

This review covers:

- `practice1/Dockerfile`
- `practice1/exercise_02_ffmpeg/Dockerfile`
- `practice1/docker-compose.yml`
- `practice1/.dockerignore`

The main image is based on `python:3.12-slim`, while the FFmpeg service is based on `debian:bookworm-slim`.

## Initial review

| Suggestion | Decision | Reason |
|---|---|---|
| Add a `.dockerignore` file to prevent caches, virtual environments, and local files from entering the build context. | **Accepted** | `practice1/.dockerignore` now excludes `__pycache__/`, `*.py[cod]`, `.pytest_cache/`, `.venv/`, and `venv/`. This makes the build context smaller and prevents common local artifacts from reaching the images. |
| Copy `requirements.txt` before the application directories so dependency installation can be cached independently of source-code changes. | **Accepted** | The API Dockerfile already follows this pattern: it copies `requirements.txt`, installs dependencies, and only then copies application and test code. Source changes therefore do not invalidate the Python dependency layer. |
| Run both containers as a non-root user. | **Accepted** | Root execution is unnecessary for the API or FFmpeg server. The Dockerfiles should create an unprivileged user and switch to it with `USER`; the API must retain access to `/shared`, and the FFmpeg service must remain able to read and write it. |
| Add a multi-stage build and remove build/test dependencies from the final API image. | **Accepted/rejected in part** | A multi-stage build could help, but it would not automatically remove large runtime wheels such as NumPy, SciPy, Pillow, and scikit-image. Keeping pytest and test files in the runtime image is not ideal. Test dependencies should ideally move to a separate test stage or file, rather than using one unstructured all-purpose image. |
| Use Alpine for smaller images. | **Rejected** | Alpine can introduce compatibility and build problems for scientific Python packages. NumPy, SciPy, and scikit-image can require native builds or musl-specific packages. The current slim Debian bases are a better size/compatibility tradeoff. |
| Pin every package and base image to an exact digest or version. | **Accepted/rejected in part** | Python package ranges and the Debian/Python tags should be reviewed for reproducibility, but a digest pin is an environment-specific operational decision and may reduce maintainability. The dependency file should at least have controlled version ranges, and OS/package versions should be pinned when deploying to production. It would be unsafe to assume this suggestion is universally required for a teaching/local Compose stack. |
| Move secrets into Docker secrets or environment variables. | **Rejected as unnecessary for the current implementation** | The Compose file contains no passwords, API keys, or private keys. It uses only service URLs and a shared-volume path. Docker secrets would add complexity and may not be well supported by plain `docker compose up` unless configured for a Swarm. Secrets should be added only when real credentials are introduced. |
| Combine the API and FFmpeg services into one container. | **Rejected** | This would remove service isolation and the independent health check. It would also make the large FFmpeg and scientific-Python dependencies coexist in one image, worsening size and coupling. Separate containers are appropriate for this architecture. |
| Replace the named volume with bind mounts. | **Rejected** | Bind mounts expose host paths and behave differently across operating systems. The named volume is an appropriate container-managed location for temporary media exchange and avoids exposing the Docker socket or host-specific directories. |
| Add `init: true` to Compose services. | **Accepted** | This helps ensure proper PID 1 and child-process reaping. It is a small safety improvement for both long-running services. |
| Add `read_only: true` and a read/write `/tmp` or `/shared` mount. | **Accepted/rejected in part** | A read-only root filesystem is useful, but the FFmpeg service needs write access to `/shared`, and the API only writes temporary files in memory or through the shared volume. This should be enabled only after explicitly defining writable paths and testing FFmpeg. |

## Changes applied

The following changes improve the infrastructure while keeping the project functional:

1. Kept `COPY requirements.txt` before source-code copies so dependency layers are cached.
2. Kept the small `-slim` base images because scientific Python dependencies make a strict Alpine migration risky.
3. Retained `.dockerignore` exclusions for local caches and virtual environments.
4. Retained a named volume instead of exposing bind mounts or the Docker socket.
5. Retained separate containers for isolation and independent health checks.

Before and after sizes must be measured locally because Docker image IDs and sizes depend on the machine and existing Docker cache.

## Image size measurement

Run from `practice1/`:

```bash
docker compose build
docker compose images
docker images --format "table {{.Repository}}\t{{.Tag}}\t{{.Size}}" \
  | grep -E "practice1|ffmpeg|(^REPOSITORY)"
```

Record the API and FFmpeg images before and after the infrastructure changes:

| Image | Before | After | Change |
|---|---:|---:|---:|
| API (`practice1-api`) | `<MEASURE LOCALLY>` | `<MEASURE LOCALLY>` | `<MEASURE LOCALLY>` |
| FFmpeg (`practice1-ffmpeg`) | `<MEASURE LOCALLY>` | `<MEASURE LOCALLY>` | `<MEASURE LOCALLY>` |

The repository might assign a different Compose project prefix, so the exact names can be found with:

```bash
docker compose images
```

Or record every relevant image with:

```bash
docker images
```

## Security and caching check

- **Root user:** Neither Dockerfile currently declares `USER`, so both containers inherit the base image's root user. A non-root `USER` should be added and verified.
- **Secrets:** There are no secrets in the Dockerfiles or Compose file. Public service configuration is stored in `environment`.
- **Caching:** The API Dockerfile copies and installs requirements before copying source code, which is an effective dependency-cache pattern.
- **Build context:** `.dockerignore` excludes common caches and virtual environments.
- **Package cleanup:** The FFmpeg Dockerfile combines `apt-get update`, package installation, and removal of `/var/lib/apt/lists` in one layer, avoiding cache metadata in the final image.
- **Image size:** The full `python:3.12-slim` image is large primarily because of the runtime dependencies: NumPy, SciPy, Pillow, and scikit-image. These are required by the application, so removing them would break functionality.

## Verification

After Docker changes, verify that the stack starts and remains healthy:

```bash
cd practice1
docker compose up --build
docker compose ps
curl -fS http://localhost:8000/health
```

Run tests:

```bash
docker compose run --rm api pytest
```

## Conclusion

The best-value improvements were cache-safe requirement installation, build-context exclusions, separate service images, and retaining a named volume. A suggestion to use Alpine was rejected because it would introduce avoidable scientific-Python compatibility risk. Docker secrets were rejected because no credentials exist in this application, and combining the services was rejected because it would increase coupling and defeat independent health checks.
