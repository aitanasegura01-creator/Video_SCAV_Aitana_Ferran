| Attack | Observed result | Did it work? |
|---|---|---|
| 11 MiB upload | HTTP 413 in 0.1s {"detail":"Image upload exceeds the 10 MiB limit"} | no |
| Corrupt image | HTTP 400 in 0.1s {"detail":"Upload must contain a valid PNG or JPEG image"} | no |
| 20000x20000 header | HTTP 500 in 0.0s Internal Server Error | YES |
| ../../etc/passwd name | HTTP 200 in 0.0s  | no |
| Zero width | HTTP 422 in 0.0s {"detail":[{"type":"greater_than_equal","loc":["body","width"],"msg":"Input should be greater than or equal to 1","input | no |
| Flat image in /battle | HTTP 200 {"target_size_bytes":100000,"jpeg":{"size_bytes":329,"psnr_db":null,"ssim":1.0,"quality_parameter":1},"jpeg2000":{"size_bytes":260,"psnr_db":null,"ssim":1.0,"quality_parameter":1}} | YES |
| 100 requests at once (/health) | 100/100 returned 200 | no |
| 2048x2048 mini-JPEG blocks the API | /health: HTTP 200 in 8.1s; encode: HTTP 200 in 10.1s | YES |
| 20 concurrent image jobs | status counts {200: 20}; /health afterwards: 200 | no |
