"""Load YAML configs and resolve data paths (local or s3a) from configs/paths.yaml."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


@lru_cache(maxsize=None)
def load(name: str) -> dict:
    """Load configs/<name>.yaml."""
    with open(ROOT / "configs" / f"{name}.yaml") as fh:
        return yaml.safe_load(fh)


def base() -> str:
    """Base location: local folder, or s3a://bucket/prefix when mode == 's3'."""
    cfg = load("paths")
    if cfg["mode"] == "s3":
        if not cfg["s3"]["base"]:
            raise ValueError("paths.yaml mode is s3 but s3.base is not set")
        return cfg["s3"]["base"].rstrip("/")
    return cfg["local"]["base"].rstrip("/")


def path(key: str, *parts: str) -> str:
    """Resolve a folder key (dirs or inputs) plus optional sub-parts to a full string path."""
    cfg = load("paths")
    rel = cfg["dirs"].get(key) or cfg["inputs"][key]
    return "/".join([base(), rel.strip("/"), *parts])


def is_s3() -> bool:
    return load("paths")["mode"] == "s3"
