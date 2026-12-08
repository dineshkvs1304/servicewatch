import hashlib
import hmac
import json
import re
from dataclasses import dataclass
from pathlib import Path

VERSION_PATTERN = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")

MAX_ARTIFACT_BYTES = 1024 * 1024


class ArtifactValidationError(RuntimeError):
    pass


@dataclass(frozen=True)
class ReleaseArtifact:
    version: str
    index_html: str
    health: dict[str, str]
    checksum: str
    source: Path


def validate_version(version: str) -> None:
    if len(version) > 100 or VERSION_PATTERN.fullmatch(version) is None:
        raise ArtifactValidationError("Invalid release version")


def calculate_checksum(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def load_artifact(
    path: Path,
    expected_checksum: str,
) -> ReleaseArtifact:
    try:
        with path.open("rb") as source:
            content = source.read(MAX_ARTIFACT_BYTES + 1)
    except OSError as exc:
        raise ArtifactValidationError("Unable to read release artifact") from exc

    if len(content) > MAX_ARTIFACT_BYTES:
        raise ArtifactValidationError("Release artifact exceeds size limit")

    actual_checksum = calculate_checksum(content)

    if not hmac.compare_digest(
        actual_checksum,
        expected_checksum.lower(),
    ):
        raise ArtifactValidationError("Artifact checksum mismatch")

    try:
        payload = json.loads(content)
    except (ValueError, UnicodeError) as exc:
        raise ArtifactValidationError("Artifact contains invalid JSON") from exc

    if not isinstance(payload, dict):
        raise ArtifactValidationError("Artifact must be a JSON object")

    version = payload.get("version")
    index_html = payload.get("index_html")
    health = payload.get("health")

    if not isinstance(version, str):
        raise ArtifactValidationError("Release version is missing")

    validate_version(version)

    if not isinstance(index_html, str) or not index_html.strip():
        raise ArtifactValidationError("Application content is missing")

    if not isinstance(health, dict):
        raise ArtifactValidationError("Health configuration is missing")

    if health.get("version") != version:
        raise ArtifactValidationError("Health version does not match release")

    status = health.get("status")

    if status not in ("healthy", "unhealthy"):
        raise ArtifactValidationError("Invalid health status")

    return ReleaseArtifact(
        version=version,
        index_html=index_html,
        health={
            "status": status,
            "version": version,
        },
        checksum=actual_checksum,
        source=path,
    )
