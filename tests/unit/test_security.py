import base64

import pytest
from pydantic import SecretStr

from app.core.security import (
    Principal,
    authenticate,
    can_modify,
    hash_password,
    verify_password,
)
from app.core.security_config import SecuritySettings
from app.core.security_middleware import parse_basic_credentials

OPERATOR_PASSWORD = "test-operator-password"
VIEWER_PASSWORD = "test-viewer-password"


@pytest.fixture(scope="module")
def security_settings() -> SecuritySettings:
    return SecuritySettings(
        enabled=True,
        operator_username="operator",
        operator_password_hash=SecretStr(hash_password(OPERATOR_PASSWORD)),
        viewer_username="viewer",
        viewer_password_hash=SecretStr(hash_password(VIEWER_PASSWORD)),
    )


def test_password_verification() -> None:
    encoded = hash_password(OPERATOR_PASSWORD)

    assert verify_password(OPERATOR_PASSWORD, encoded)


def test_incorrect_password() -> None:
    encoded = hash_password(OPERATOR_PASSWORD)

    assert not verify_password("incorrect-password", encoded)


def test_password_hashes_use_unique_salts() -> None:
    first = hash_password(OPERATOR_PASSWORD)
    second = hash_password(OPERATOR_PASSWORD)

    assert first != second


def test_plaintext_not_stored() -> None:
    encoded = hash_password(OPERATOR_PASSWORD)

    assert OPERATOR_PASSWORD not in encoded


@pytest.mark.parametrize(
    "password",
    ["", "short", "x" * 257],
)
def test_invalid_password_length(password: str) -> None:
    with pytest.raises(ValueError):
        hash_password(password)


@pytest.mark.parametrize(
    "encoded",
    [
        "",
        "invalid",
        "sha256$600000$00$00",
        "pbkdf2_sha256$1$00$00",
        "pbkdf2_sha256$600000$invalid$invalid",
    ],
)
def test_invalid_hash(encoded: str) -> None:
    assert not verify_password(OPERATOR_PASSWORD, encoded)


def test_operator_authentication(
    security_settings: SecuritySettings,
) -> None:
    principal = authenticate(
        "operator",
        OPERATOR_PASSWORD,
        security_settings,
    )

    assert principal == Principal("operator", "operator")


def test_viewer_authentication(
    security_settings: SecuritySettings,
) -> None:
    principal = authenticate(
        "viewer",
        VIEWER_PASSWORD,
        security_settings,
    )

    assert principal == Principal("viewer", "viewer")


def test_unknown_user(
    security_settings: SecuritySettings,
) -> None:
    assert (
        authenticate(
            "unknown",
            OPERATOR_PASSWORD,
            security_settings,
        )
        is None
    )


def test_wrong_operator_password(
    security_settings: SecuritySettings,
) -> None:
    assert (
        authenticate(
            "operator",
            VIEWER_PASSWORD,
            security_settings,
        )
        is None
    )


def test_operator_can_modify() -> None:
    assert can_modify(Principal("operator", "operator"))


def test_viewer_cannot_modify() -> None:
    assert not can_modify(Principal("viewer", "viewer"))


def test_valid_basic_credentials() -> None:
    token = base64.b64encode(b"operator:test-password").decode()

    assert parse_basic_credentials(f"Basic {token}") == ("operator", "test-password")


@pytest.mark.parametrize(
    "authorization",
    [
        None,
        "",
        "Bearer token",
        "Basic",
        "Basic invalid!",
        "Basic " + "x" * 4097,
    ],
)
def test_invalid_basic_credentials(
    authorization: str | None,
) -> None:
    assert parse_basic_credentials(authorization) is None
