import pathlib

import pytest

from tachycam.config import load_config
from tachycam.synthetic import make_video


@pytest.fixture(scope="session")
def cfg():
    return load_config()


@pytest.fixture(scope="session")
def clips(tmp_path_factory) -> dict[str, pathlib.Path]:
    """Synthetic videos shared by all tests (generated once per test run)."""
    d = tmp_path_factory.mktemp("clips")
    specs = {f"bpm{b}": dict(bpm=b) for b in (10, 20, 30, 40, 50, 60)}
    specs |= {
        "still": dict(bpm=30, amp_px=0.0),
        "wandering": dict(bpm=30, amp_px=0.0, irregular_px=3.0, seed=7),
        "short": dict(bpm=30, seconds=5),
    }
    paths = {}
    for name, spec in specs.items():
        p = d / f"{name}.mp4"
        make_video(str(p), **({"seconds": 20} | spec))
        paths[name] = p
    bad = d / "not_a_video.mp4"
    bad.write_bytes(b"this is not a video")
    paths["bad"] = bad
    return paths
