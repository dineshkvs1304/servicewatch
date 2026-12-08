import argparse
import json
from pathlib import Path

from app.deployment.artifacts import (
    calculate_checksum,
    validate_version,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a versioned demo release")

    parser.add_argument("version")

    parser.add_argument(
        "--unhealthy",
        action="store_true",
        help="Build a deliberately unhealthy test release",
    )

    args = parser.parse_args()

    validate_version(args.version)

    status = "unhealthy" if args.unhealthy else "healthy"

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>ServiceWatch Demo</title>
    <style>
        body {{
            font-family: Arial, sans-serif;
            background: #f1f5f9;
            color: #1e293b;
            padding: 60px;
        }}
        main {{
            max-width: 700px;
            margin: auto;
            background: white;
            padding: 40px;
            border-radius: 12px;
        }}
        code {{
            color: #2563eb;
        }}
    </style>
</head>
<body>
    <main>
        <h1>ServiceWatch Demo Application</h1>
        <p>Release version: <code>{args.version}</code></p>
        <p>Application health: {status}</p>
        <p>Managed by the ServiceWatch deployment engine.</p>
    </main>
</body>
</html>
"""

    payload = {
        "version": args.version,
        "index_html": html,
        "health": {
            "status": status,
            "version": args.version,
        },
    }

    directory = Path("artifacts")
    directory.mkdir(exist_ok=True)

    artifact = directory / f"release-{args.version}.json"

    checksum_file = artifact.with_suffix(".sha256")

    content = (json.dumps(payload, indent=2) + "\n").encode("utf-8")

    checksum = calculate_checksum(content)

    artifact.write_bytes(content)

    checksum_file.write_text(
        checksum + "\n",
        encoding="utf-8",
    )

    print(f"Release: {args.version}")
    print(f"Health: {status}")
    print(f"Artifact: {artifact}")
    print(f"SHA-256: {checksum}")


if __name__ == "__main__":
    main()
