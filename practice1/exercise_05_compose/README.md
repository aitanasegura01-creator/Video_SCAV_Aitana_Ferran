# Exercise 5 — Docker Compose: API + FFmpeg

## Run both containers

From `practice1/` run:

```bash
docker compose up --build
```

The API is available at <http://localhost:8000/docs>. `POST /ffmpeg/resize` accepts an image plus `width` and `height` multipart fields and returns a PNG. The API validates the upload, writes a generated safe filename into the named volume `practice1_shared`, and sends only bounded job metadata to the private FFmpeg bridge over the Compose network.

To stop the services, press `Ctrl+C`, then run `docker compose down` from `practice1/`.

## Communication design

The justification paragraph is in the [main Practice 1 README](../README.md#exercise-5--communication-design-justification).

The Compose FFmpeg service uses `Dockerfile.service`. The standalone FFmpeg CLI image of Exercise 2 uses `Dockerfile`.
