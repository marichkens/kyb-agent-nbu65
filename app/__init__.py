"""KYB agent (NBU Regulation No.65)."""

import os
from pathlib import Path

__version__ = "0.1.0"


def _load_dotenv(path: Path) -> None:
    """Load KEY=VALUE lines from .env into the environment (existing variables win).
    Docker Compose passes .env itself; this covers local runs."""
    if not path.is_file():
        return
    for line in path.read_text("utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and value and key not in os.environ:
            os.environ[key] = value


if not os.environ.get("KYB_SKIP_DOTENV"):
    _load_dotenv(Path(__file__).resolve().parents[1] / ".env")
