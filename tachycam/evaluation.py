"""Metrics, baselines and threshold tuning. Tuning only ever sees dev subjects."""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass

import numpy as np

from .dataset import Clip
from .respiration import classic_baseline, estimate_rate, quality_reasons
from .triage import is_fast
from .video import MotionSignals


@dataclass
class Record:
    clip: Clip
    split: str              # "dev" or "test"
    rate: float             # TachyCam spectral estimate
    rate_peaks: float
    concentration: float
    motion_px: float
    other_motion_px: float
    classic: float          # baseline estimate
    reasons: list[str]

    @property
    def ref(self) -> float:
        return self.clip.reference_bpm

    @property
    def accepted(self) -> bool:
        return not self.reasons


def make_record(clip: Clip, m: MotionSignals, cfg: dict) -> Record:
    e = estimate_rate(m.flow, m.fs, cfg)
    split = "dev" if clip.subject in cfg["eval"]["dev_subjects"] else "test"
    return Record(clip, split, e.rate_bpm, e.rate_peaks_bpm, e.concentration, e.motion_px,
                  e.other_motion_px, classic_baseline(m.bright, m.fs, cfg), e.reasons)


def regate(records: list[Record], cfg: dict) -> list[Record]:
    """Re-apply the quality gate with cfg's thresholds (estimates themselves do not change)."""
    out = []
    for r in records:
        r2 = copy.copy(r)
        r2.reasons = quality_reasons(r.rate, r.rate_peaks, r.concentration, r.motion_px, r.other_motion_px, cfg)
        out.append(r2)
    return out


def wilson(k: int, n: int, z: float = 1.96) -> list[float] | None:
    """95% Wilson interval for a proportion; sensible even for small n."""
    if n == 0:
        return None
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [max(0.0, centre - half), min(1.0, centre + half)]


def classification(ref: np.ndarray, est: np.ndarray, cutoff: int) -> dict:
    """IMCI fast-breathing agreement, using the same rounding rule as the API."""
    rf = np.array([is_fast(v, cutoff) for v in ref], bool)
    ef = np.array([is_fast(v, cutoff) for v in est], bool)
    tp, fn = int((rf & ef).sum()), int((rf & ~ef).sum())
    fp, tn = int((~rf & ef).sum()), int((~rf & ~ef).sum())
    return {"cutoff": cutoff, "tp": tp, "fn": fn, "fp": fp, "tn": tn,
            "sensitivity": tp / (tp + fn) if tp + fn else None, "sensitivity_ci95": wilson(tp, tp + fn),
            "specificity": tn / (tn + fp) if tn + fp else None, "specificity_ci95": wilson(tn, tn + fp)}


def score(ref: np.ndarray, est: np.ndarray, ev: dict) -> dict:
    """Agreement with the reference in breaths/min, with a seeded bootstrap CI for MAE."""
    ref, est = np.asarray(ref, float), np.asarray(est, float)
    n = len(ref)
    if n == 0:
        return {"n": 0}
    err = est - ref
    sd = float(err.std(ddof=1)) if n > 1 else 0.0
    rng = np.random.default_rng(ev["seed"])  # identical resamples for every method -> paired comparison
    boot = np.abs(err[rng.integers(0, n, (ev["bootstrap_iters"], n))]).mean(axis=1)
    out = {"n": n, "mae": float(np.abs(err).mean()), "mae_ci95": np.percentile(boot, [2.5, 97.5]).tolist(),
           "rmse": float(np.sqrt((err ** 2).mean())), "bias": float(err.mean()),
           "loa95": [float(err.mean() - 1.96 * sd), float(err.mean() + 1.96 * sd)]}
    for tol in ev["tolerances_bpm"]:
        out[f"within_{tol}"] = float(np.mean(np.abs(err) <= tol))
    out["imci"] = [classification(ref, est, c) for c in ev["imci_cutoffs"]]
    return out


def tune(dev: list[Record], cfg: dict) -> tuple[dict, list[dict]]:
    """Grid-search the gate thresholds on dev records only.

    Choose the setting that accepts the most dev clips while their MAE stays within
    tuning.target_mae_bpm; ties go to the lower MAE. Returns (chosen, full grid).
    """
    if any(r.split != "dev" for r in dev):
        raise ValueError("tune() must only see dev records")
    t = cfg["tuning"]
    grid = []
    for c in t["concentration_grid"]:
        for m in t["motion_px_grid"]:
            trial = copy.deepcopy(cfg)
            trial["quality"]["min_concentration"], trial["quality"]["min_motion_px"] = c, m
            acc = [r for r in regate(dev, trial) if r.accepted]
            mae = float(np.mean([abs(r.rate - r.ref) for r in acc])) if acc else math.inf
            grid.append({"min_concentration": c, "min_motion_px": m, "accepted": len(acc),
                         "coverage": len(acc) / len(dev), "mae": mae,
                         "feasible": len(acc) >= t["min_accepted"] and mae <= t["target_mae_bpm"]})
    feasible = [g for g in grid if g["feasible"]]
    pool = feasible or [g for g in grid if g["accepted"] >= t["min_accepted"]] or grid
    return min(pool, key=lambda g: selection_key(g, cfg)), grid


def selection_key(g: dict, cfg: dict) -> tuple:
    """Most coverage within the MAE target, then lowest MAE. Remaining ties go to the setting
    closest to the hand-set defaults, so a flat plateau never drags a threshold to an extreme."""
    t, q0 = cfg["tuning"], cfg["quality"]
    c_range = (max(t["concentration_grid"]) - min(t["concentration_grid"])) or 1.0
    m_range = math.log(max(t["motion_px_grid"]) / min(t["motion_px_grid"])) or 1.0
    from_default = (abs(g["min_concentration"] - q0["min_concentration"]) / c_range
                    + abs(math.log(g["min_motion_px"] / q0["min_motion_px"])) / m_range)
    return (not g["feasible"], -g["coverage"] if g["feasible"] else 0.0, g["mae"], from_default)


def load_records(labels: list[Clip], signals_dir, cfg: dict) -> list[Record]:
    """Score every labelled clip from its signal file (eval/extract.py makes them)."""
    import pathlib

    from .dataset import load_signals

    signals_dir = pathlib.Path(signals_dir)
    missing = [c.clip_id for c in labels if not (signals_dir / f"{c.clip_id}.npz").exists()]
    if missing:
        raise FileNotFoundError(f"No signal file in {signals_dir} for: {', '.join(missing[:8])}"
                                f"{' ...' if len(missing) > 8 else ''}. Run eval/extract.py first.")
    return [make_record(c, load_signals(signals_dir / f"{c.clip_id}.npz"), cfg) for c in labels]
