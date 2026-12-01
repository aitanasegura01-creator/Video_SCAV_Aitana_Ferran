# Exercise 5 — Docker Compose: API + FFmpeg

## Run both containers

From `practice1/` run:

```bash
docker compose up --build
```

The API is available at <http://localhost:8000/docs>. Exercise 5's `POST /ffmpeg/resize` accepts an image plus `width` and `height` as multipart form fields and returns a PNG. The API validates the upload and dimensions before asking the FFmpeg service to resize it.

To stop the services, press `Ctrl+C`, then run `docker compose down` from this directory.

## Communication design justification

For the communication design between the API and the FFmpeg container, we have employed a hybrid architecture: a shared Docker volume (`shared_media`) for file exchange, combined with a lightweight HTTP request to notify the system of an event.
The primary reason for this is efficiency; transferring large video files or images via HTTP requests between containers consumes significant bandwidth and memory.
By using a shared volume, both containers gain direct access to the same file system, making read and write operations instantaneous.
Meanwhile, we use an HTTP request (POST `/process`) solely to transmit metadata, such as the file name.
We opted against more complex alternatives—such as using message queues or executing commands directly from the API via `docker exec`—because the latter would require exposing the Docker socket, which poses a security risk. Therefore, this combination offers us a decoupled, safe and highly efficient system.
