# Build the standalone FFmpeg CLI image for Exercise 2.
FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install --no-install-recommends --yes ffmpeg \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 ffmpeguser \
    && useradd --uid 10001 --gid ffmpeguser --create-home ffmpeguser

USER 10001:10001
ENTRYPOINT ["ffmpeg"]
CMD ["-version"]
