import hashlib
from collections.abc import Callable, Iterator
from pathlib import Path

import httpx
import pytest

from uk_yearend_spending.ingest.download import download

URL = "https://example.test/media/abc/extract.zip"
BODY = bytes(range(256)) * 1000


def serving(
    content: Callable[[], bytes | Iterator[bytes]],
) -> tuple[httpx.Client, list[httpx.Request]]:
    """A client whose every request gets content(), and the requests it received."""
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, content=content())

    return httpx.Client(transport=httpx.MockTransport(handler)), requests


def test_download_lands_the_file_with_its_bytes(tmp_path: Path) -> None:
    client, requests = serving(lambda: BODY)

    path = download(client, URL, tmp_path, len(BODY), hashlib.sha256(BODY).hexdigest())

    assert path == tmp_path / "extract.zip"
    assert path.read_bytes() == BODY
    assert list(tmp_path.iterdir()) == [path]
    assert [str(r.url) for r in requests] == [URL]


def test_short_download_leaves_no_file(tmp_path: Path) -> None:
    client, _ = serving(lambda: BODY[:-1])

    with pytest.raises(ValueError):
        download(client, URL, tmp_path, len(BODY))

    assert list(tmp_path.iterdir()) == []


def test_dropped_connection_leaves_no_file(tmp_path: Path) -> None:
    def dropped() -> Iterator[bytes]:
        yield BODY[:1000]
        raise httpx.ReadError("connection dropped")

    client, _ = serving(dropped)

    with pytest.raises(httpx.ReadError):
        download(client, URL, tmp_path, len(BODY))

    assert list(tmp_path.iterdir()) == []


def test_wrong_sha256_leaves_no_file(tmp_path: Path) -> None:
    client, _ = serving(lambda: BODY)

    with pytest.raises(ValueError):
        download(client, URL, tmp_path, len(BODY), "0" * 64)

    assert list(tmp_path.iterdir()) == []


def test_existing_complete_file_is_not_fetched_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "extract.zip").write_bytes(BODY)
    client, requests = serving(lambda: BODY)
    pauses: list[float] = []
    monkeypatch.setattr("uk_yearend_spending.ingest.download.time.sleep", pauses.append)

    path = download(client, URL, tmp_path, len(BODY), pause_seconds=1.5)

    assert path.read_bytes() == BODY
    assert requests == []
    # A rerun with nothing new to fetch doesn't wait between files
    assert pauses == []


def test_existing_wrong_size_file_is_replaced(tmp_path: Path) -> None:
    (tmp_path / "extract.zip").write_bytes(BODY[:10])
    client, requests = serving(lambda: BODY)

    path = download(client, URL, tmp_path, len(BODY))

    assert path.read_bytes() == BODY
    assert len(requests) == 1
