# Build a small image with FFmpeg and a minimal HTTP bridge for the API container.
FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install --no-install-recommends --yes ffmpeg python3 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY server.py /app/server.py

# Match the API container UID/GID and grant access to the shared media directory.
RUN groupadd --gid 10001 ffmpeguser \
    && useradd --uid 10001 --gid ffmpeguser --create-home ffmpeguser \
    && mkdir -p /shared \
    && chown -R ffmpeguser:ffmpeguser /app /shared
VOLUME ["/shared"]
USER 10001:10001

EXPOSE 8081
CMD ["python3", "/app/server.py"]
