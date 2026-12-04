"""Reproduce the TachyCam evaluation from signal files (no videos needed).

    python eval/evaluate.py --config configs/tuned.yaml --out results/real
    python eval/evaluate.py --labels L --signals DIR --config C --out DIR [--synthetic]

Writes results.md, metrics.json, predictions.csv and bland_altman.png to --out.
Only held-out test subjects are scored; dev subjects were used for tuning.
"""
import argparse
import csv
import json
import pathlib
import sys
from collections import Counter

import matplotlib
import numpy as np

matplotlib.use("Agg")
from matplotlib.figure import Figure  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tachycam import __version__  # noqa: E402
from tachycam.config import load_config  # noqa: E402
from tachycam.dataset import load_labels  # noqa: E402
from tachycam.evaluation import load_records, score  # noqa: E402

SYNTHETIC_BANNER = ("> **SYNTHETIC DATA.** These numbers only show that the code works end to end. "
                    "They are not evidence of clinical accuracy.\n")


def f2(v, pct=False):
    if v is None:
        return "n/a"
    return f"{v:.0%}" if pct else f"{v:.2f}"


def ci(v):
    return "n/a" if v is None else f"{v[0]:.0%}-{v[1]:.0%}"


def gate_stats(test, ev) -> dict:
    """Does refusing help? Big errors should be refused, good readings kept."""
    tol_lo, tol_hi = min(ev["tolerances_bpm"]), max(ev["tolerances_bpm"])
    big = [r for r in test if abs(r.rate - r.ref) > tol_hi]
    good = [r for r in test if abs(r.rate - r.ref) <= tol_lo]
    return {"big_error_threshold_bpm": tol_hi, "big_errors": len(big),
            "big_errors_refused": sum(not r.accepted for r in big),
            "good_threshold_bpm": tol_lo, "good_readings": len(good),
            "good_readings_refused": sum(not r.accepted for r in good)}


def group_table(test, key) -> list[dict]:
    rows = []
    for g in sorted({key(r) for r in test}):
        sel = [r for r in test if key(r) == g]
        acc = [r for r in sel if r.accepted]
        rows.append({"group": g, "n": len(sel), "coverage": len(acc) / len(sel),
                     "mae_all": float(np.mean([abs(r.rate - r.ref) for r in sel])),
                     "mae_accepted": float(np.mean([abs(r.rate - r.ref) for r in acc])) if acc else None})
    return rows


def bland_altman(test, path, title):
    ref = np.array([r.ref for r in test])
    est = np.array([r.rate for r in test])
    ok = np.array([r.accepted for r in test])
    mean, diff = (est + ref) / 2, est - ref
    sd = diff.std(ddof=1) if len(diff) > 1 else 0.0
    fig = Figure(figsize=(6.5, 4.2))
    ax = fig.subplots()
    ax.scatter(mean[ok], diff[ok], s=22, label="reading given")
    ax.scatter(mean[~ok], diff[~ok], s=30, marker="x", color="crimson", label="refused (asked to recount)")
    ax.axhline(diff.mean(), color="gray", linewidth=1, label="bias, every clip")
    for y in (diff.mean() - 1.96 * sd, diff.mean() + 1.96 * sd):
        ax.axhline(y, color="gray", linestyle="--", linewidth=1)
    ax.plot([], [], color="gray", linestyle="--", linewidth=1, label="95% limits of agreement, every clip")
    ax.set_xlabel("Mean of TachyCam and reference (breaths/min)")
    ax.set_ylabel("TachyCam minus reference (breaths/min)")
    ax.set_title(title)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--labels", default=ROOT / "data/labels.csv", type=pathlib.Path)
    p.add_argument("--signals", default=ROOT / "data/signals", type=pathlib.Path)
    p.add_argument("--config", default=None)
    p.add_argument("--out", default=ROOT / "results/real", type=pathlib.Path)
    p.add_argument("--synthetic", action="store_true", help="stamp results as synthetic (not clinical evidence)")
    a = p.parse_args(argv)

    cfg = load_config(a.config)
    ev = cfg["eval"]
    recs = load_records(load_labels(a.labels), a.signals, cfg)
    dev = [r for r in recs if r.split == "dev"]
    test = [r for r in recs if r.split == "test"]
    if not dev or not test:
        print("Need clips from both dev subjects (eval.dev_subjects) and held-out test subjects.", file=sys.stderr)
        return 1

    ref = np.array([r.ref for r in test])
    tachy = np.array([r.rate for r in test])
    ok = np.array([r.accepted for r in test])
    dev_mean = float(np.mean([r.ref for r in dev]))
    methods = {
        "Naive: always predict the dev mean": np.full(len(test), dev_mean),
        "Classic: brightness + FFT (no optical flow)": np.array([r.classic for r in test]),
        "TachyCam, every clip (gate ignored)": tachy,
    }
    results = {name: score(ref, est, ev) for name, est in methods.items()}
    results["TachyCam, accepted clips only"] = score(ref[ok], tachy[ok], ev)
    gate = gate_stats(test, ev)
    by_condition = group_table(test, lambda r: r.clip.condition)
    by_subject = group_table(test, lambda r: r.clip.subject)
    reasons = Counter(reason for r in test for reason in r.reasons)
    gaps = [r.clip.counter_gap_bpm for r in recs]
    off_target = [r.clip.clip_id for r in recs if r.clip.target_bpm is not None
                  and abs(r.ref - r.clip.target_bpm) > ev["max_reference_gap_bpm"]]

    a.out.mkdir(parents=True, exist_ok=True)
    summary = {"version": __version__, "config": cfg["_meta"], "synthetic": a.synthetic,
               "clips": {"dev": len(dev), "test": len(test)},
               "subjects": {"dev": sorted({r.clip.subject for r in dev}),
                            "test": sorted({r.clip.subject for r in test})},
               "coverage": float(ok.mean()), "gate": gate, "refusal_reasons": dict(reasons),
               "methods": results, "by_condition": by_condition, "by_subject": by_subject,
               "reference": {"mean_counter_gap_bpm": float(np.mean(gaps)), "max_counter_gap_bpm": float(np.max(gaps)),
                             "clips_far_from_metronome": off_target}}
    (a.out / "metrics.json").write_text(json.dumps(summary, indent=2))
    with (a.out / "predictions.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["clip_id", "subject", "condition", "split", "reference_bpm", "target_bpm", "tachycam_bpm",
                    "peak_count_bpm", "accepted", "reasons", "concentration", "motion_px", "classic_bpm"])
        for r in recs:
            w.writerow([r.clip.clip_id, r.clip.subject, r.clip.condition, r.split, f"{r.ref:.2f}", r.clip.target_bpm,
                        f"{r.rate:.2f}", f"{r.rate_peaks:.2f}", r.accepted, "|".join(r.reasons),
                        f"{r.concentration:.3f}", f"{r.motion_px:.4f}", f"{r.classic:.2f}"])
    bland_altman(test, a.out / "bland_altman.png",
                 ("SYNTHETIC: " if a.synthetic else "") + "TachyCam vs reference, held-out test clips")

    t_lo, t_hi = ev["tolerances_bpm"][0], ev["tolerances_bpm"][-1]
    md = ["# TachyCam evaluation, held-out test subjects", ""]
    if a.synthetic:
        md += [SYNTHETIC_BANNER]
    md += [f"Version {__version__}, config `{pathlib.Path(cfg['_meta']['path']).name}` (sha `{cfg['_meta']['sha']}`), "
           f"bootstrap seed {ev['seed']}.",
           f"Test: {len(test)} clips from {', '.join(summary['subjects']['test'])}. "
           f"Dev (tuning only, not scored): {len(dev)} clips from {', '.join(summary['subjects']['dev'])}.",
           f"Reference: mean of two independent manual counts per clip "
           f"(mean disagreement {np.mean(gaps):.1f} breaths/min, max {np.max(gaps):.1f}).", "",
           "## Agreement with the reference (breaths/min)", "",
           f"| Method | n | MAE (95% CI) | Bias | 95% limits of agreement | Within ±{t_lo} | Within ±{t_hi} |",
           "|---|---|---|---|---|---|---|"]
    for name, m in results.items():
        if not m["n"]:
            md.append(f"| {name} | 0 | n/a | n/a | n/a | n/a | n/a |")
            continue
        within_lo, within_hi = m[f"within_{t_lo}"], m[f"within_{t_hi}"]
        md.append(f"| {name} | {m['n']} | {m['mae']:.2f} ({m['mae_ci95'][0]:.2f}-{m['mae_ci95'][1]:.2f}) | "
                  f"{m['bias']:+.2f} | {m['loa95'][0]:+.1f} to {m['loa95'][1]:+.1f} | "
                  f"{within_lo:.0%} | {within_hi:.0%} |")
    md += ["", f"TachyCam gave a reading on **{ok.mean():.0%}** of test clips and asked for a manual recount on the rest.",
           f"Of {gate['big_errors']} clips where the raw estimate was off by more than {gate['big_error_threshold_bpm']} "
           f"breaths/min, the gate refused {gate['big_errors_refused']}. "
           f"Of {gate['good_readings']} clips within ±{gate['good_threshold_bpm']}, it wrongly refused "
           f"{gate['good_readings_refused']}.", "",
           "## WHO IMCI fast-breathing decision", "",
           "| Method | Cutoff | TP | FN | FP | TN | Sensitivity (95% CI) | Specificity (95% CI) |",
           "|---|---|---|---|---|---|---|---|"]
    for name in ["Classic: brightness + FFT (no optical flow)", "TachyCam, every clip (gate ignored)",
                 "TachyCam, accepted clips only"]:
        for k in results[name].get("imci", []):
            md.append(f"| {name} | ≥{k['cutoff']} | {k['tp']} | {k['fn']} | {k['fp']} | {k['tn']} | "
                      f"{f2(k['sensitivity'], True)} ({ci(k['sensitivity_ci95'])}) | "
                      f"{f2(k['specificity'], True)} ({ci(k['specificity_ci95'])}) |")
    md += ["", "Refused clips are not in the accepted-only rows: in the field they go back to a manual count.", "",
           "## Where it fails", "", "| Condition | n | Reading given | MAE, every clip | MAE, accepted |",
           "|---|---|---|---|---|"]
    md += [f"| {g['group']} | {g['n']} | {g['coverage']:.0%} | {g['mae_all']:.2f} | {f2(g['mae_accepted'])} |"
           for g in by_condition]
    md += ["", "| Subject | n | Reading given | MAE, every clip | MAE, accepted |", "|---|---|---|---|---|"]
    md += [f"| {g['group']} | {g['n']} | {g['coverage']:.0%} | {g['mae_all']:.2f} | {f2(g['mae_accepted'])} |"
           for g in by_subject]
    md += ["", "Refusal reasons: " + (", ".join(f"{k} {v}" for k, v in reasons.most_common()) or "none") + ".", ""]
    if off_target:
        md += [f"Reference far from the metronome (> {ev['max_reference_gap_bpm']} breaths/min) in: "
               f"{', '.join(off_target)}. The manual counts are used as the reference anyway.", ""]
    md += ["![Bland-Altman plot](bland_altman.png)", ""]
    (a.out / "results.md").write_text("\n".join(md))
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
