# Exercise 10 — AI as Attacker: API Security Review

## Scope and safety

This review targets only the local Practice 1 application and its own test client. It does not send stress traffic to a public or third-party service. The reproducible probes below are added as regression tests in `tests/test_api.py`; they must be run locally with `docker compose run --rm api pytest` to record actual pass/fail results. No test run or live deployment attack was performed while preparing this document.

## Attack review

| Attack | Did it work? / current finding | Fix or decision |
|---|---|---|
| Upload a file larger than 10 MiB to an image endpoint. | **Expected to be blocked by existing route logic; test added, not run here.** The handler reads at most `MAX_UPLOAD_BYTES + 1` and returns 413 if the limit is exceeded. Multipart parsing may already spool the request before the route reads the file, so this is not a complete transport-level request-size limit. | Added `test_upload_over_10_mib_is_rejected`. For internet-facing deployment, enforce a request-body limit at the reverse proxy/ASGI server too, since the current route cap alone does not guarantee bounded multipart parser work. |
| Send a corrupt or non-image file while claiming it is PNG. | **Rejected by existing decoder; regression test already existed.** `load_image` maps invalid PNG/JPEG data to `ImageProcessingError`, and the route returns 400. | Kept decoder validation and the API regression test for invalid content. MIME type and filename are not trusted as proof of image format. |
| Send a small compressed image declaring enormous dimensions (decompression/pixel bomb). | **Potential resource exhaustion found in review.** The byte-size cap alone does not bound decoded image memory. | Added `MAX_IMAGE_PIXELS = 16,777,216` and reject dimensions before calling Pillow's `load()`. Added a crafted-header regression test that does not allocate the claimed pixel array. |
| Upload a multipart filename such as `../../etc/passwd`. | **No path traversal found in the API.** The API processes uploaded bytes and does not use the submitted filename as a filesystem path. The FFmpeg bridge accepts generated UUID filenames only, constrained by a strict regular expression. | Added a test showing a traversal-like filename is treated as metadata while valid image bytes are processed. Kept the FFmpeg allowlist validation. |
| Send invalid resize dimensions or unsupported enum values. | **Rejected by existing request validation.** FastAPI limits output width/height to 1–4096 and validates subsampling choices. | Kept the Pydantic/FastAPI constraints and existing negative tests. |
| Send 100 simultaneous lightweight health requests. | **Probe added, not run here.** The test makes 100 in-process requests with 20 workers; it checks basic concurrent handling only and does not establish a production capacity or denial-of-service threshold. | Added `test_one_hundred_parallel_health_requests_complete`. Production concurrency/rate limiting should be set at the ingress or deployment layer based on measured capacity, not an arbitrary hard-coded request count in this learning API. |
| Send a huge number of concurrent large image uploads. | **Not attempted against a running server.** This can consume CPU, memory, and temporary disk even when individual files are capped. | Do not use the in-process 100-health-request test as a load test. For deployment, use proxy request-size limits, worker/concurrency limits, rate limiting, and resource quotas; run controlled load tests only against an isolated local instance. |

## Changes made

- Bound decoded image dimensions to 16,777,216 pixels before pixel data is loaded. At RGB output, that is approximately 48 MiB of raw pixel data before temporary processing buffers.
- Added regression tests for an over-limit upload, an oversized-dimension PNG header, a traversal-like upload filename, and 100 parallel health requests.
- Preserved validation for corrupt images, dimensions, and allowed image formats.
- No production rate limiter was added: the safe threshold depends on the deployment and this API is currently a local Compose learning project.

## Run the probes locally

From `practice1/`:

```bash
docker compose run --rm api pytest
```

Record the actual outcome here after running it:

- Test command/result: **Not run in this authoring environment; run locally and record the result.**
- Fix commit: [Exercise 10 API hardening and attack regression tests](https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran/commit/PENDING)

## Limitations

- The API's 10 MiB per-file read cap is not equivalent to an ingress-level cap: multipart parsing can consume/spool request bytes before endpoint code runs. Put an explicit request-body limit at the reverse proxy or ASGI server for public deployment.
- The 100-request regression probe is functional concurrency coverage, not a denial-of-service benchmark.
- The FFmpeg bridge's filename allowlist protects the shared-volume path from attacker-supplied traversal names, but the service should remain private to the Compose network and not be published directly to the host.
