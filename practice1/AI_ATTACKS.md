# Exercise 10 — AI as attacker

Run the attacks only against your own local stack. They are automated in [`attacks/run_attacks.py`](attacks/run_attacks.py); `bash collect_evidence.sh` runs it before and after the fixes.

## Attacks, results and fixes

Run in Codespaces on 3 December 2026. "Before" is commit `d9dec85`; "after" is commit `08e8dbf`. Full output: [before](evidence/attacks_before.md), [after](evidence/attacks_after.md).

| Attack | Before: did it work? | After | Fix |
|---|---|---|---|
| 20000×20000 PNG header (decompression bomb) | **Yes**: HTTP 500 | HTTP 400, pixel limit | [cb2d42d](https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran/commit/cb2d42d31bae4d92138487a30880c74c3734a824) |
| Flat image in `/battle` | **Yes**: `psnr_db` was `null` | 100.0 dB | [cb2d42d](https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran/commit/cb2d42d31bae4d92138487a30880c74c3734a824) |
| 2048×2048 `/jpeg/encode` while calling `/health` | **Yes**: `/health` took 8.1 s | `/health` took 0.0 s (encode 9.9 s) | [cb2d42d](https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran/commit/cb2d42d31bae4d92138487a30880c74c3734a824): thread pool and 4 MP limit |
| 20 concurrent image jobs | No: 20 × 200 | 4 × 200, 16 × 503; API still healthy | [cb2d42d](https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran/commit/cb2d42d31bae4d92138487a30880c74c3734a824): preventive limit of 4 jobs |
| 11 MiB upload | No: HTTP 413 | **Regression** from the new size check: the client got `Broken pipe` | [ca9ab14](https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran/commit/ca9ab14e17cb799572cd2b5d4f4430bc4b1ee996): reads and discards the body before the 413. Retested: HTTP 413 |
| Corrupt image | No: HTTP 400 | HTTP 400 | Not needed |
| `../../etc/passwd` as file name | No: HTTP 200, name not used as a path | Same | Not needed |
| Zero width | No: HTTP 422 | HTTP 422 | Not needed |
| 100 requests at once to `/health` | No: 100/100 returned 200 | 100/100 | Not needed |

Images slightly above the 16.7 MP limit (4097×4097) were already guarded in [7e21912](https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran/commit/7e219128ba09729168a22a03690a9caa33080062) and are covered by a test.

## Best attack found and fixed

A single valid image sent to `/jpeg/encode` froze the whole API: `/health` took 8.1 s to answer, because the CPU-bound encoder ran inside an `async` route. The image routes now run in the thread pool, the mini-JPEG input is limited, and `/health` answered immediately during the same attack.

## Later review (3 December 2026)

Additional ideas from running the Exercise 10 prompt in [`PROMPTS.md`](PROMPTS.md). They come from reading the code and **have not been tested**.

| Attack idea | Target | It would work if | Possible fix |
|---|---|---|---|
| Large chunked upload without `Content-Length` | `limit_request_size` | The whole body is received and stored before the 413 | Count bytes while receiving, or limit in a reverse proxy |
| Many large uploads in parallel | Multipart parsing, which runs before the job limit | Temporary disk or memory use grows without bound | Limit connections in a reverse proxy |
| Four large `/battle` requests kept running | `job_slots` | Other image requests keep getting 503 | Lower pixel limit for `/battle` or per-client limits |

## Known limitation

The `Content-Length` check does not cover chunked requests. A public deployment should also limit the body size in a reverse proxy.
