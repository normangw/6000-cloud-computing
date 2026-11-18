"""Load YAML configs and resolve data paths (local or s3a) from configs/paths.yaml."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


@lru_cache(maxsize=None)
def load(name: str) -> dict:
    """Load configs/<name>.yaml."""
    with open(ROOT / "configs" / f"{name}.yaml") as fh:
        return yaml.safe_load(fh)


def paths_name() -> str:
    """Which configs/<name>.yaml holds the paths. Default 'paths'; set env OPAN_PATHS=paths_s3 to use configs/paths_s3.yaml."""
    return os.environ.get("OPAN_PATHS", "paths")


def base() -> str:
    """Base location: local folder, or s3a://bucket/prefix when mode == 's3'."""
    cfg = load(paths_name())
    if cfg["mode"] == "s3":
        if not cfg["s3"]["base"]:
            raise ValueError(f"{paths_name()}.yaml mode is s3 but s3.base is not set")
        return cfg["s3"]["base"].rstrip("/")
    if os.environ.get("OPAN_BASE"):  # local-mode override; unset = unchanged behaviour
        return os.environ["OPAN_BASE"].rstrip("/")
    return cfg["local"]["base"].rstrip("/")


def path(key: str, *parts: str) -> str:
    """Resolve a folder key (dirs or inputs) plus optional sub-parts to a full string path."""
    cfg = load(paths_name())
    rel = cfg["dirs"].get(key) or cfg["inputs"][key]
    return "/".join([base(), rel.strip("/"), *parts])


def is_s3() -> bool:
    return load(paths_name())["mode"] == "s3"


def op_csv_dir_override(year: int) -> str | None:
    """Optional per-source override: env OPAN_OP_CSV_DIR_<year> = folder holding that year's Open Payments CSV."""
    return os.environ.get(f"OPAN_OP_CSV_DIR_{year}")
