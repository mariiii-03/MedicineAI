# Phase 4: frontend (built, in `frontend/`)

The backend (Phases 1-3) is complete and tested. Phase 4 adds the screen a health worker or
a judge uses. It talks only to the API in [API.md](API.md).

## Must have
1. **One page, no install.** Opens from a link on a phone or laptop.
2. **Record or upload.** `getUserMedia({video: {facingMode: "environment"}, audio: false})`
   (rear camera on phones), a framing guide ("chest fills this box, no face"), a 30 s countdown,
   and `MediaRecorder` to a WebM/MP4 blob. Upload from the gallery as a fallback.
3. **Age input** in months or years, converted to `age_months`.
4. **Send** with `FormData` to `POST /api/analyze`; show progress (analysis takes about 5 s).
5. **Result states**, each with words and not color alone:
   - `FAST_BREATHING`: the rate, the cutoff, "follow IMCI pneumonia guidance".
   - `NOT_FAST`: the rate, the cutoff, "still check danger signs".
   - `RECOUNT`: no number; show `quality.messages` and "count manually for 60 seconds".
   - `OUT_OF_SCOPE`: the rate, "IMCI cutoffs are for children under 5".
6. **Breathing chart** from `waveform.signal` with a mark at each `breath_times_s`.
7. **Disclaimer** from `/api/info` always visible.
8. **Errors** 413/415/422/503 shown with the API's `detail` text; retry on 503.

## Nice to have
- Sample clips so judges can try it without filming anyone.
- Urdu and English labels.
- Offline-capable PWA shell.

## Hosting options
- **Same server:** build static files and mount them in `tachycam/api.py` with
  `app.mount("/", StaticFiles(directory="frontend/dist", html=True))` after the API routes.
  No CORS needed.
- **Separate host** (Vercel, Netlify, GitHub Pages): set `TACHYCAM_CORS_ORIGINS` on the API.
- **Gradio** on Hugging Face Spaces is also fine: call `tachycam.pipeline.analyze_video` directly.

## Done when
A stranger opens the link, records 30 seconds, and sees a rate, a triage result, and the
breathing chart within one minute, on a phone and on a laptop.
