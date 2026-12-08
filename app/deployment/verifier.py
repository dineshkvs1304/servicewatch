import time
from dataclasses import dataclass

import httpx


@dataclass(frozen=True)
class VerificationResult:
    success: bool
    message: str
    attempts: int


class DeploymentVerifier:
    def __init__(
        self,
        url: str,
        timeout: float = 5,
        attempts: int = 3,
        interval: float = 2,
    ) -> None:
        self.url = url
        self.timeout = timeout
        self.attempts = attempts
        self.interval = interval

    def verify(
        self,
        expected_version: str,
    ) -> VerificationResult:
        message = "Verification not performed"

        with httpx.Client(
            timeout=self.timeout,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            for attempt in range(
                1,
                self.attempts + 1,
            ):
                try:
                    response = client.get(self.url)

                    response.raise_for_status()

                    payload = response.json()

                    if not isinstance(payload, dict):
                        message = "Invalid health response"

                    elif payload.get("version") != expected_version:
                        message = "Unexpected deployed version"

                    elif payload.get("status") != "healthy":
                        message = "Application reported unhealthy"

                    else:
                        return VerificationResult(
                            success=True,
                            message=("Application health and version verified"),
                            attempts=attempt,
                        )

                except (httpx.HTTPError, ValueError) as exc:
                    message = str(exc)[:1000]

                if attempt < self.attempts:
                    time.sleep(self.interval)

        return VerificationResult(
            success=False,
            message=message,
            attempts=self.attempts,
        )
