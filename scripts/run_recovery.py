from app.core.logging import configure_logging
from app.services.recovery_service import run_recovery_cycle


def main() -> None:
    configure_logging()

    successful = run_recovery_cycle()

    print(f"Successful recovery attempts: {successful}")


if __name__ == "__main__":
    main()
