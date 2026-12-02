# Exercise 5 — Docker Compose: API + FFmpeg

## Run both containers

From `practice1/` run:

```bash
docker compose up --build
```

The API is available at <http://localhost:8000/docs>. Exercise 5's `POST /ffmpeg/resize` accepts an image plus `width` and `height` multipart fields and returns a PNG. The API validates the upload, writes a generated safe filename into the named volume `practice1_shared`, and sends only bounded job metadata to the private FFmpeg bridge over the Compose network.

To stop the services, press `Ctrl+C`, then run `docker compose down` from `practice1/`.

## Communication design

The API and FFmpeg service exchange the image bytes through the Compose named volume `practice1_shared`; a small HTTP request on the private Compose network carries the generated filenames and resize dimensions. This avoids sending image bytes through the metadata endpoint and keeps the FFmpeg bridge unpublished to the host. The volume is shared only by these two services, and generated filenames are validated by the bridge before they are used. This is the implementation rationale; the assignment asks for the final justification paragraph to be written in the student's own words, so rewrite this explanation personally before submission.

The Compose FFmpeg service uses `Dockerfile.service`. The standalone FFmpeg CLI container for Exercise 2 uses `Dockerfile` and can be verified independently using the commands in `exercise_02_ffmpeg/README.md`.
