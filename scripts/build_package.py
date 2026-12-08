import argparse
import hashlib
import json
import re
import tarfile
from datetime import UTC, datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

VERSION_PATTERN = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")

INCLUDED_DIRECTORIES = (
    "app",
    "alembic",
    "config",
    "scripts",
    "systemd",
    "docs",
)

INCLUDED_FILES = (
    "README.md",
    "LICENSE",
    "requirements.txt",
    "requirements-dev.txt",
    "requirements-lock.txt",
    "pyproject.toml",
    "alembic.ini",
    ".env.example",
)

EXCLUDED_PARTS = {
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".venv",
    "logs",
    "reports",
}

EXCLUDED_SUFFIXES = {
    ".pyc",
    ".pyo",
    ".log",
    ".pem",
    ".key",
    ".crt",
}


def allowed_file(path: Path) -> bool:
    if not path.is_file() or path.is_symlink():
        return False

    relative = path.relative_to(PROJECT_ROOT)

    if any(part in EXCLUDED_PARTS for part in relative.parts):
        return False

    if path.suffix in EXCLUDED_SUFFIXES:
        return False

    if path.name.startswith(".env") and path.name != ".env.example":
        return False

    return relative.as_posix() != "config/ci.env"


def collect_files() -> list[Path]:
    files: set[Path] = set()

    for directory in INCLUDED_DIRECTORIES:
        root = PROJECT_ROOT / directory

        if root.is_dir():
            files.update(path for path in root.rglob("*") if allowed_file(path))

    for filename in INCLUDED_FILES:
        path = PROJECT_ROOT / filename

        if allowed_file(path):
            files.add(path)

    return sorted(files)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for chunk in iter(
            lambda: stream.read(65536),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a ServiceWatch release archive.")

    parser.add_argument(
        "--version",
        default="0.1.0",
    )

    args = parser.parse_args()

    if len(args.version) > 40 or not VERSION_PATTERN.fullmatch(args.version):
        parser.error("Version must use MAJOR.MINOR.PATCH.")

    output = PROJECT_ROOT / "dist"

    output.mkdir(
        parents=True,
        exist_ok=True,
    )

    release_name = f"servicewatch-{args.version}"

    archive = output / f"{release_name}.tar.gz"

    files = collect_files()

    if not files:
        print("No release files found.")
        return 1

    with tarfile.open(
        archive,
        mode="w:gz",
    ) as package:
        for path in files:
            relative = path.relative_to(PROJECT_ROOT)

            package.add(
                path,
                arcname=(f"{release_name}/{relative.as_posix()}"),
                recursive=False,
            )

    checksum = sha256_file(archive)

    checksum_path = output / f"{archive.name}.sha256"

    checksum_path.write_text(
        f"{checksum}  {archive.name}\n",
        encoding="utf-8",
    )

    manifest = {
        "name": "ServiceWatch",
        "version": args.version,
        "created_at": datetime.now(UTC).isoformat(),
        "archive": archive.name,
        "sha256": checksum,
        "size_bytes": archive.stat().st_size,
        "file_count": len(files),
    }

    manifest_path = output / f"{release_name}.json"

    manifest_path.write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )

    print(json.dumps(manifest, indent=2))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
