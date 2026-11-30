# AI prompts and manual changes — Exercise 2

## Prompt used

> Create the second exercise in the existing `practice1` project: a container whose only job is running FFmpeg. Use the official image or build an image with a Dockerfile, and include commands for `docker run ... ffmpeg -version`. Organize the files under a dedicated exercise 2 folder, comment the Dockerfile clearly, and document the expected version output without pretending to have run Docker.

## Changes made by hand

- The Docker image was built and run locally. The `docker run --rm practice1-ffmpeg -version` output reported FFmpeg version 5.1.9; the README records that version. Re-run the command to view the full output on the current system.
