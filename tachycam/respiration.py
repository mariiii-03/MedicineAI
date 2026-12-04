"""Breathing rate from motion signals, with a quality gate that refuses instead of guessing.

band-pass every cell signal -> rank cells by how rhythmic they are -> fuse the strongest
cells that agree -> rate from the spectral peak, cross-checked by counting peaks in time.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, find_peaks, periodogram, sosfiltfilt

REASONS = {
    "irregular_motion": "Movement other than breathing was detected. Keep the child and the camera still.",
    "not_periodic": "No steady breathing rhythm was found.",
    "estimates_disagree": "The two counting methods disagree.",
    "too_little_motion": "Chest movement is too small to measure. Move closer or add light.",
    "edge_of_range": "The rate is at the edge of the measurable range.",
}


@dataclass
class RateEstimate:
    rate_bpm: float          # spectral estimate (primary)
    rate_peaks_bpm: float    # peak-count estimate (cross-check); NaN if under 3 peaks
    concentration: float     # share of band power at the breathing peak, 0-1
    motion_px: float         # typical displacement of the fused cells, pixels
    other_motion_px: float   # displacement of the strongest-moving cells in the frame, pixels
    reasons: list[str]       # REASONS keys explaining a refusal; empty means accepted
    signal: np.ndarray       # fused breathing signal (unitless), sampled at fs
    peaks: np.ndarray        # sample indices of detected breaths
    fs: float
    cells: list[int]         # candidate indices used in the fusion

    @property
    def accepted(self) -> bool:
        return not self.reasons


def bandpass(x: np.ndarray, fs: float, s: dict) -> np.ndarray:
    sos = butter(s["order"], [s["lo_bpm"] / 60, s["hi_bpm"] / 60], btype="band", fs=fs, output="sos")
    return sosfiltfilt(sos, x, axis=-1)


def spectral_peak(x: np.ndarray, fs: float, s: dict) -> tuple[float, float]:
    """Dominant rate (breaths/min) and concentration (band power at the peak and its harmonic)."""
    f, p = periodogram(x, fs=fs, window="hann", nfft=max(8192, len(x)), detrend="linear")
    bpm = f * 60
    band = (bpm >= s["lo_bpm"]) & (bpm <= s["hi_bpm"])
    bpm, p = bpm[band], p[band]
    peak = bpm[np.argmax(p)]
    hw = s["half_width_bpm"]
    near = (np.abs(bpm - peak) <= hw) | (np.abs(bpm - 2 * peak) <= hw)
    return float(peak), float(p[near].sum() / (p.sum() + 1e-12))


def peak_rate(x: np.ndarray, fs: float, s: dict) -> tuple[float, np.ndarray]:
    """Independent second estimate: count breaths in the time domain."""
    peaks, _ = find_peaks(x, distance=max(1, int(fs * 60 / s["hi_bpm"])), prominence=0.5 * np.std(x))
    if len(peaks) < 3:
        return float("nan"), peaks
    return float(60 * fs * (len(peaks) - 1) / (peaks[-1] - peaks[0])), peaks


def estimate_rate(flow: np.ndarray, fs: float, cfg: dict) -> RateEstimate:
    s, q = cfg["signal"], cfg["quality"]
    x = bandpass(flow, fs, s)
    res = [spectral_peak(c, fs, s) for c in x]
    rates, scores = np.array([r[0] for r in res]), np.array([r[1] for r in res])
    order = np.argsort(scores)[::-1]
    best = order[0]
    # fuse only the strongest cells whose own rate agrees with the best cell
    top = [int(i) for i in order[: cfg["roi"]["top_k"]] if abs(rates[i] - rates[best]) <= q["max_disagreement_bpm"]]
    fused = sum((np.sign(np.dot(x[i], x[best])) or 1.0) * scores[i] * x[i] / (x[i].std() + 1e-9) for i in top)
    rate, conc = spectral_peak(fused, fs, s)
    rate_pk, peaks = peak_rate(fused, fs, s)
    cell_motion = x.std(axis=1)
    motion = float(np.median(cell_motion[top]))
    other = float(np.percentile(cell_motion, 90))
    return RateEstimate(rate, rate_pk, conc, motion, other,
                        quality_reasons(rate, rate_pk, conc, motion, other, cfg),
                        np.asarray(fused, np.float32), peaks, fs, top)


def quality_reasons(rate: float, rate_pk: float, conc: float, motion: float, other: float,
                    cfg: dict) -> list[str]:
    """Gate shared by the API and eval/tune.py, so tuning sees exactly what users get."""
    s, q = cfg["signal"], cfg["quality"]
    reasons = []
    # The rhythm must come from the main moving region. If something else moves far more
    # (child shifting, hand-held camera), the "rhythm" may be noise in a quiet corner.
    irregular = other > q["max_other_motion_ratio"] * motion
    if irregular:
        reasons.append("irregular_motion")
    if conc < q["min_concentration"]:
        reasons.append("not_periodic")
    if not abs(rate - rate_pk) <= q["max_disagreement_bpm"]:  # also true when rate_pk is NaN
        reasons.append("estimates_disagree")
    if motion < q["min_motion_px"] and not irregular:  # tiny-motion advice would mislead here
        reasons.append("too_little_motion")
    if min(rate - s["lo_bpm"], s["hi_bpm"] - rate) < s["edge_margin_bpm"]:
        reasons.append("edge_of_range")
    return reasons


def classic_baseline(bright: np.ndarray, fs: float, cfg: dict) -> float:
    """Baseline for the evaluation: brightness change in the clearest cell, spectral peak, no optical flow."""
    x = bandpass(bright, fs, cfg["signal"])
    return max((spectral_peak(c, fs, cfg["signal"]) for c in x), key=lambda r: r[1])[0]
