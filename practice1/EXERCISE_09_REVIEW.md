# Exercise 9 — AI Review of the Infrastructure

## Scope and review outcome

Reviewed `practice1/Dockerfile`, `practice1/exercise_02_ffmpeg/Dockerfile`, `practice1/exercise_02_ffmpeg/Dockerfile.service`, and `practice1/docker-compose.yml`.

Applied/retained improvements:

- Both API and FFmpeg images run their application processes as UID/GID 10001, not root.
- Compose uses `init: true` for both services.
- The API Dockerfile installs dependencies before copying application code, preserving dependency-layer caching.
- Build contexts exclude common Python caches and virtual environments.
- Compose keeps the API and FFmpeg bridge separate and uses a named shared volume. The FFmpeg bridge is not published on a host port.
- Exercise 2 now has a standalone FFmpeg CLI image. Compose uses a separate `Dockerfile.service` for the HTTP bridge, so the two container roles are explicit.

Alpine was not selected because the API depends on native scientific Python packages. Secrets are not relevant to the current configuration because it contains no credentials. A read-only root filesystem and splitting test dependencies from runtime dependencies remain possible follow-up hardening, but need their own runtime verification.

## Image-size measurements

**Not measured in this GitHub editing environment.** Image size depends on the local Docker engine, architecture, and package indexes; values must be captured from actual builds. Do not report estimates as measurements. The table is intentionally marked incomplete until these commands are run.

To compare the API and Compose bridge before and after the infrastructure changes, use the parent revision as the baseline and the current checkout as the updated version. Run from the repository root:

```bash
# Baseline source from immediately before the current infrastructure/attack-hardening commit.
git worktree add --detach /tmp/practice1-before 94c84f7c923760ff47379a1b7f6750b61160d0f2

docker build -t practice1-api:before -f /tmp/practice1-before/practice1/Dockerfile /tmp/practice1-before/practice1
docker build -t practice1-ffmpeg-bridge:before -f /tmp/practice1-before/practice1/exercise_02_ffmpeg/Dockerfile /tmp/practice1-before/practice1/exercise_02_ffmpeg

docker build -t practice1-api:after -f practice1/Dockerfile practice1
docker build -t practice1-ffmpeg-bridge:after -f practice1/exercise_02_ffmpeg/Dockerfile.service practice1/exercise_02_ffmpeg

docker image inspect practice1-api:before practice1-api:after practice1-ffmpeg-bridge:before practice1-ffmpeg-bridge:after --format '{{.RepoTags}} {{.Size}} bytes'
```

Record the printed sizes here after running the commands. The CLI-only Exercise 2 image has a different purpose from the Compose bridge and should be measured separately, not treated as an apples-to-apples before/after comparison:

```bash
docker build -t practice1-ffmpeg-cli -f practice1/exercise_02_ffmpeg/Dockerfile practice1/exercise_02_ffmpeg
docker image inspect practice1-ffmpeg-cli --format '{{.RepoTags}} {{.Size}} bytes'
```

| Image comparison | Before | After | Change |
|---|---:|---:|---:|
| API | Not measured locally | Not measured locally | Not measured |
| Compose FFmpeg bridge | Not measured locally | Not measured locally | Not measured |
| Standalone FFmpeg CLI | Not applicable (newly separated role) | Not measured locally | Not applicable |

## Verification

After building, verify the Compose stack and tests from `practice1/`:

```bash
docker compose build
docker compose up -d
docker compose ps
curl -fS http://localhost:8000/health
docker compose run --rm api pytest
docker compose down
```

Also verify the standalone CLI image as described in `exercise_02_ffmpeg/README.md`. These runtime checks and the image-size measurements still need to be run on a machine with Docker; this document does not claim they were run here.
