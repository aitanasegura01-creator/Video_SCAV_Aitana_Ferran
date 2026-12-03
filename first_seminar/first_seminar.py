"""Compatibility exports for the original S1 test module."""

from pathlib import Path
import sys

# Make practice1/ importable when pytest is started inside first_seminar/.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from practice1.services import (  # noqa: E402
    ColorTranslator,
    DWTProcessor,
    JPEGCompressor,
    MiniJPEGImage,
)

__all__ = [
    "ColorTranslator",
    "DWTProcessor",
    "JPEGCompressor",
    "MiniJPEGImage",
]
