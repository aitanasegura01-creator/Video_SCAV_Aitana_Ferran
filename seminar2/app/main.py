"""Seminar 2 API: MPEG-4 lab endpoints (FFmpeg in the backend)."""

from fastapi import FastAPI

app = FastAPI(
    title="Seminar 2 API",
    description="MPEG-4 lab: containers, GOP, motion vectors, histograms...",
    version="1.0.0",
)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Report that the API process is ready to receive requests."""
    return {"status": "ok"}
