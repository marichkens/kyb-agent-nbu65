import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("KYB_EXTRACTOR", "parser")
os.environ.setdefault("KYB_SKIP_DOTENV", "1")  # tests never pick up a local .env or API key


@pytest.fixture(autouse=True)
def _tmp_data(tmp_path, monkeypatch):
    monkeypatch.setenv("KYB_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("KYB_UI_PASSWORD", raising=False)


@pytest.fixture(scope="session")
def expected() -> dict:
    return json.loads((ROOT / "samples" / "expected.json").read_text("utf-8"))
