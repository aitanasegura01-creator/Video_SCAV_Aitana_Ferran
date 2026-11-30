# Use a small official Python image for the API container.
FROM python:3.12-slim

# Keep Python output visible in container logs and avoid bytecode clutter.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies before copying the source to improve build caching.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

# Document the port used by Uvicorn (the host mapping is set at docker run).
EXPOSE 8000

# Listen on all container interfaces so Docker can forward requests to the API.
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
