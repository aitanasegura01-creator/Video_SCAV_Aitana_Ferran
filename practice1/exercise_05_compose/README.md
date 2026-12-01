# Exercise 5 — Docker Compose: API + FFmpeg

## Run both containers

From `practice1/` run:

```bash
docker compose up --build
```

The API is available at <http://localhost:8000/docs>. Exercise 5's `POST /ffmpeg/resize` accepts an image plus `width` and `height` as multipart form fields and returns a PNG. The API validates the upload, writes a normalized PNG into the shared `practice1_shared` volume, and calls the FFmpeg service at `http://ffmpeg:8081/resize`. The FFmpeg container runs FFmpeg against that shared file and returns the output PNG. The API removes temporary files after the response. The FFmpeg container has an internal health check, and Compose waits for it before starting the API.

To stop the services, use `Ctrl+C`, then run `docker compose down` from this directory.

## Why this design

**Personal justification — write this paragraph yourself, as required by the assignment.** Explain in your own words why the shared volume and small HTTP bridge fit this project, and mention one advantage and one trade-off. Do not submit this instruction as your justification.
