"""End to end: video file -> breathing rate, quality verdict, IMCI triage."""
from __future__ import annotations

import math
import time
from dataclasses import asdict, dataclass

from . import DISCLAIMER, __version__
from .respiration import REASONS, RateEstimate, estimate_rate
from .triage import Triage, rounded, triage
from .video import extract_motion


@dataclass
class Analysis:
    estimate: RateEstimate
    triage: Triage | None
    duration_s: float
    processing_ms: int
    config_sha: str

    def to_dict(self, out_hz: float = 10) -> dict:
        """JSON-ready result. rate_bpm is None when the quality gate refuses the reading."""
        e = self.estimate
        step = max(1, round(e.fs / out_hz))  # signal is band-limited to 1.5 Hz, so plain decimation is safe
        sig = e.signal[::step]
        sig = sig / (abs(sig).max() + 1e-9)
        return {
            "version": __version__,
            "config_sha": self.config_sha,
            "accepted": e.accepted,
            "rate_bpm": round(e.rate_bpm, 1) if e.accepted else None,
            "rate_rounded": rounded(e.rate_bpm) if e.accepted else None,
            "raw_estimate_bpm": round(e.rate_bpm, 1),
            "quality": {
                "concentration": round(e.concentration, 3),
                "motion_px": round(e.motion_px, 4),
                "other_motion_px": round(e.other_motion_px, 4),
                "peak_count_bpm": None if math.isnan(e.rate_peaks_bpm) else round(e.rate_peaks_bpm, 1),
                "reasons": list(e.reasons),
                "messages": [REASONS[r] for r in e.reasons],
            },
            "triage": asdict(self.triage) if self.triage else None,
            "waveform": {
                "sample_rate_hz": round(e.fs / step, 3),
                "signal": [round(float(v), 3) for v in sig],
                "breath_times_s": [round(float(p) / e.fs, 2) for p in e.peaks],
            },
            "duration_s": round(self.duration_s, 1),
            "processing_ms": self.processing_ms,
            "disclaimer": DISCLAIMER,
        }


def analyze_video(path, cfg: dict, age_months: float | None = None) -> Analysis:
    t0 = time.perf_counter()
    motion = extract_motion(path, cfg)
    est = estimate_rate(motion.flow, motion.fs, cfg)
    tri = triage(est.rate_bpm, est.accepted, age_months) if age_months is not None else None
    ms = int((time.perf_counter() - t0) * 1000)
    return Analysis(est, tri, motion.duration_s, ms, cfg["_meta"]["sha"])
