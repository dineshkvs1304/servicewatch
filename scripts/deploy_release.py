import argparse
from pathlib import Path

from app.deployment.artifacts import (
    ArtifactValidationError,
)
from app.deployment.releases import ReleaseError
from app.services.deployment_service import deploy_release


def main() -> None:
    parser = argparse.ArgumentParser(description="Deploy a validated application release")

    parser.add_argument(
        "artifact",
        type=Path,
    )

    parser.add_argument(
        "--checksum",
        required=True,
    )

    args = parser.parse_args()

    try:
        deployment_id, status = deploy_release(
            args.artifact,
            args.checksum,
        )

    except (
        ArtifactValidationError,
        ReleaseError,
    ) as exc:
        print(f"Deployment rejected: {exc}")
        raise SystemExit(1) from exc

    print(f"Deployment ID: {deployment_id}")
    print(f"Deployment status: {status}")

    if status != "successful":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
