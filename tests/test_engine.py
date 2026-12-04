"""Phase 1: analysis engine on synthetic videos with known rates."""
import json

import pytest

from tachycam.__main__ import main as cli
from tachycam.config import load_config
from tachycam.pipeline import analyze_video
from tachycam.video import VideoError


@pytest.mark.parametrize("bpm", [10, 20, 30, 40, 50, 60])
def test_known_rate_is_measured(clips, cfg, bpm):
    e = analyze_video(clips[f"bpm{bpm}"], cfg).estimate
    assert e.accepted, e.reasons
    assert abs(e.rate_bpm - bpm) <= 1.0
    assert abs(e.rate_peaks_bpm - bpm) <= 1.0


def test_no_breathing_is_refused(clips, cfg):
    e = analyze_video(clips["still"], cfg).estimate
    assert not e.accepted
    assert "too_little_motion" in e.reasons


def test_irregular_motion_without_breathing_is_refused(clips, cfg):
    e = analyze_video(clips["wandering"], cfg).estimate
    assert not e.accepted, f"accepted a fake rate of {e.rate_bpm:.1f}"
    assert "irregular_motion" in e.reasons and "too_little_motion" not in e.reasons


def test_short_video_is_rejected(clips, cfg):
    with pytest.raises(VideoError, match="too short"):
        analyze_video(clips["short"], cfg)


def test_garbage_file_is_rejected(clips, cfg):
    with pytest.raises(VideoError):
        analyze_video(clips["bad"], cfg)


def test_result_contract(clips, cfg):
    ok = analyze_video(clips["bpm40"], cfg, age_months=14).to_dict()
    assert ok["accepted"] and ok["rate_rounded"] == 40
    assert ok["triage"]["level"] == "FAST_BREATHING" and ok["triage"]["cutoff_bpm"] == 40
    assert ok["waveform"]["sample_rate_hz"] == 10
    assert len(ok["waveform"]["signal"]) == pytest.approx(20 * 10, abs=2)
    assert len(ok["waveform"]["breath_times_s"]) == pytest.approx(40 * 20 / 60, abs=2)
    json.dumps(ok)  # must be JSON-serialisable

    refused = analyze_video(clips["still"], cfg, age_months=14).to_dict()
    assert refused["rate_bpm"] is None and refused["rate_rounded"] is None
    assert refused["triage"]["level"] == "RECOUNT"
    assert refused["quality"]["messages"]


def test_cli(clips, capsys):
    assert cli(["analyze", str(clips["bpm30"]), "--age-months", "6"]) == 0
    out = capsys.readouterr().out
    assert "30 breaths/min" in out and "NOT_FAST" in out
    assert cli(["analyze", str(clips["bad"])]) == 2


def test_config_must_be_complete(tmp_path):
    p = tmp_path / "broken.yaml"
    p.write_text("video: {fps: 30}\n")
    with pytest.raises(ValueError, match="missing config keys"):
        load_config(p)
