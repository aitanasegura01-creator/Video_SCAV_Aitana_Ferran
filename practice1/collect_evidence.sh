#!/usr/bin/env bash
# Collect the evidence for exercises 2, 5, 7, 9 and 10 on a machine with Docker.
# Usage, from practice1/:  bash collect_evidence.sh
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p evidence

BEFORE_INFRA=6b95c2d   # last commit before the Exercise 9 changes
BEFORE_ATTACKS=d9dec85 # last commit before the Exercise 10 fixes of 3 Dec
WORK=$(mktemp -d)

cleanup() {
    docker compose -p p1old down -v >/dev/null 2>&1 || true
    docker compose down >/dev/null 2>&1 || true
    git worktree remove --force "$WORK/infra" >/dev/null 2>&1 || true
    git worktree remove --force "$WORK/attacks" >/dev/null 2>&1 || true
}
trap cleanup EXIT

wait_for_api() {
    for _ in $(seq 60); do
        curl -fs http://localhost:8000/health >/dev/null && return 0
        sleep 2
    done
    echo "The API did not start" >&2
    return 1
}

git worktree add --detach "$WORK/infra" "$BEFORE_INFRA"
git worktree add --detach "$WORK/attacks" "$BEFORE_ATTACKS"
docker compose down >/dev/null 2>&1 || true

echo "== Exercise 2: FFmpeg version"
docker build -t practice1-ffmpeg-cli -f exercise_02_ffmpeg/Dockerfile exercise_02_ffmpeg
docker run --rm practice1-ffmpeg-cli -version | tee evidence/ffmpeg-version.txt

echo "== Exercise 9: image sizes before and after"
docker compose -p p1old -f "$WORK/infra/practice1/docker-compose.yml" build
docker compose build
docker images --format 'table {{.Repository}}\t{{.Tag}}\t{{.Size}}' \
    | grep -E 'REPOSITORY|p1old|practice1' | tee evidence/image-sizes.txt

echo "== Exercise 7: tests and coverage"
docker compose run --rm api pytest 2>&1 | tee evidence/coverage.txt \
    || echo "TESTS FAILED: see evidence/coverage.txt"

echo "== Exercise 10: attacks before the fixes"
docker compose -p p1old -f "$WORK/attacks/practice1/docker-compose.yml" up -d --build
wait_for_api
python3 attacks/run_attacks.py | tee evidence/attacks_before.md
docker compose -p p1old -f "$WORK/attacks/practice1/docker-compose.yml" down -v

echo "== Exercises 5 and 10: current stack"
docker compose up -d --build
wait_for_api
curl -fsS -X POST http://localhost:8000/ffmpeg/resize \
    -F 'file=@screenshots/ex4_resize.png' -F width=320 -F height=240 \
    -o "$WORK/out.png" -w 'ffmpeg/resize: HTTP %{http_code}, %{size_download} bytes\n' \
    | tee evidence/compose.txt
docker compose ps | tee -a evidence/compose.txt
python3 attacks/run_attacks.py | tee evidence/attacks_after.md

echo "Done. Review practice1/evidence/, then commit it."
