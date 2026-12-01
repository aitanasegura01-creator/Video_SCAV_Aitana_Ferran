# Practice 1 — Ten exercises

Exercise 3 reorganizes the S1 Python implementation and API into importable modules. Exercise 4 exposes the color and image-processing operations through four interactive FastAPI endpoints.

## Structure

```text
practice1/
├── app/
│   └── main.py
├── services/
│   ├── color.py
│   ├── image_processing.py
│   ├── mini_jpeg.py
│   ├── jpeg.py
│   └── dwt.py
├── tests/
│   ├── test_api.py
│   └── test_s1.py
├── screenshots/
├── exercise_01_fastapi/
├── exercise_02_ffmpeg/
├── Dockerfile
└── requirements.txt
```

## Run

```bash
python -m pip install -r practice1/requirements.txt
cd practice1
python -m uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000/docs>.

## Exercise 4 endpoints

- `POST /color/rgb-to-yuv` — JSON body; returns `y`, `u`, `v`.
- `POST /image/resize` — PNG/JPEG upload and width/height form fields; returns PNG.
- `POST /image/chroma` — PNG/JPEG upload and `4:4:4`, `4:2:2`, or `4:2:0`; returns PNG.
- `POST /jpeg/encode` — PNG/JPEG upload and quality query parameter; returns `size_bytes` and `psnr_db`.

## Tests

```bash
python -m pytest practice1/tests first_seminar/test_first_seminar.py -v
```

## Screenshots

Save one screenshot for each working endpoint in `practice1/screenshots/`:

- `exercise4_rgb_to_yuv.png`
- `exercise4_image_resize.png`
- `exercise4_image_chroma.png`
- `exercise4_jpeg_encode.png`
