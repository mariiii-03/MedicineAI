"""Video in, motion signals out.

1. normalize_video: ffmpeg re-encode to constant fps, small width, no audio, capped length.
   Browser (WebM) and phone recordings often have a variable frame rate and rotation
   metadata; both silently corrupt rate estimates if not fixed here.
2. extract_motion: Farneback optical flow of every frame against the first frame,
   averaged per grid cell. Displacement from a fixed reference (not frame-to-frame
   speed) gives one bump per breath and no accumulated drift.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass

import cv2
import numpy as np


class VideoError(ValueError):
    """The video cannot be analysed. The message is safe to show to users."""


@dataclass
class MotionSignals:
    flow: np.ndarray    # (2 * cells, T): mean x displacement per cell, then mean y, in pixels
    bright: np.ndarray  # (cells, T): mean brightness per cell (input of the classic baseline)
    fs: float           # samples per second

    @property
    def duration_s(self) -> float:
        return self.flow.shape[1] / self.fs


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None


def normalize_video(path: str, cfg: dict) -> str:
    """Return a path to a constant-fps, downscaled, silent copy (or `path` if ffmpeg is missing)."""
    v = cfg["video"]
    if not ffmpeg_available():
        return path
    fd, out = tempfile.mkstemp(suffix=".mp4", prefix="tachycam-")
    os.close(fd)
    cmd = ["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", path,
           "-t", str(v["max_seconds"]), "-vf", f"fps={v['fps']},scale={v['width']}:-2", "-an", out]
    try:  # argument list, no shell: safe with any file name
        subprocess.run(cmd, check=True, capture_output=True, timeout=v["ffmpeg_timeout_s"])
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        os.remove(out)
        raise VideoError("Could not read this video file.") from e
    return out


def _cell_means(img: np.ndarray, gh: int, gw: int) -> np.ndarray:
    h, w = img.shape[0] // gh, img.shape[1] // gw
    return img.reshape(gh, h, gw, w).mean(axis=(1, 3)).ravel()


def extract_motion(path, cfg: dict) -> MotionSignals:
    """Per grid cell: x/y displacement against the first frame, and brightness, for every frame."""
    path = str(path)
    v, (gh, gw) = cfg["video"], cfg["roi"]["grid"]
    src = normalize_video(path, cfg)
    try:
        cap = cv2.VideoCapture(src)
        try:
            fs = cap.get(cv2.CAP_PROP_FPS)
            if not cap.isOpened() or not 5 <= fs <= 120:
                raise VideoError("Could not read this video file.")
            max_frames = int(v["max_seconds"] * fs)
            ref = ref_mean = None
            flows, brights = [], []
            while len(brights) < max_frames:
                ok, frame = cap.read()
                if not ok:
                    break
                h, w = frame.shape[:2]
                if w != v["width"]:  # only needed when ffmpeg is unavailable
                    size = (v["width"], max(gh, round(h * v["width"] / w)))
                    frame = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
                g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                g = g[: g.shape[0] - g.shape[0] % gh, : g.shape[1] - g.shape[1] % gw]
                brights.append(_cell_means(g.astype(np.float32), gh, gw))
                if ref is None:
                    ref, ref_mean = g, float(g.mean())
                # cancel global exposure changes (phone auto-exposure) before measuring motion
                g = np.clip(g.astype(np.float32) + (ref_mean - float(g.mean())), 0, 255).astype(np.uint8)
                f = cv2.calcOpticalFlowFarneback(ref, g, None, 0.5, 3, 15, 3, 5, 1.2, 0)
                flows.append(np.concatenate([_cell_means(f[..., 0], gh, gw), _cell_means(f[..., 1], gh, gw)]))
        finally:
            cap.release()
    finally:
        if src != path:
            os.remove(src)
    if len(brights) < v["min_seconds"] * fs:
        raise VideoError(f"Video is too short. Record at least {v['min_seconds']} seconds.")
    return MotionSignals(np.array(flows, np.float32).T, np.array(brights, np.float32).T, float(fs))
