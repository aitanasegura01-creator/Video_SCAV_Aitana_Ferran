# First seminar: from RGB to JPEG

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/aitanasegura01-creator/Video_SCAV/blob/main/first_seminar/first_seminar.ipynb)

In this seminar we implement the main steps of JPEG compression in Python (color conversion, zigzag, DCT, quantization and RLE), compare our mini-JPEG with FFmpeg, and compare JPEG (DCT) with JPEG2000 (DWT).

## Files

| File | Description |
|---|---|
| `first_seminar.ipynb` | Main notebook with all the exercises and the answers to the questions |
| `test_first_seminar.py` | Unit tests (pytest), Exercise 10 |
| `AI_REVIEW.md` | AI code review: prompt used and accepted/rejected suggestions |
| `first_seminar_screenshots.pdf` | Screenshots of the outputs |

## Exercises

| # | Exercise | What we did |
|---|---|---|
| 1 | Install FFmpeg | Installation and check of version and codecs |
| 2 | RGB ↔ YUV | `ColorTranslator` class with BT.601 forward and inverse matrices |
| 3 | The chroma lie | Chroma subsampling (4:4:4, 4:2:2, 4:2:0, 4:1:1) and luma vs chroma blur |
| 4 | Resize with FFmpeg | Resizing to 1/2, 1/4 and 1/8, bicubic vs lanczos |
| 5 | Zigzag | Zigzag scan and inverse zigzag of an 8×8 block |
| 6 | DCT + quantization | `JPEGCompressor` class: 2D DCT, IDCT and quality-scaled quantization table |
| 7 | Run-length encoding | RLE encoder and decoder |
| 8 | Mini-JPEG vs FFmpeg | `MiniJPEGImage`: full JPEG pipeline on a real image, PSNR and size compared with FFmpeg |
| 9 | DWT: JPEG vs JPEG2000 | `DWTProcessor` with Haar wavelet, subbands and PSNR/SSIM comparison |
| 10 | AI review and tests | AI code review ([AI_REVIEW.md](AI_REVIEW.md)) and pytest suite |

The answers to the questions of each exercise are written in the notebook, right after the code of the exercise.

## How to run it

### Google Colab (recommended)
1. Click the **Open in Colab** button above.
2. Run all cells in order (*Runtime → Run all*). The notebook installs FFmpeg and downloads the test image by itself.

### Locally
Install the requirements first (see the [main README](../README.md)), then:

```bash
jupyter notebook first_seminar/first_seminar.ipynb
```

### Running the tests
```bash
cd first_seminar
pytest test_first_seminar.py -v
```
The tests import the classes from `first_seminar.py`, so the notebook has to be exported to a clean Python file first (without the `!ffmpeg` / `!wget` Colab commands). See [AI_REVIEW.md](AI_REVIEW.md) for details.

## Use of AI

- **Exercise 10:** an AI assistant was used to review the code and write the unit tests, as the exercise asks. Everything is explained in [AI_REVIEW.md](AI_REVIEW.md).
- **This README** was written with the help of an AI assistant (Claude) and reviewed by us.
- The code and the answers of exercises 1 to 9 were written by us.
