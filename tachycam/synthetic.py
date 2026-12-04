"""Synthetic chest videos with a known breathing rate.

They test the code, not clinical accuracy: real clips are noisier in ways a generator
cannot predict. Never report results on these videos as accuracy.
"""
from __future__ import annotations

import cv2
import numpy as np


def make_video(path: str, bpm: float, seconds: float = 30, fps: int = 30, amp_px: float = 2.0,
               noise: float = 3.0, contrast: float = 1.0, irregular_px: float = 0.0,
               seed: int = 0, size: tuple[int, int] = (320, 240)) -> None:
    """Textured 'chest' patch moving up and down at `bpm` in front of a static background.

    amp_px:       breathing displacement amplitude at `size`, in pixels
    noise:        per-frame sensor noise (std, grey levels)
    contrast:     0-1, lower looks like dim light
    irregular_px: smooth random extra motion (a child shifting, talking)
    """
    rng = np.random.default_rng(seed)
    W, H = size
    tex = cv2.GaussianBlur(rng.uniform(0, 255, (H, W)).astype(np.float32), (0, 0), 2)
    tex = cv2.normalize(tex, None, 30, 220, cv2.NORM_MINMAX)
    tex = 128 + contrast * (tex - 128)
    n = int(seconds * fps)
    wander = np.zeros(n)
    if irregular_px:
        k = max(1, fps // 2)
        w = np.convolve(rng.normal(0, 1, n + k), np.ones(k) / k, mode="same")[:n]
        wander = irregular_px * w / (w.std() + 1e-9)
    y0, y1, x0, x1 = H // 4, H * 5 // 6, W // 4, W * 3 // 4
    out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (W, H))
    try:
        for i in range(n):
            ph = 2 * np.pi * bpm / 60 * i / fps
            d = amp_px * (np.sin(ph) + 0.3 * np.sin(2 * ph)) + wander[i]  # inhale/exhale are not symmetric
            moved = cv2.warpAffine(tex, np.float32([[1, 0, 0], [0, 1, d]]), (W, H), borderMode=cv2.BORDER_REFLECT)
            frame = tex.copy()
            frame[y0:y1, x0:x1] = moved[y0:y1, x0:x1]
            frame += rng.normal(0, noise, frame.shape)
            out.write(cv2.cvtColor(np.clip(frame, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR))
    finally:
        out.release()
