"""Phase 3: HTTP API contract, input validation, and failure modes."""
import importlib
import threading

import pytest
from fastapi.testclient import TestClient

import tachycam.api as api


@pytest.fixture()
def client():
    with TestClient(api.app) as c:
        yield c


def upload(client, path, age=None, name=None, ctype="video/mp4"):
    data = {} if age is None else {"age_months": str(age)}
    with open(path, "rb") as f:
        return client.post("/api/analyze", files={"video": (name or path.name, f, ctype)}, data=data)


def test_health_and_info(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["ffmpeg"] is True and len(h["config_sha"]) == 12
    i = client.get("/api/info").json()
    assert [b["cutoff_bpm"] for b in i["imci_bands"]] == [60, 50, 40]
    assert i["min_seconds"] == 10 and ".webm" in i["accepted_extensions"]
    assert "irregular_motion" in i["refusal_reasons"]


def test_breathing_clip_gets_a_reading_and_triage(client, clips):
    r = upload(client, clips["bpm40"], age=14)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["accepted"] and body["rate_rounded"] == 40
    assert body["triage"] == {"level": "FAST_BREATHING", "cutoff_bpm": 40, "message": body["triage"]["message"]}
    assert body["waveform"]["breath_times_s"] and body["disclaimer"]


def test_no_age_means_no_triage(client, clips):
    body = upload(client, clips["bpm20"]).json()
    assert body["accepted"] and body["rate_rounded"] == 20 and body["triage"] is None


def test_unreliable_clip_returns_no_number(client, clips):
    body = upload(client, clips["still"], age=14).json()
    assert body["accepted"] is False and body["rate_bpm"] is None
    assert body["triage"]["level"] == "RECOUNT" and body["quality"]["messages"]


def test_browser_blob_without_extension_is_accepted(client, clips):
    r = upload(client, clips["bpm30"], name="blob", ctype="video/mp4")
    assert r.status_code == 200 and r.json()["rate_rounded"] == 30


@pytest.mark.parametrize("name,ctype,status", [("notes.txt", "text/plain", 415), ("clip.mp4", "video/mp4", 422)])
def test_non_videos_are_rejected(client, clips, name, ctype, status):
    r = upload(client, clips["bad"], name=name, ctype=ctype)
    assert r.status_code == status


def test_short_clip_is_rejected_with_a_readable_message(client, clips):
    r = upload(client, clips["short"])
    assert r.status_code == 422 and "too short" in r.json()["detail"]


@pytest.mark.parametrize("age", [-1, 5000, "abc"])
def test_bad_age_is_rejected(client, clips, age):
    assert upload(client, clips["bpm30"], age=age).status_code == 422


def test_oversized_upload_is_rejected(client, clips, monkeypatch):
    monkeypatch.setattr(api, "MAX_BYTES", 1000)
    monkeypatch.setattr(api, "MULTIPART_SLACK", 0)
    assert upload(client, clips["bpm30"]).status_code == 413


def test_busy_server_returns_503(client, clips, monkeypatch):
    full = threading.BoundedSemaphore(1)
    full.acquire()
    monkeypatch.setattr(api, "_slots", full)
    monkeypatch.setitem(api.CFG["api"], "queue_timeout_s", 0.05)
    r = upload(client, clips["bpm30"])
    assert r.status_code == 503 and r.headers["retry-after"] == "10"


def test_cors_is_off_by_default_and_configurable(monkeypatch):
    def preflight(app):
        with TestClient(app) as c:
            return c.options("/api/analyze", headers={"Origin": "https://ui.example",
                                                      "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in preflight(api.app).headers
    monkeypatch.setenv("TACHYCAM_CORS_ORIGINS", "https://ui.example")
    try:
        mod = importlib.reload(api)
        assert preflight(mod.app).headers["access-control-allow-origin"] == "https://ui.example"
    finally:
        monkeypatch.delenv("TACHYCAM_CORS_ORIGINS")
        importlib.reload(api)
