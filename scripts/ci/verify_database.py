from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import engine


def main() -> int:
    settings = get_settings()

    if settings.app_env != "testing":
        print("Unsafe environment: expected testing.")
        return 1

    if settings.recovery_enabled:
        print("Unsafe environment: recovery is enabled.")
        return 1

    with engine.connect() as connection:
        database = connection.scalar(text("SELECT current_database()"))

        username = connection.scalar(text("SELECT current_user"))

    if database != "servicewatch_ci":
        print("Unsafe database: expected servicewatch_ci.")
        return 1

    if username != "servicewatch_ci":
        print("Unsafe database account.")
        return 1

    print("CI database isolation verified.")
    print(f"Database: {database}")
    print(f"Database account: {username}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
