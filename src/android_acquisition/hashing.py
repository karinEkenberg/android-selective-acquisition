"""SHA-256 hashing of acquired files."""

import hashlib
from pathlib import Path

CHUNK_SIZE = 1024 * 1024  # 1 MiB, keeps memory use low for large files


def sha256_file(path: str | Path) -> str:
    """Return the SHA-256 hex digest of a file, read in chunks."""
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()
