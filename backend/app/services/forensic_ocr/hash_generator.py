"""Streaming SHA-256 hashing for document integrity and deduplication."""

from __future__ import annotations

from pathlib import Path
import hashlib


def calculate_sha256(file_path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")

    digest = hashlib.sha256()
    with Path(file_path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()
