import fcntl
import json
import os
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from app.deployment.artifacts import (
    ReleaseArtifact,
    validate_version,
)


class ReleaseError(RuntimeError):
    pass


class ReleaseManager:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.releases = self.root / "releases"
        self.current = self.root / "current"

        self.releases.mkdir(
            parents=True,
            exist_ok=True,
        )

    @contextmanager
    def lock(self) -> Iterator[None]:
        lock_path = self.root / ".deployment.lock"

        with lock_path.open("a") as lock_file:
            try:
                fcntl.flock(
                    lock_file.fileno(),
                    fcntl.LOCK_EX | fcntl.LOCK_NB,
                )
            except BlockingIOError as exc:
                raise ReleaseError("Another deployment is running") from exc

            try:
                yield
            finally:
                fcntl.flock(
                    lock_file.fileno(),
                    fcntl.LOCK_UN,
                )

    def current_version(self) -> str | None:
        if not self.current.is_symlink():
            return None

        target = self.current.resolve()

        if target.parent != self.releases.resolve():
            raise ReleaseError("Current release points outside release directory")

        if not target.is_dir():
            raise ReleaseError("Current release does not exist")

        validate_version(target.name)

        return target.name

    def stage(
        self,
        artifact: ReleaseArtifact,
    ) -> Path:
        validate_version(artifact.version)

        destination = self.releases / artifact.version

        if destination.exists() or destination.is_symlink():
            raise ReleaseError("Release version already exists")

        temporary = self.releases / f".stage-{uuid4().hex}"

        temporary.mkdir(mode=0o755)

        try:
            (temporary / "index.html").write_text(
                artifact.index_html,
                encoding="utf-8",
            )

            (temporary / "health.json").write_text(
                json.dumps(
                    artifact.health,
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )

            (temporary / "checksum.sha256").write_text(
                artifact.checksum + "\n",
                encoding="utf-8",
            )

            for file in temporary.iterdir():
                file.chmod(0o644)

            temporary.chmod(0o755)
            temporary.rename(destination)

        finally:
            if temporary.exists():
                shutil.rmtree(temporary)

        return destination

    def activate(self, version: str) -> None:
        validate_version(version)

        target = self.releases / version

        if not target.is_dir() or target.is_symlink():
            raise ReleaseError("Requested release does not exist")

        temporary_link = self.root / f".current-{uuid4().hex}"

        try:
            temporary_link.symlink_to(target)

            os.replace(
                temporary_link,
                self.current,
            )

        finally:
            if temporary_link.is_symlink():
                temporary_link.unlink()

    def rollback(self, version: str) -> None:
        self.activate(version)
