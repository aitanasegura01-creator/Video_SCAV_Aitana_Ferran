# Build a small image with FFmpeg and a minimal HTTP bridge for the API container.
FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install --no-install-recommends --yes ffmpeg python3 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY server.py /app/server.py
RUN mkdir -p /shared
VOLUME ["/shared"]
EXPOSE 8081
CMD ["python3", "/app/server.py"]
