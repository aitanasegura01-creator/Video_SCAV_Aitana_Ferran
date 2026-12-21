# Exercise 3 - Codec wars

`bbb_20s.mp4` (1920x1080, 30 fps, 20 s, h264) encoded with a target of 1000 kbit/s.

| Codec | Encoder | Options | Rate control | Time (s) | Size (bytes) | Size (MB) | Video bitrate (kbit/s) | Whole file (kbit/s) | VMAF |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| VP8 | `libvpx` | `-deadline good -cpu-used 4` | 1 pass | 40.45 | 3040873 | 3.04 | 1080 | 1216 | 73.06 |
| VP9 | `libvpx-vp9` | `-deadline good -cpu-used 4 -row-mt 1` | 2 passes, maxrate 1500k, bufsize 2000k | 260.11 | 2838438 | 2.84 | 999 | 1135 | 92.02 |
| H.265 | `libx265` | `-preset fast -tag:v hvc1` | 1 pass | 98.21 | 3007284 | 3.01 | 1063 | 1203 | 92.66 |
| AV1 | `libsvtav1` | `-preset 10` | 1 pass | 57.88 | 2990501 | 2.99 | 1059 | 1196 | 93.43 |

How it was measured:

- One run per codec, one at a time, on 2 CPU cores. FFmpeg 6.1.1-3ubuntu5.
- The time is the whole conversion: decoding, video encoding (all the passes) and audio encoding.
- VP9 uses two passes because with one pass it does not respect the target bitrate.
- The size includes the audio (128 kbit/s target). 1 MB = 1,000,000 bytes.
- VMAF is the mean of all the frames against the source video, with the default model of FFmpeg 7.0.2-static.
- The speed presets are not equivalent between encoders, so time and quality depend on the options of the table, not only on the codec.

![Comparison chart](ex3_codec_wars.png)
