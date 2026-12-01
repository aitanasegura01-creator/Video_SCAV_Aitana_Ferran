# Practice 1 — Exercises 1–4

This project combines the FastAPI exercise, FFmpeg container exercise, S1 migration, and the image-processing API of Exercise 4.

## Structure

```text
practice1/
├── app/
│   └── main.py                 # Health and Exercise 4 API endpoints
├── services/
│   ├── color.py
│   ├── dwt.py
│   ├── jpeg.py
│   ├── image_processing.py
│   └── mini_jpeg.py
├── tests/
│   ├── test_api.py
│   └── test_s1.py
├── screenshots/
│   ├── ex1_docs.png
│   ├── ex1_health.png
│   ├── ex4_color.png.png
│   ├── ex4_resize.png
│   ├── ex4_chroma.png
│   └── ex4_jpeg.png
├── exercise_01_fastapi/
├── exercise_02_ffmpeg/
├── Dockerfile
└── requirements.txt
```

## Run locally

From the repository root:

```bash
python -m pip install -r practice1/requirements.txt
cd practice1
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open `/docs` through the FastAPI port to use Swagger UI:

- Local environment: <http://127.0.0.1:8000/docs>
- GitHub Codespaces: open port `8000` and append `/docs` to the forwarded URL.

## Exercise 4 endpoints

- `POST /color/rgb-to-yuv` — accepts an RGB JSON object and returns `{y, u, v}`.
- `POST /image/resize` — accepts a PNG/JPEG upload, `width`, and `height`; returns the resized PNG.
- `POST /image/chroma` — accepts a PNG/JPEG upload and `subsampling` set to `4:4:4`, `4:2:2`, or `4:2:0`; returns a PNG.
- `POST /jpeg/encode` — accepts a PNG/JPEG upload and a quality value from 1 to 100; returns the encoded stream size and PSNR.

Uploads are restricted to PNG/JPEG files with a 10 MiB limit. The `/jpeg/encode` implementation is an educational DCT/quantization/RLE stream; it is not a standards-compliant JPEG file.

## Tests

From the repository root:

```bash
python -m pytest practice1/tests first_seminar/test_first_seminar.py -v
```

## Exercise 4 `/docs` screenshots

The following screenshots show the four endpoints working in Swagger UI:

- [RGB to YUV](screenshots/ex4_color.png.png)
- [Image resize](screenshots/ex4_resize.png)
- [Chroma subsampling](screenshots/ex4_chroma.png)
- [Mini-JPEG encode](screenshots/ex4_jpeg.png)

### Preview

#### RGB to YUV

![RGB to YUV endpoint](screenshots/ex4_color.png.png)

#### Image resize

![Image resize endpoint](screenshots/ex4_resize.png)

#### Chroma subsampling

![Chroma subsampling endpoint](screenshots/ex4_chroma.png)

#### Mini-JPEG encode

![Mini-JPEG encode endpoint](screenshots/ex4_jpeg.png)
