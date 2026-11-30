"""Practice 1 API application."""

from fastapi import FastAPI

app = FastAPI(
    title="Practice 1 API",
    description="A minimal API built for the FastAPI and Docker exercises.",
    version="1.0.0",
)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Report that the API process is ready to receive requests."""
    return {"status": "ok"}
