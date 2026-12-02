# Exercise 10 — AI as Attacker: API Security Review

## Scope

These probes target only the local Practice 1 API and its own test client. No public or third-party service should be used for stress testing. The regression tests are in `tests/test_api.py`; they must be run locally in Docker before claiming that every attack was tried for real.

## Attack findings and evidence status

| Attack | Code-level finding / regression coverage | Status and fix |
|---|---|---|
| Upload a file larger than 10 MiB. | The API reads at most `MAX_UPLOAD_BYTES + 1` in its image routes and returns 413 when the limit is exceeded. `test_upload_over_10_mib_is_rejected` covers this. | Test exists; execution in Docker is not recorded here. Fix is the bounded read in `app/main.py`. |
| Upload corrupt bytes while claiming they are PNG. | `load_image` accepts only valid PNG/JPEG and maps decode failures to an API 400. `test_invalid_image_is_rejected_by_resize` covers this. | Test exists; execution in Docker is not recorded here. |
| Submit an image header with enormous pixel dimensions. | `load_image` checks the pixel count before decoding pixels. The configured maximum is 16,777,216 pixels. `test_image_with_excessive_pixel_dimensions_is_rejected_before_decode` covers the guard. | Guard and regression test were added in [commit 7e219128](https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran/commit/7e219128ba09729168a22a03690a9caa33080062). Run the test in Docker to verify in the target environment. |
| Upload a filename such as `../../etc/passwd`. | The API processes upload bytes and does not use the client-provided filename as a server path. `test_traversal_filename_is_not_used_as_a_server_path` covers this. The FFmpeg bridge separately allowlists generated names. | Test exists; execution in Docker is not recorded here. |
| Send invalid dimensions or an unsupported chroma mode. | FastAPI validates ranges and the chroma enum. Regression tests cover invalid dimensions and mode. | Test exists; execution in Docker is not recorded here. |
| Send 100 concurrent lightweight health requests. | `test_one_hundred_parallel_health_requests_complete` uses an in-process TestClient with 20 workers. This is a functional regression probe, not a production load or denial-of-service benchmark. | Test exists; execution in Docker is not recorded here. |
| Send a high volume of concurrent large image uploads. | Not attempted. This could consume CPU, memory, or temporary storage despite the per-file cap. | Do not run a large stress test against a public service. If required for this local assignment, run a controlled, bounded test against the local Compose stack and record request count, concurrency, and resource limits. |

## Fixes and limitations

- The upload size limit and decoded-pixel limit reduce individual-request resource exposure.
- Multipart parsing may consume or spool request bytes before endpoint code applies its per-file read cap. For deployment beyond this local exercise, configure a request-body limit at the ingress/proxy layer as well.
- The current project does not add a rate limiter; safe limits depend on deployment and should be selected for the intended environment.
- The 100-request TestClient probe does not establish that the service can safely handle arbitrary concurrency.

## Required local verification before submission

From `practice1/`, run:

```bash
docker compose run --rm api pytest
```

Record the actual outcome and any manual attack results in the table above. This file intentionally does not claim those attacks were executed in this authoring environment. The relevant code-hardening commit is [7e219128](https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran/commit/7e219128ba09729168a22a03690a9caa33080062); replace or supplement it with the commit that contains any later fix you make.
