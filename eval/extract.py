"""Turn private raw videos into publishable signal files. Videos never leave your machine.

    python eval/extract.py                        # data/labels.csv + data/raw/ -> data/signals/
    python eval/extract.py --labels L --raw DIR --signals DIR [--force]

Each labelled clip_id needs one video named <clip_id>.<mp4|mov|webm|mkv|avi> in --raw.
"""
import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tachycam.config import load_config  # noqa: E402
from tachycam.dataset import load_labels, save_signals  # noqa: E402
from tachycam.video import VideoError, extract_motion  # noqa: E402

VIDEO_EXT = {".mp4", ".mov", ".webm", ".mkv", ".avi"}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--labels", default=ROOT / "data/labels.csv", type=pathlib.Path)
    p.add_argument("--raw", default=ROOT / "data/raw", type=pathlib.Path)
    p.add_argument("--signals", default=ROOT / "data/signals", type=pathlib.Path)
    p.add_argument("--config", default=None)
    p.add_argument("--force", action="store_true", help="re-extract clips that already have a signal file")
    a = p.parse_args(argv)

    cfg = load_config(a.config)
    clips = load_labels(a.labels)
    a.signals.mkdir(parents=True, exist_ok=True)
    problems = []
    for clip in clips:
        out = a.signals / f"{clip.clip_id}.npz"
        if out.exists() and not a.force:
            continue
        videos = [v for v in sorted(a.raw.glob(f"{clip.clip_id}.*")) if v.suffix.lower() in VIDEO_EXT]
        if not videos:
            problems.append(f"{clip.clip_id}: no video in {a.raw}")
            continue
        try:
            m = extract_motion(videos[0], cfg)
        except VideoError as e:
            problems.append(f"{clip.clip_id}: {e}")
            continue
        save_signals(out, m)
        note = ""
        if abs(m.duration_s - clip.duration_s) > 1:
            note = (f"  WARNING: analysed {m.duration_s:.1f} s but labels say {clip.duration_s:g} s; "
                    "counts must cover exactly the analysed part")
        print(f"{clip.clip_id}: {m.duration_s:.1f} s at {m.fs:.0f} fps{note}")
    for msg in problems:
        print("ERROR", msg, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
