import os
from getpass import getpass
from pathlib import Path

from app.core.security import hash_password


def read_password(account: str) -> str:
    while True:
        password = getpass(f"Enter {account} password: ")
        confirmation = getpass("Confirm password: ")

        if password != confirmation:
            print("Passwords do not match.")
            continue

        if not 12 <= len(password) <= 256:
            print("Password must contain 12 to 256 characters.")
            continue

        return password


def main() -> None:
    path = Path(".env")

    if not path.is_file():
        raise RuntimeError("Project .env file not found")

    operator_password = read_password("operator")
    viewer_password = read_password("viewer")

    if operator_password == viewer_password:
        raise RuntimeError("Operator and viewer passwords must be different")

    updates = {
        "SECURITY_ENABLED": "true",
        "SECURITY_OPERATOR_USERNAME": "operator",
        "SECURITY_OPERATOR_PASSWORD_HASH": hash_password(operator_password),
        "SECURITY_VIEWER_USERNAME": "viewer",
        "SECURITY_VIEWER_PASSWORD_HASH": hash_password(viewer_password),
    }

    lines = path.read_text().splitlines()

    preserved = [line for line in lines if line.partition("=")[0].strip() not in updates]

    preserved.extend(f"{key}={value}" for key, value in updates.items())

    temporary = path.with_name(".env.security.tmp")

    descriptor = os.open(
        temporary,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600,
    )

    try:
        with os.fdopen(descriptor, "w") as file:
            file.write("\n".join(preserved) + "\n")

        os.replace(temporary, path)
        path.chmod(0o600)

    finally:
        temporary.unlink(missing_ok=True)

    print("Security credentials configured.")
    print("Operator username: operator")
    print("Viewer username: viewer")
    print("Password hashes stored in .env")
    print("Configuration permissions: 0600")


if __name__ == "__main__":
    main()
