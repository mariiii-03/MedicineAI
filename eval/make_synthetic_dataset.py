"""Build a synthetic dataset that exercises the whole evaluation (NOT clinical evidence).

    python eval/make_synthetic_dataset.py --out data/synthetic

Same layout as the real dataset: <out>/raw/*.mp4 and <out>/labels.csv.
Manual counts are simulated from the true rate, with an occasional one-breath slip.
"""
import argparse
import csv
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tachycam.dataset import LABEL_COLUMNS  # noqa: E402
from tachycam.synthetic import make_video  # noqa: E402

SUBJECTS = ["S1", "S2", "S3", "S4"]
RATES = [12, 24, 36, 44, 52]  # either side of the IMCI 40 and 50 cutoffs
CONDITIONS = {
    "normal": dict(amp_px=2.0, noise=3.0),
    "low_light": dict(amp_px=1.0, noise=10.0, contrast=0.4),
    "small_motion": dict(amp_px=0.3, noise=4.0),
    "child_moving": dict(amp_px=2.0, noise=3.0, irregular_px=4.0),
}
SECONDS = 30


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", default=ROOT / "data/synthetic", type=pathlib.Path)
    p.add_argument("--seed", type=int, default=42)
    a = p.parse_args(argv)

    raw = a.out / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(a.seed)
    rows = []
    for si, subject in enumerate(SUBJECTS):
        for bpm in RATES:
            for ci, (cond, params) in enumerate(CONDITIONS.items()):
                clip_id = f"{subject}_{bpm}_{cond}"
                path = raw / f"{clip_id}.mp4"
                if not path.exists():
                    make_video(str(path), bpm, seconds=SECONDS, seed=a.seed + 1000 * si + 10 * bpm + ci, **params)
                true_count = bpm * SECONDS / 60
                count_a = round(true_count)
                count_b = count_a + int(rng.choice([-1, 0, 0, 0, 1]))
                rows.append(dict(zip(LABEL_COLUMNS, [clip_id, subject, cond, SECONDS, count_a, count_b, bpm])))
        print(f"{subject}: {len(RATES) * len(CONDITIONS)} clips")
    with (a.out / "labels.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LABEL_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} clips -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
