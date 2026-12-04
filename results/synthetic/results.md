# TachyCam evaluation, held-out test subjects

> **SYNTHETIC DATA.** These numbers only show that the code works end to end. They are not evidence of clinical accuracy.

Version 0.3.0, config `tuned.yaml` (sha `7b6f085eb8b5`), bootstrap seed 42.
Test: 40 clips from S3, S4. Dev (tuning only, not scored): 40 clips from S1, S2.
Reference: mean of two independent manual counts per clip (mean disagreement 0.7 breaths/min, max 2.0).

## Agreement with the reference (breaths/min)

| Method | n | MAE (95% CI) | Bias | 95% limits of agreement | Within ±2 | Within ±5 |
|---|---|---|---|---|---|---|
| Naive: always predict the dev mean | 40 | 12.25 (10.06-14.30) | +0.10 | -27.8 to +28.0 | 8% | 20% |
| Classic: brightness + FFT (no optical flow) | 40 | 13.93 (8.86-18.98) | -13.67 | -45.9 to +18.5 | 48% | 55% |
| TachyCam, every clip (gate ignored) | 40 | 5.97 (2.60-9.86) | -5.67 | -29.5 to +18.2 | 75% | 80% |
| TachyCam, accepted clips only | 30 | 0.31 (0.18-0.47) | +0.08 | -1.0 to +1.1 | 100% | 100% |

TachyCam gave a reading on **75%** of test clips and asked for a manual recount on the rest.
Of 8 clips where the raw estimate was off by more than 5 breaths/min, the gate refused 8. Of 30 clips within ±2, it wrongly refused 0.

## WHO IMCI fast-breathing decision

| Method | Cutoff | TP | FN | FP | TN | Sensitivity (95% CI) | Specificity (95% CI) |
|---|---|---|---|---|---|---|---|
| Classic: brightness + FFT (no optical flow) | ≥40 | 6 | 10 | 0 | 24 | 38% (18%-61%) | 100% (86%-100%) |
| Classic: brightness + FFT (no optical flow) | ≥50 | 3 | 5 | 0 | 32 | 38% (14%-69%) | 100% (89%-100%) |
| TachyCam, every clip (gate ignored) | ≥40 | 12 | 4 | 0 | 24 | 75% (51%-90%) | 100% (86%-100%) |
| TachyCam, every clip (gate ignored) | ≥50 | 6 | 2 | 0 | 32 | 75% (41%-93%) | 100% (89%-100%) |
| TachyCam, accepted clips only | ≥40 | 12 | 0 | 0 | 18 | 100% (76%-100%) | 100% (82%-100%) |
| TachyCam, accepted clips only | ≥50 | 6 | 0 | 0 | 24 | 100% (61%-100%) | 100% (86%-100%) |

Refused clips are not in the accepted-only rows: in the field they go back to a manual count.

## Where it fails

| Condition | n | Reading given | MAE, every clip | MAE, accepted |
|---|---|---|---|---|
| child_moving | 10 | 0% | 22.95 | n/a |
| low_light | 10 | 100% | 0.35 | 0.35 |
| normal | 10 | 100% | 0.43 | 0.43 |
| small_motion | 10 | 100% | 0.16 | 0.16 |

| Subject | n | Reading given | MAE, every clip | MAE, accepted |
|---|---|---|---|---|
| S3 | 20 | 75% | 6.03 | 0.32 |
| S4 | 20 | 75% | 5.92 | 0.31 |

Refusal reasons: irregular_motion 10, estimates_disagree 10, not_periodic 4.

![Bland-Altman plot](bland_altman.png)
