import base64

import pytest
from pydantic import SecretStr

from app.core.security import (
    Principal,
    authenticate,
    hash_password,
    verify_password,
)
from app.core.security_config import SecuritySettings
from app.core.security_middleware import (
    parse_basic_credentials,
)


@pytest.fixture(scope="module")
def password_hash() -> str:
    return hash_password("secure-testing-password")


def test_password_with_unicode() -> None:
    password = "testing-password-\u00e9-\u00f1"

    encoded = hash_password(password)

    assert verify_password(password, encoded)


def test_minimum_password_length() -> None:
    password = "x" * 12

    assert verify_password(
        password,
        hash_password(password),
    )


def test_maximum_password_length() -> None:
    password = "x" * 256

    assert verify_password(
        password,
        hash_password(password),
    )


def test_oversized_password_rejected(
    password_hash: str,
) -> None:
    assert not verify_password(
        "x" * 257,
        password_hash,
    )


def test_empty_configured_hash_rejected() -> None:
    settings = SecuritySettings(
        enabled=True,
        operator_password_hash=SecretStr(""),
        viewer_password_hash=SecretStr(""),
    )

    assert (
        authenticate(
            settings.operator_username,
            "any-password",
            settings,
        )
        is None
    )


def test_oversized_username_rejected() -> None:
    settings = SecuritySettings(enabled=True)

    assert (
        authenticate(
            "x" * 101,
            "testing-password",
            settings,
        )
        is None
    )


def test_custom_operator_username(
    password_hash: str,
) -> None:
    settings = SecuritySettings(
        enabled=True,
        operator_username="infrastructure-operator",
        operator_password_hash=SecretStr(password_hash),
    )

    principal = authenticate(
        "infrastructure-operator",
        "secure-testing-password",
        settings,
    )

    assert principal == Principal(
        "infrastructure-operator",
        "operator",
    )


def test_case_sensitive_username(
    password_hash: str,
) -> None:
    settings = SecuritySettings(
        enabled=True,
        operator_username="operator",
        operator_password_hash=SecretStr(password_hash),
    )

    assert (
        authenticate(
            "OPERATOR",
            "secure-testing-password",
            settings,
        )
        is None
    )


def test_basic_password_containing_colon() -> None:
    token = base64.b64encode(b"operator:password:with:colons").decode()

    assert parse_basic_credentials(f"Basic {token}") == (
        "operator",
        "password:with:colons",
    )


def test_basic_scheme_case_insensitive() -> None:
    token = base64.b64encode(b"operator:password").decode()

    assert parse_basic_credentials(f"bAsIc {token}") == ("operator", "password")


@pytest.mark.parametrize(
    "credentials",
    [
        b":password",
        b"missing-separator",
        b"\xff\xfe\xfd",
    ],
)
def test_invalid_decoded_credentials(
    credentials: bytes,
) -> None:
    token = base64.b64encode(credentials).decode()

    assert parse_basic_credentials(f"Basic {token}") is None


def test_invalid_hash_salt_length() -> None:
    encoded = "pbkdf2_sha256$600000$" + "00" + "$" + "00" * 32

    assert not verify_password(
        "testing-password",
        encoded,
    )


def test_invalid_hash_digest_length() -> None:
    encoded = "pbkdf2_sha256$600000$" + "00" * 32 + "$" + "00"

    assert not verify_password(
        "testing-password",
        encoded,
    )


def test_invalid_iteration_format() -> None:
    encoded = "pbkdf2_sha256$invalid$" + "00" * 32 + "$" + "00" * 32

    assert not verify_password(
        "testing-password",
        encoded,
    )
