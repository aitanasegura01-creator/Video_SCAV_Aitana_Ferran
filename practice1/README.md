# Practice 1 — FastAPI, Docker, and multimedia exercises

This folder contains the ten exercises for Practice 1. Exercise 1 is the FastAPI service packaged with Docker; Exercise 2 runs FFmpeg in its own container.

## Exercise 1 — FastAPI + Docker

The existing files in this folder implement `GET /health`, returning `{"status": "ok"}`, and serve the interactive API documentation at `/docs`.

From the repository root, build and run the API container:

```bash
docker build -t practice1-api ./practice1
docker run --rm --name practice1-api -p 8000:8000 practice1-api
```

Open [http://localhost:8000/docs](http://localhost:8000/docs) for Swagger UI and [http://localhost:8000/health](http://localhost:8000/health) for the health response. Stop the container with `Ctrl+C`.

For local development, from this folder install dependencies and start the server:

```bash
python -m pip install -r requirements.txt
python -m pip install pytest httpx
uvicorn app:app --reload
```

Run the API test from this folder with `python -m pytest -q`.

## Exercise 2 — FFmpeg in its own container

The Dockerfile and instructions for Exercise 2 are in [`exercise_02_ffmpeg/`](exercise_02_ffmpeg/). From the repository root:

```bash
docker build -t practice1-ffmpeg ./practice1/exercise_02_ffmpeg
docker run --rm practice1-ffmpeg -version
```

The output depends on the Debian FFmpeg package installed at build time. Run the command to capture its actual version output.

## Screenshots

Store screenshots for the practice in the `screenshots/` folder. This README intentionally does not embed or require screenshots; add them manually when ready.
