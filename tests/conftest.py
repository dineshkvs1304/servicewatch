from collections.abc import Iterator
from unittest.mock import patch

import pytest

from app.core.security_config import SecuritySettings


@pytest.fixture(autouse=True)
def isolated_test_security() -> Iterator[None]:
    settings = SecuritySettings(enabled=False)

    with patch(
        "app.core.security_middleware.get_security_settings",
        return_value=settings,
    ):
        yield
