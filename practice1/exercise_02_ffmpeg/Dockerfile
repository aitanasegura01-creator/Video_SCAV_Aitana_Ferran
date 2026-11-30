# Build a small image whose entrypoint is the FFmpeg command-line tool.
FROM debian:bookworm-slim

# Install FFmpeg from Debian packages and discard apt metadata to keep the
# resulting image smaller.
RUN apt-get update \
    && apt-get install --no-install-recommends --yes ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Running the container executes FFmpeg; command-line arguments are forwarded.
ENTRYPOINT ["ffmpeg"]
CMD ["-version"]
