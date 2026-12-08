import argparse
import hashlib
import hmac
import tarfile
from pathlib import Path, PurePosixPath


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify a ServiceWatch release archive.")

    parser.add_argument(
        "archive",
        type=Path,
    )

    args = parser.parse_args()

    archive = args.archive

    checksum_path = archive.with_name(archive.name + ".sha256")

    if not archive.is_file():
        print("Release archive not found.")
        return 1

    if not checksum_path.is_file():
        print("Checksum file not found.")
        return 1

    parts = checksum_path.read_text().split()

    if len(parts) != 2:
        print("Invalid checksum file.")
        return 1

    expected, filename = parts

    if filename != archive.name:
        print("Checksum filename mismatch.")
        return 1

    with archive.open("rb") as stream:
        actual = hashlib.file_digest(
            stream,
            "sha256",
        ).hexdigest()

    if not hmac.compare_digest(
        expected,
        actual,
    ):
        print("Release checksum verification failed.")
        return 1

    with tarfile.open(
        archive,
        mode="r:gz",
    ) as package:
        members = package.getmembers()

        for member in members:
            path = PurePosixPath(member.name)

            if path.is_absolute() or ".." in path.parts:
                print("Unsafe archive member detected.")
                return 1

            if not member.isfile():
                print("Unexpected archive member type.")
                return 1

            if path.name.startswith(".env") and path.name != ".env.example":
                print("Environment credentials detected.")
                return 1

            if any(
                part
                in {
                    ".venv",
                    ".git",
                    "logs",
                    "reports",
                    "__pycache__",
                }
                for part in path.parts
            ):
                print("Excluded archive content detected.")
                return 1

    print("Release checksum: VERIFIED")
    print("Archive member validation: PASSED")
    print(f"Archive files: {len(members)}")
    print(f"SHA-256: {actual}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
