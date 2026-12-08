import hashlib
import hmac
import secrets
from dataclasses import dataclass
from typing import Literal

from app.core.security_config import SecuritySettings

PBKDF2_ITERATIONS = 600_000
SALT_LENGTH = 32
MAX_PASSWORD_LENGTH = 256

Role = Literal["viewer", "operator"]


@dataclass(frozen=True)
class Principal:
    username: str
    role: Role


def hash_password(password: str) -> str:
    if not 12 <= len(password) <= MAX_PASSWORD_LENGTH:
        raise ValueError("Password must contain between 12 and 256 characters")

    salt = secrets.token_bytes(SALT_LENGTH)

    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )

    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(
    password: str,
    encoded_hash: str,
) -> bool:
    if len(password) > MAX_PASSWORD_LENGTH:
        return False

    try:
        algorithm, rounds, salt_hex, digest_hex = encoded_hash.split("$")

        iterations = int(rounds)

        if algorithm != "pbkdf2_sha256":
            return False

        if iterations != PBKDF2_ITERATIONS:
            return False

        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)

        if len(salt) != SALT_LENGTH:
            return False

        if len(expected) != 32:
            return False

        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            iterations,
        )

        return hmac.compare_digest(actual, expected)

    except (ValueError, TypeError):
        return False


def authenticate(
    username: str,
    password: str,
    settings: SecuritySettings,
) -> Principal | None:
    if len(username) > 100:
        return None

    accounts: list[tuple[str, str, Role]] = [
        (
            settings.operator_username,
            settings.operator_password_hash.get_secret_value(),
            "operator",
        ),
        (
            settings.viewer_username,
            settings.viewer_password_hash.get_secret_value(),
            "viewer",
        ),
    ]

    for account_username, password_hash, role in accounts:
        if hmac.compare_digest(
            username.encode("utf-8"),
            account_username.encode("utf-8"),
        ):
            if verify_password(password, password_hash):
                return Principal(
                    username=account_username,
                    role=role,
                )

            return None

    dummy_hash = settings.operator_password_hash.get_secret_value()

    verify_password(password, dummy_hash)

    return None


def can_modify(principal: Principal) -> bool:
    return principal.role == "operator"
