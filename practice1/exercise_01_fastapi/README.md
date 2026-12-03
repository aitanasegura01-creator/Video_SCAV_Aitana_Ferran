# Exercise 1 — FastAPI + Docker

This exercise implements a minimal FastAPI service packaged in Docker. It is kept as a snapshot of Exercise 1; the complete API is in `../app/`.

## Endpoints and documentation

- `GET /health` returns exactly `{"status": "ok"}`.
- `/docs` serves FastAPI's interactive Swagger UI.

## Build and run with Docker

Run these commands from the repository root:

```bash
docker build -t practice1-api ./practice1/exercise_01_fastapi
docker run --rm --name practice1-api -p 8000:8000 practice1-api
```

Open [http://localhost:8000/docs](http://localhost:8000/docs) and [http://localhost:8000/health](http://localhost:8000/health). Stop the container with `Ctrl+C`.

## Run locally

From this directory, install the dependencies and start the API:

```bash
python -m pip install -r requirements.txt
python -m pip install pytest httpx
uvicorn app:app --reload
```

## Test

Run from this directory:

```bash
python -m pytest -q
```

Screenshots: [`/docs`](../screenshots/ex1_docs.png) and [`/health`](../screenshots/ex1_health.png).
