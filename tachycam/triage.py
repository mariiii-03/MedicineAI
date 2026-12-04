"""WHO IMCI fast-breathing rule (children 0-59 months). Never overrides IMCI danger signs."""
from __future__ import annotations

import math
from dataclasses import dataclass

FAST, NOT_FAST, RECOUNT, OUT_OF_SCOPE = "FAST_BREATHING", "NOT_FAST", "RECOUNT", "OUT_OF_SCOPE"

# (from_months inclusive, to_months exclusive, cutoff breaths/min)
IMCI_BANDS = [(0, 2, 60), (2, 12, 50), (12, 60, 40)]


@dataclass
class Triage:
    level: str
    cutoff_bpm: int | None
    message: str


def imci_cutoff(age_months: float) -> int | None:
    for lo, hi, cutoff in IMCI_BANDS:
        if lo <= age_months < hi:
            return cutoff
    return None


def rounded(rate_bpm: float) -> int:
    """Whole breaths/min, half rounded up: the number the user sees is the number that is classified."""
    return math.floor(rate_bpm + 0.5)


def is_fast(rate_bpm: float, cutoff_bpm: int) -> bool:
    return rounded(rate_bpm) >= cutoff_bpm


def triage(rate_bpm: float, accepted: bool, age_months: float) -> Triage:
    if not accepted:
        return Triage(RECOUNT, None, "No reliable reading. Count breaths manually for a full 60 seconds.")
    cutoff = imci_cutoff(age_months)
    if cutoff is None:
        return Triage(OUT_OF_SCOPE, None, "IMCI fast-breathing cutoffs apply only to children aged 0-59 months.")
    r = rounded(rate_bpm)
    if is_fast(rate_bpm, cutoff):
        return Triage(FAST, cutoff, f"Fast breathing: {r}/min is at or above the {cutoff}/min cutoff for this age. "
                                    "Follow IMCI pneumonia guidance and check danger signs.")
    return Triage(NOT_FAST, cutoff, f"{r}/min is below the {cutoff}/min cutoff for this age. "
                                    "Still check IMCI danger signs.")
