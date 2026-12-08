from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

import pytest

from app.core.middleware import (
    normalize_request_id,
    resolve_request_id,
)


@pytest.mark.parametrize(
    "request_id",
    [
        "a",
        "A",
        "0",
        "request-123",
        "request_123",
        "request.123",
        "x" * 64,
    ],
)
def test_valid_request_id_boundaries(
    request_id: str,
) -> None:
    assert resolve_request_id(request_id) == request_id


@pytest.mark.parametrize(
    "request_id",
    [
        "x" * 65,
        " leading",
        "trailing ",
        "request\tid",
        "request\rid",
        "request\nid",
        "request/id",
        "request:id",
        "request\\id",
        "request\u00e9",
        "\x00",
    ],
)
def test_invalid_request_id_boundaries(
    request_id: str,
) -> None:
    result = resolve_request_id(request_id)

    assert result != request_id
    assert len(result) == 32
    assert UUID(result).hex == result


def test_normalize_request_id_compatibility() -> None:
    assert normalize_request_id("request-123") == "request-123"


def test_concurrent_generated_request_ids() -> None:
    with ThreadPoolExecutor(max_workers=8) as executor:
        identifiers = list(
            executor.map(
                resolve_request_id,
                [None] * 1000,
            )
        )

    assert len(identifiers) == 1000
    assert len(set(identifiers)) == 1000

    assert all(UUID(identifier).hex == identifier for identifier in identifiers)
