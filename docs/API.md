# TachyCam API (contract for the Phase 4 frontend)

Base URL: wherever the backend runs, e.g. `http://127.0.0.1:8000` locally (`make api`) or the
Hugging Face Space URL. Interactive docs with a "Try it out" button: `GET /docs`.

## `GET /api/health`
```json
{"status": "ok", "version": "0.3.0", "ffmpeg": true, "config_sha": "98648685b258"}
```
`ffmpeg: false` means browser WebM uploads may be read wrongly; treat the server as unhealthy.

## `GET /api/info`
Limits and texts the UI should show instead of hard-coding them:
```json
{
  "version": "0.3.0",
  "disclaimer": "Research prototype, not a medical device. ...",
  "accepted_extensions": [".3gp", ".avi", ".m4v", ".mkv", ".mov", ".mp4", ".webm"],
  "max_upload_mb": 50, "min_seconds": 10, "max_seconds": 60,
  "measurable_range_bpm": [6, 90],
  "imci_bands": [{"from_months": 0, "to_months": 2, "cutoff_bpm": 60},
                 {"from_months": 2, "to_months": 12, "cutoff_bpm": 50},
                 {"from_months": 12, "to_months": 60, "cutoff_bpm": 40}],
  "refusal_reasons": {"irregular_motion": "Movement other than breathing was detected. ...", "...": "..."}
}
```

## `POST /api/analyze`
`multipart/form-data`:

| field | required | notes |
|---|---|---|
| `video` | yes | 10-60 s chest video, max 50 MB. A MediaRecorder blob is fine: send it with filename `recording.webm` (or any name) and its MIME type. |
| `age_months` | no | 0-1200. Enables IMCI triage. Ages 60+ months give `OUT_OF_SCOPE`. |

```bash
curl -F "video=@clip.mp4;type=video/mp4" -F "age_months=8" http://127.0.0.1:8000/api/analyze
```

Response `200` (real output for a synthetic 36 breaths/min clip, waveform shortened):
```json
{
  "version": "0.3.0",
  "config_sha": "98648685b258",
  "accepted": true,
  "rate_bpm": 36.0,
  "rate_rounded": 36,
  "raw_estimate_bpm": 36.0,
  "quality": {"concentration": 0.994, "motion_px": 0.4287, "other_motion_px": 0.5876,
              "peak_count_bpm": 36.0, "reasons": [], "messages": []},
  "triage": {"level": "NOT_FAST", "cutoff_bpm": 50,
             "message": "36/min is below the 50/min cutoff for this age. Still check IMCI danger signs."},
  "waveform": {"sample_rate_hz": 10.0, "signal": [0.12, 0.35, "..."], "breath_times_s": [0.33, 2.0, 3.67]},
  "duration_s": 30.0,
  "processing_ms": 4901,
  "disclaimer": "Research prototype, not a medical device. ..."
}
```

When the quality gate refuses (`accepted: false`): `rate_bpm` and `rate_rounded` are `null`,
`triage.level` is `RECOUNT`, and `quality.messages` says why in plain words.

`triage.level` is one of `FAST_BREATHING`, `NOT_FAST`, `RECOUNT`, `OUT_OF_SCOPE`, or `triage` is
`null` when no age was sent.

### Rules for the frontend
1. Show `rate_rounded` as the reading. Never show `raw_estimate_bpm`; it exists for debugging
   and evaluation, and it is unreliable exactly when `accepted` is false.
2. On `RECOUNT`, show `quality.messages` and ask for a manual 60-second count or a new video.
3. Always show `disclaimer`. Do not use color alone for the result; also show the words.
4. `waveform.signal` (scaled to -1..1, 10 samples/s) and `breath_times_s` are for the
   "each mark is one breath" chart.

## Errors
Body: `{"detail": "<message safe to show>"}`. Validation errors (422 on fields) have
`detail` as a list from FastAPI.

| status | when |
|---|---|
| 413 | upload over `max_upload_mb` |
| 415 | not a video type |
| 422 | unreadable video, shorter than `min_seconds`, empty file, or bad `age_months` |
| 503 | server busy (`Retry-After: 10`); retry after a few seconds |

## Browser access (CORS)
Same-origin only by default. If the frontend is hosted elsewhere, start the API with
`TACHYCAM_CORS_ORIGINS="https://your-frontend.example,http://localhost:5173"`.
