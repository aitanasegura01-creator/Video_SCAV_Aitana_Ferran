# Practice 1 — FastAPI + Docker

This folder adds the next chapter to the SCAV project: a minimal FastAPI service packaged in a Docker container.

## What it includes

- `GET /health`, returning exactly `{"status": "ok"}`.
- FastAPI's interactive API documentation at `/docs`.
- A Dockerfile that installs the app dependencies and starts Uvicorn.
- A small automated test for the health response.

## Run with Docker

From the repository root, build and run the image:

```bash
docker build -t practice1-api ./practice1
docker run --rm --name practice1-api -p 8000:8000 practice1-api
```

Open [http://localhost:8000/docs](http://localhost:8000/docs) to see the interactive documentation served by the container. The health endpoint is at [http://localhost:8000/health](http://localhost:8000/health).

To stop the container, press `Ctrl+C` in the terminal running it.

## Run locally (without Docker)

From this directory, install dependencies and start the development server:

```bash
python -m pip install -r requirements.txt
python -m pip install pytest httpx
uvicorn app:app --reload
```

Then visit `http://127.0.0.1:8000/docs`.

## Run the test

With the development dependencies installed, run from this directory:

```bash
python -m pytest -q
```

## Required screenshot

The exercise asks for a screenshot of `/docs` served from the container. Start the Docker container using the commands above, open `http://localhost:8000/docs`, and take a screenshot while the container is running. This repository change does not include a fabricated screenshot; add your own screenshot here after verifying it locally if your instructor requires the image in the repository.
