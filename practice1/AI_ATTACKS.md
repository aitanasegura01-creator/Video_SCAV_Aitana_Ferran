# Exercise 10 — AI as attacker

Run the attacks only against your own local stack. They are automated in [`attacks/run_attacks.py`](attacks/run_attacks.py); `bash collect_evidence.sh` runs it before and after the fixes.

## Attacks, results and fixes

"Checked so far" only includes what was actually verified without Docker. The HTTP results must be copied from `evidence/attacks_before.md` and `evidence/attacks_after.md`.

| Attack | Checked so far | Did it work over HTTP? | Fix |
|---|---|---|---|
| 20000×20000 PNG header (decompression bomb) | `load_image` let `DecompressionBombError` escape; now it returns the pixel-limit error | pending | [cb2d42d](https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran/commit/cb2d42d31bae4d92138487a30880c74c3734a824) |
| 4097×4097 image | The pixel guard rejects it | pending | [7e21912](https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran/commit/7e219128ba09729168a22a03690a9caa33080062) |
| Flat image in `/battle` | PSNR was infinite, which is not valid JSON; now 100 dB | pending | [cb2d42d](https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran/commit/cb2d42d31bae4d92138487a30880c74c3734a824) |
| Large image in `/jpeg/encode` | A 1024×1024 encode took about 5 s inside an `async` route, which blocks the event loop | pending | [cb2d42d](https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran/commit/cb2d42d31bae4d92138487a30880c74c3734a824): thread pool and 4 MP limit |
| Many concurrent image jobs | No limit in the code | pending | [cb2d42d](https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran/commit/cb2d42d31bae4d92138487a30880c74c3734a824): 4 job slots, then 503 |
| Request body over 10 MiB | The old check ran after the multipart body had been received and stored | pending | [cb2d42d](https://github.com/aitanasegura01-creator/Video_SCAV_Aitana_Ferran/commit/cb2d42d31bae4d92138487a30880c74c3734a824): `Content-Length` check |
| Corrupt image | Covered by a test | pending | Already rejected with 400 |
| `../../etc/passwd` as file name | The code never uses the client file name as a path | pending | No fix needed |
| Invalid dimensions or chroma mode | Covered by tests | pending | Already rejected with 422 |
| 100 requests at once to `/health` | Covered by an in-process test | pending | No fix needed so far |

## Best attack candidate

One large `/jpeg/encode` request could freeze the whole API, including `/health`. Confirm it with the before/after results.

## Known limitation

The `Content-Length` check does not cover chunked requests. A public deployment should also limit the body size in a reverse proxy.
