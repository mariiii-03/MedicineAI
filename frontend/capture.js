// Camera and MediaRecorder helpers.
import { RECORDER_TYPES } from "./config.js";

/** Why the camera cannot work here (a strings.js key), or null. */
export function cameraProblem() {
  if (!window.isSecureContext) return "cam_insecure";
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return "cam_unsupported";
  if (typeof window.MediaRecorder === "undefined") return "cam_norecorder";
  return null;
}

/** Rear camera when there is one ("ideal", not "exact", so laptops with a front camera work). */
export function openCamera() {
  return navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: false });
}

export function cameraErrorKey(err) {
  switch (err && err.name) {
    case "NotAllowedError":
    case "SecurityError":
      return "camDenied";
    case "NotFoundError":
    case "OverconstrainedError":
      return "camNone";
    case "NotReadableError":
    case "AbortError":
      return "camBusy";
    default:
      return "camFailed";
  }
}

export function pickRecorderType() {
  for (const m of RECORDER_TYPES) if (MediaRecorder.isTypeSupported(m)) return m;
  return "";
}

export function stopStream(stream) {
  if (stream) for (const track of stream.getTracks()) track.stop();
}
