"""Load and check the YAML config."""
from __future__ import annotations

import hashlib
import pathlib

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "configs" / "default.yaml"

REQUIRED = {
    "video": ["fps", "width", "min_seconds", "max_seconds", "ffmpeg_timeout_s"],
    "roi": ["grid", "top_k"],
    "signal": ["lo_bpm", "hi_bpm", "order", "half_width_bpm", "edge_margin_bpm"],
    "quality": ["min_concentration", "max_disagreement_bpm", "min_motion_px", "max_other_motion_ratio"],
    "waveform": ["out_hz"],
    "api": ["max_upload_mb", "max_concurrent", "queue_timeout_s"],
    "eval": ["dev_subjects", "seed", "bootstrap_iters", "tolerances_bpm", "imci_cutoffs",
             "max_reference_gap_bpm"],
    "tuning": ["target_mae_bpm", "min_accepted", "concentration_grid", "motion_px_grid"],
}


def load_config(path: str | pathlib.Path | None = None) -> dict:
    """Read a config file (default: configs/default.yaml).

    Adds cfg["_meta"] = {"path", "sha"}; the sha goes into every result so any
    number can be traced back to the exact config that produced it.
    """
    path = pathlib.Path(path) if path else DEFAULT_CONFIG
    text = path.read_text()
    cfg = yaml.safe_load(text) or {}
    missing = [f"{sec}.{key}" for sec, keys in REQUIRED.items() for key in keys
               if key not in (cfg.get(sec) or {})]
    if missing:
        raise ValueError(f"{path}: missing config keys: {', '.join(missing)}")
    cfg["_meta"] = {"path": str(path), "sha": hashlib.sha256(text.encode()).hexdigest()[:12]}
    return cfg
