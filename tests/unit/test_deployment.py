import json
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest

from app.deployment.artifacts import (
    ArtifactValidationError,
    calculate_checksum,
    load_artifact,
    validate_version,
)
from app.deployment.releases import (
    ReleaseError,
    ReleaseManager,
)
from app.deployment.verifier import DeploymentVerifier


def build_artifact(
    directory: Path,
    version: str = "1.0.0",
    status: str = "healthy",
) -> tuple[Path, str]:
    payload = {
        "version": version,
        "index_html": "<h1>Test application</h1>",
        "health": {
            "status": status,
            "version": version,
        },
    }

    content = json.dumps(payload).encode()

    path = directory / f"{version}.json"
    path.write_bytes(content)

    return path, calculate_checksum(content)


@pytest.mark.parametrize(
    "version",
    ["1.0.0", "2.5.1", "0.0.0"],
)
def test_valid_version(version: str) -> None:
    validate_version(version)


@pytest.mark.parametrize(
    "version",
    [
        "",
        "../1.0.0",
        "/tmp/release",
        "latest",
        "1.0",
        "1.0.0;echo",
    ],
)
def test_invalid_version(version: str) -> None:
    with pytest.raises(ArtifactValidationError):
        validate_version(version)


def test_valid_artifact(tmp_path: Path) -> None:
    path, checksum = build_artifact(tmp_path)

    artifact = load_artifact(path, checksum)

    assert artifact.version == "1.0.0"
    assert artifact.checksum == checksum
    assert artifact.health["status"] == "healthy"


def test_checksum_mismatch(tmp_path: Path) -> None:
    path, checksum = build_artifact(tmp_path)

    path.write_bytes(path.read_bytes() + b"modified")

    with pytest.raises(
        ArtifactValidationError,
        match="checksum mismatch",
    ):
        load_artifact(path, checksum)


def test_invalid_json(tmp_path: Path) -> None:
    path = tmp_path / "invalid.json"
    content = b"invalid-json"

    path.write_bytes(content)

    with pytest.raises(ArtifactValidationError):
        load_artifact(
            path,
            calculate_checksum(content),
        )


def test_oversized_artifact(tmp_path: Path) -> None:
    path = tmp_path / "large.json"
    content = b"x" * (1024 * 1024 + 1)

    path.write_bytes(content)

    with pytest.raises(
        ArtifactValidationError,
        match="size limit",
    ):
        load_artifact(
            path,
            calculate_checksum(content),
        )


def test_stage_release(tmp_path: Path) -> None:
    path, checksum = build_artifact(tmp_path)

    manager = ReleaseManager(tmp_path / "deployment")

    release = manager.stage(load_artifact(path, checksum))

    assert release.is_dir()
    assert (release / "index.html").exists()
    assert (release / "health.json").exists()


def test_activate_release(tmp_path: Path) -> None:
    path, checksum = build_artifact(tmp_path)

    manager = ReleaseManager(tmp_path / "deployment")

    manager.stage(load_artifact(path, checksum))

    manager.activate("1.0.0")

    assert manager.current.is_symlink()
    assert manager.current_version() == "1.0.0"


def test_rollback(tmp_path: Path) -> None:
    manager = ReleaseManager(tmp_path / "deployment")

    for version in ("1.0.0", "1.1.0"):
        path, checksum = build_artifact(
            tmp_path,
            version,
        )

        manager.stage(load_artifact(path, checksum))

    manager.activate("1.0.0")
    manager.activate("1.1.0")
    manager.rollback("1.0.0")

    assert manager.current_version() == "1.0.0"


def test_duplicate_release(tmp_path: Path) -> None:
    path, checksum = build_artifact(tmp_path)

    artifact = load_artifact(path, checksum)

    manager = ReleaseManager(tmp_path / "deployment")

    manager.stage(artifact)

    with pytest.raises(
        ReleaseError,
        match="already exists",
    ):
        manager.stage(artifact)


def test_missing_release(tmp_path: Path) -> None:
    manager = ReleaseManager(tmp_path / "deployment")

    with pytest.raises(ReleaseError):
        manager.activate("9.9.9")


def test_concurrent_deployment_lock(
    tmp_path: Path,
) -> None:
    manager = ReleaseManager(tmp_path / "deployment")

    with (
        manager.lock(),
        pytest.raises(
            ReleaseError,
            match="Another deployment",
        ),
        manager.lock(),
    ):
        pytest.fail("Second deployment acquired lock")


@pytest.mark.parametrize(
    ("status", "version", "expected"),
    [
        ("healthy", "1.0.0", True),
        ("unhealthy", "1.0.0", False),
        ("healthy", "2.0.0", False),
    ],
)
def test_health_verification(
    status: str,
    version: str,
    expected: bool,
) -> None:
    response = httpx.Response(
        200,
        json={
            "status": status,
            "version": version,
        },
        request=httpx.Request(
            "GET",
            "http://localhost/health.json",
        ),
    )

    with patch(
        "httpx.Client.get",
        return_value=response,
    ):
        verifier = DeploymentVerifier(
            "http://localhost/health.json",
            attempts=1,
            interval=0,
        )

        result = verifier.verify("1.0.0")

    assert result.success is expected


def test_verification_timeout() -> None:
    with patch(
        "httpx.Client.get",
        side_effect=httpx.ConnectTimeout("Connection timed out"),
    ):
        verifier = DeploymentVerifier(
            "http://localhost/health.json",
            attempts=3,
            interval=0,
        )

        result = verifier.verify("1.0.0")

    assert not result.success
    assert result.attempts == 3
