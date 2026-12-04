"""Command line, so the backend is usable before the frontend exists.

    python -m tachycam analyze VIDEO [--age-months 14] [--json] [--config PATH]
    python -m tachycam synth OUT.mp4 --bpm 44 [--seconds 30] [--amp-px 2] [--noise 3]
"""
from __future__ import annotations

import argparse
import json
import sys

from .config import load_config
from .pipeline import analyze_video
from .synthetic import make_video
from .video import VideoError


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m tachycam")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze", help="breathing rate of a chest video")
    a.add_argument("video")
    a.add_argument("--age-months", type=float, default=None, help="child's age for the IMCI cutoff")
    a.add_argument("--config", default=None)
    a.add_argument("--json", action="store_true", help="print the full JSON result")
    s = sub.add_parser("synth", help="write a synthetic chest video with a known rate")
    s.add_argument("out")
    s.add_argument("--bpm", type=float, required=True)
    s.add_argument("--seconds", type=float, default=30)
    s.add_argument("--amp-px", type=float, default=2.0)
    s.add_argument("--noise", type=float, default=3.0)
    s.add_argument("--seed", type=int, default=0)
    args = p.parse_args(argv)

    if args.cmd == "synth":
        make_video(args.out, args.bpm, seconds=args.seconds, amp_px=args.amp_px, noise=args.noise, seed=args.seed)
        print(f"wrote {args.out} ({args.bpm} breaths/min, {args.seconds} s)")
        return 0

    cfg = load_config(args.config)
    try:
        result = analyze_video(args.video, cfg, args.age_months).to_dict(cfg["waveform"]["out_hz"])
    except VideoError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
        return 0
    q = result["quality"]
    if result["accepted"]:
        print(f"Breathing rate: {result['rate_rounded']} breaths/min")
    else:
        print("No reliable reading: " + " ".join(q["messages"]))
    if result["triage"]:
        print(f"IMCI: {result['triage']['level']} - {result['triage']['message']}")
    print(f"quality: concentration {q['concentration']}, motion {q['motion_px']} px, "
          f"peak count {q['peak_count_bpm']} | {result['duration_s']} s clip, {result['processing_ms']} ms")
    return 0


if __name__ == "__main__":
    sys.exit(main())
