"""Dataset files: labels.csv (manual breath counts) and one signal file (.npz) per clip.

Signal files hold only per-cell motion and brightness traces. They cannot show a face
or a body, so they can be published; the raw videos stay private (data/raw is gitignored).
"""
from __future__ import annotations

import csv
import pathlib
import re
from dataclasses import dataclass

import numpy as np

from .video import MotionSignals

LABEL_COLUMNS = ["clip_id", "subject", "condition", "duration_s", "count_a", "count_b", "target_bpm"]
_SAFE_ID = re.compile(r"^[A-Za-z0-9_.-]+$")  # clip ids become file names: no paths, no surprises


class LabelError(ValueError):
    pass


@dataclass(frozen=True)
class Clip:
    clip_id: str
    subject: str
    condition: str
    duration_s: float
    count_a: float          # breaths counted by person A over the whole clip
    count_b: float          # breaths counted independently by person B
    target_bpm: float | None  # metronome rate, if one was used

    @property
    def reference_bpm(self) -> float:
        """Reference standard: mean of the two manual counts, per minute."""
        return (self.count_a + self.count_b) / 2 * 60 / self.duration_s

    @property
    def counter_gap_bpm(self) -> float:
        return abs(self.count_a - self.count_b) * 60 / self.duration_s


def load_labels(path) -> list[Clip]:
    path = pathlib.Path(path)
    with path.open(newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in LABEL_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise LabelError(f"{path}: missing columns: {', '.join(missing)}")
        clips, seen = [], set()
        for line, row in enumerate(reader, start=2):
            try:
                clip = Clip(
                    clip_id=row["clip_id"].strip(), subject=row["subject"].strip(),
                    condition=row["condition"].strip() or "unspecified",
                    duration_s=float(row["duration_s"]), count_a=float(row["count_a"]),
                    count_b=float(row["count_b"]),
                    target_bpm=float(row["target_bpm"]) if row["target_bpm"].strip() else None)
            except (TypeError, ValueError) as e:
                raise LabelError(f"{path}:{line}: {e}") from e
            if not _SAFE_ID.match(clip.clip_id) or not clip.subject:
                raise LabelError(f"{path}:{line}: clip_id must be letters, digits, _ . - and subject is required")
            if clip.clip_id in seen:
                raise LabelError(f"{path}:{line}: duplicate clip_id {clip.clip_id}")
            if clip.duration_s <= 0 or clip.count_a < 0 or clip.count_b < 0:
                raise LabelError(f"{path}:{line}: duration must be > 0 and counts >= 0")
            seen.add(clip.clip_id)
            clips.append(clip)
    if not clips:
        raise LabelError(f"{path}: no clips")
    return clips


def save_signals(path, m: MotionSignals) -> None:
    np.savez_compressed(path, flow=m.flow, bright=m.bright, fs=m.fs)


def load_signals(path) -> MotionSignals:
    with np.load(path) as z:
        return MotionSignals(z["flow"], z["bright"], float(z["fs"]))
