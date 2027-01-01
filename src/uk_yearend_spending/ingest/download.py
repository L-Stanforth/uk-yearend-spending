"""Download a file into a folder so that a partial download never looks complete."""

import hashlib
import logging
import os
import tempfile
import time
from pathlib import Path

import httpx

CHUNK_BYTES = 1 << 20

log = logging.getLogger(__name__)


def download(
    client: httpx.Client,
    url: str,
    dest_dir: Path,
    expected_bytes: int,
    expected_sha256: str | None = None,
    pause_seconds: float = 0,
) -> Path:
    """Download url into dest_dir under its own file name and return the path.

    A file already there with the expected size is kept and nothing is fetched.
    Otherwise, after pause_seconds, the body streams to a hidden temporary file in dest_dir, which is
    renamed into place only once its size, and sha256 when given, match.
    """
    target = dest_dir / url.rsplit("/", 1)[-1]
    if target.exists() and target.stat().st_size == expected_bytes:
        log.info("Already downloaded: %s", target)
        return target
    time.sleep(pause_seconds)
    dest_dir.mkdir(parents=True, exist_ok=True)
    # Same folder as the target, so os.replace is atomic.
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".part", dir=dest_dir
    )
    tmp = Path(tmp_name)
    try:
        sha = hashlib.sha256()
        with os.fdopen(fd, "wb") as f, client.stream("GET", url) as response:
            response.raise_for_status()
            for chunk in response.iter_bytes(CHUNK_BYTES):
                f.write(chunk)
                sha.update(chunk)
            size = f.tell()
        if size != expected_bytes:
            raise ValueError(f"{url}: got {size} bytes, expected {expected_bytes}")
        if expected_sha256 and sha.hexdigest() != expected_sha256:
            raise ValueError(
                f"{url}: sha256 is {sha.hexdigest()}, expected {expected_sha256}"
            )
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    log.info("Downloaded %s (%d bytes, sha256 %s)", target, size, sha.hexdigest())
    return target
