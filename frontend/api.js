// Talks to the TachyCam API (contract: docs/API.md).
import { API_BASE } from "./config.js";

export async function getJSON(path) {
  const r = await fetch(`${API_BASE}${path}`, { headers: { Accept: "application/json" }, cache: "no-store" });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}

/** The message to show for an error body: a string detail, or FastAPI's list of {msg}. */
export function detailText(body) {
  const d = body && body.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((e) => (e && typeof e.msg === "string" ? e.msg : "")).filter(Boolean).join("; ");
  return "";
}

/**
 * POST /api/analyze with XMLHttpRequest so upload progress is real.
 * handlers: progress(fraction), uploaded(), done(status, body, retryAfter), networkError(), aborted()
 */
export function analyze(file, ageMonths, h) {
  const form = new FormData();
  form.append("video", file, file.name);
  if (ageMonths != null) form.append("age_months", String(ageMonths));
  const xhr = new XMLHttpRequest();
  xhr.open("POST", `${API_BASE}/api/analyze`);
  xhr.setRequestHeader("Accept", "application/json");
  xhr.timeout = 180000;
  xhr.upload.addEventListener("progress", (e) => { if (e.lengthComputable && e.total) h.progress(e.loaded / e.total); });
  xhr.upload.addEventListener("load", () => h.uploaded());
  xhr.addEventListener("load", () => {
    let body = null;
    try { body = JSON.parse(xhr.responseText); } catch { body = null; }
    h.done(xhr.status, body, xhr.getResponseHeader("Retry-After"));
  });
  xhr.addEventListener("error", () => h.networkError());
  xhr.addEventListener("timeout", () => h.networkError());
  xhr.addEventListener("abort", () => h.aborted());
  xhr.send(form);
  return xhr;
}
