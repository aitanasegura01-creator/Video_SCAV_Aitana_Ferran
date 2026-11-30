"""Small FastAPI application for SCAV Practice 1, Exercise 1."""

from fastapi import FastAPI

app = FastAPI(
    title="Practice 1 API",
    description="A minimal API built for the FastAPI and Docker exercise.",
    version="1.0.0",
)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Report that the API process is ready to receive requests."""
    return {"status": "ok"}
