"""Phase 2: metrics, label validation, dev-only tuning, and the eval scripts end to end."""
import csv
import importlib.util
import json
import pathlib

import numpy as np
import pytest

from tachycam.dataset import LABEL_COLUMNS, Clip, LabelError, load_labels, save_signals
from tachycam.evaluation import Record, classification, score, tune, wilson
from tachycam.video import MotionSignals

ROOT = pathlib.Path(__file__).resolve().parents[1]
EV = {"seed": 42, "bootstrap_iters": 500, "tolerances_bpm": [2, 5], "imci_cutoffs": [40, 50]}


def script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "eval" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_score_matches_hand_calculation():
    m = score(np.array([10, 20, 30, 40]), np.array([11, 19, 30, 44]), EV)
    assert m["mae"] == pytest.approx(1.5)
    assert m["bias"] == pytest.approx(1.0)
    assert m["rmse"] == pytest.approx(np.sqrt(4.5))
    assert m["loa95"] == pytest.approx([1 - 1.96 * np.sqrt(14 / 3), 1 + 1.96 * np.sqrt(14 / 3)])
    assert m["within_2"] == 0.75 and m["within_5"] == 1.0
    lo, hi = m["mae_ci95"]
    assert 0 <= lo <= 1.5 <= hi <= 4


def test_imci_classification_uses_displayed_rounding():
    k = classification(np.array([36, 44, 52, 38]), np.array([41, 39.4, 52, 39.6]), 40)
    assert (k["tp"], k["fn"], k["fp"], k["tn"]) == (1, 1, 2, 0)
    assert k["sensitivity"] == 0.5 and k["specificity"] == 0.0


def test_wilson_interval():
    assert wilson(0, 0) is None
    assert wilson(5, 10) == pytest.approx([0.2366, 0.7634], abs=1e-3)


def write_labels(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LABEL_COLUMNS)
        w.writeheader()
        w.writerows(rows)


@pytest.mark.parametrize("bad,match", [
    ({"clip_id": "../escape"}, "clip_id"),
    ({"count_a": "many"}, "could not convert"),
    ({"duration_s": "0"}, "duration"),
])
def test_bad_labels_are_rejected(tmp_path, bad, match):
    row = dict(zip(LABEL_COLUMNS, ["S1_12", "S1", "normal", "30", "6", "6", "12"])) | bad
    write_labels(tmp_path / "l.csv", [row])
    with pytest.raises(LabelError, match=match):
        load_labels(tmp_path / "l.csv")


def test_duplicate_clip_ids_are_rejected(tmp_path):
    row = dict(zip(LABEL_COLUMNS, ["S1_12", "S1", "normal", "30", "6", "6", ""]))
    write_labels(tmp_path / "l.csv", [row, row])
    with pytest.raises(LabelError, match="duplicate"):
        load_labels(tmp_path / "l.csv")


def rec(err, conc, motion, split="dev", ref=30.0):
    clip = Clip(f"c{err}{conc}{motion}", "S1", "normal", 60, ref, ref, None)
    return Record(clip, split, ref + err, ref + err, conc, motion, motion, ref, [])


def test_tuning_maximises_coverage_within_mae_target(cfg):
    dev = [rec(0.5, 0.9, 0.5), rec(1.0, 0.65, 0.5), rec(10.0, 0.45, 0.5), rec(0.2, 0.95, 0.006)]
    best, grid = tune(dev, cfg)
    # accepting everything gives MAE 2.9 (> 2.0); dropping the 0.45 clip gives 75% coverage at MAE 0.57.
    # (0.5|0.6, 0.002|0.005) all tie; the tie goes to the one nearest the defaults (0.5, 0.01).
    assert best["feasible"] and best["coverage"] == 0.75
    assert (best["min_concentration"], best["min_motion_px"]) == (0.5, 0.005)
    assert len(grid) == len(cfg["tuning"]["concentration_grid"]) * len(cfg["tuning"]["motion_px_grid"])


def test_tuning_refuses_test_records(cfg):
    with pytest.raises(ValueError, match="dev"):
        tune([rec(0.5, 0.9, 0.5, split="test")], cfg)


def fake_signals(bpm, seed, seconds=30, fs=30.0):
    """Motion traces without a video: 4 'chest' cells breathing, the rest camera noise."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * fs)) / fs
    flow = rng.normal(0, 0.003, (32, len(t)))
    flow[[5, 6, 21, 22]] += 0.5 * np.sin(2 * np.pi * bpm / 60 * t)
    bright = 100 + rng.normal(0, 0.5, (16, len(t)))
    return MotionSignals(flow.astype(np.float32), bright.astype(np.float32), fs)


def test_tune_and_evaluate_scripts_end_to_end(tmp_path):
    signals = tmp_path / "signals"
    signals.mkdir()
    rows = []
    for si, subject in enumerate(["S1", "S2", "S3", "S4"]):
        for bpm in [20, 36, 44, 52]:
            cid = f"{subject}_{bpm}"
            save_signals(signals / f"{cid}.npz", fake_signals(bpm, seed=si * 100 + bpm))
            n = bpm // 2
            rows.append(dict(zip(LABEL_COLUMNS, [cid, subject, "normal", 30, n, n, bpm])))
    write_labels(tmp_path / "labels.csv", rows)

    tuned = tmp_path / "tuned.yaml"
    common = ["--labels", str(tmp_path / "labels.csv"), "--signals", str(signals)]
    assert script("tune").main(common + ["--out", str(tuned)]) == 0
    assert "Gate tuned on dev subjects ['S1', 'S2'] only" in tuned.read_text()

    out = tmp_path / "results"
    assert script("evaluate").main(common + ["--config", str(tuned), "--out", str(out), "--synthetic"]) == 0
    metrics = json.loads((out / "metrics.json").read_text())
    assert metrics["clips"] == {"dev": 8, "test": 8} and metrics["subjects"]["test"] == ["S3", "S4"]
    assert metrics["coverage"] == 1.0
    assert metrics["methods"]["TachyCam, accepted clips only"]["mae"] < 1.0
    assert "SYNTHETIC DATA" in (out / "results.md").read_text()
    assert (out / "bland_altman.png").stat().st_size > 10_000
    with (out / "predictions.csv").open() as f:
        assert len(list(csv.DictReader(f))) == 16
