"""Paths and configuration loading."""

from __future__ import annotations

import hashlib
import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = Path(os.environ.get("KYB_CONFIG_DIR", ROOT / "config"))
REFERENCE_DIR = CONFIG_DIR / "reference"
DATA_DIR = Path(os.environ.get("KYB_DATA_DIR", ROOT / "data"))


@lru_cache
def rules_config() -> dict:
    return yaml.safe_load((CONFIG_DIR / "rules.yaml").read_text("utf-8"))


@lru_cache
def reference(name: str) -> dict:
    return yaml.safe_load((REFERENCE_DIR / name).read_text("utf-8"))


def file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def reference_versions() -> dict[str, str]:
    """Content hashes of every reference file, recorded with each check."""
    return {p.name: file_digest(p) for p in sorted(REFERENCE_DIR.iterdir()) if p.is_file()}
