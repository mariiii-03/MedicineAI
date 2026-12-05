// Every user-facing string of the app. To add a language (for example Urdu), add a second
// dictionary with the same keys and set LANG (and dir="rtl" on <html> for Urdu).
// Clinical wording comes from the API (triage.message, quality.messages, disclaimer) or from
// docs/PHASE4_FRONTEND.md, never from here.

const en = {
  title: "TachyCam: breath count",
  tagline: "Breath count from a chest video · WHO IMCI fast-breathing check",
  version: "v{v}",
  noteLabel: "Read first",
  disclaimerFallback:
    "Research prototype, not a medical device. Not validated on infants or sick children. " +
    "Never use it to override IMCI danger signs or clinical judgement.",
  serverUnreachable: "Server unreachable. Analysis will not work until it is back. Limits shown are defaults.",
  ffmpegMissing: "Server problem: it cannot read browser videos (ffmpeg is missing). Results may be wrong.",

  stepAge: "Age",
  stepVideo: "Video",
  stepResult: "Result",
  ageLabel: "Child's age (optional)",
  ageUnit: "Age unit",
  months: "Months",
  years: "Years",
  ageOptional: "Add the child's age to apply the IMCI cutoff.",
  ageBand: "{months}Band {range}: cutoff {cutoff} breaths/min.",
  ageMonths: "{m} months. ",
  ageOver: "{months}IMCI cutoffs are for children under 5. The rate is shown without a cutoff.",
  ageInvalid: "Enter the age as a number, for example 8.",
  ageTooHigh: "Age must be 1200 months (100 years) or less.",
  bandsCaption: "IMCI fast-breathing cutoffs",
  bandsAge: "Age",
  bandsCutoff: "Cutoff",
  bandsApplies: "Applies",
  bandUnder: "under {to} months",
  bandRange: "{from} up to {to} months",
  perMin: "{c}/min",
  applies: "This child",
  resend: "Re-send the video with this age",
  resendNote: "The server keeps nothing, so the video is uploaded again.",

  camOpen: "Record with camera",
  upload: "Upload a video",
  camClose: "Close camera",
  frameText: "Chest fills this box, no face",
  secondsLeft: "s left",
  recStart: "Record",
  recStop: "Stop",
  recStartAria: "Start recording ({s} seconds)",
  recStopAria: "Stop recording",
  recReady: "Hold still. Recording stops by itself after {s} s.",
  recOn: "Recording. You can stop after {min} s.",
  recTooShort: "The recording was {s} s. At least {min} s is needed. Record again.",
  cam_insecure: "The camera needs a secure (https) connection. Use Upload a video instead.",
  cam_unsupported: "This browser cannot open the camera. Use Upload a video instead.",
  cam_norecorder: "This browser cannot record video. Use Upload a video instead.",
  camDenied: "Camera permission was refused. Allow the camera in the browser settings, or use Upload a video.",
  camNone: "No camera was found. Use Upload a video instead.",
  camBusy: "The camera is in use by another app. Close it and try again, or use Upload a video.",
  camFailed: "The camera could not be opened. Use Upload a video instead.",
  privacy: "The video is sent for analysis and deleted when the request ends. Nothing is stored.",
  samplesTitle: "No child to film? Try a sample clip",
  samplesNote: "Each one is a synthetic test clip, not a real person. It goes through the same upload.",
  sample36: "Steady breathing, 36/min",
  sample52: "Steady breathing, 52/min",
  sampleStill: "No visible breathing",
  sampleTag: "Synthetic test clip, not a real person",

  badType: "This file type is not accepted. Send one of: {list}.",
  emptyFile: "The file is empty.",
  tooBig: "The video is larger than {mb} MB.",
  tooShort: "The video is {s} s long. At least {min} s is needed.",
  loadingSample: "Loading the sample clip.",
  sampleFailed: "The sample clip could not be loaded.",

  emptySlip: "Breaths will be marked here",
  uploading: "Uploading {pct}%",
  analysing: "Analysing",
  elapsed: "{s} s",
  cancel: "Cancel",
  cancelled: "Cancelled. Nothing was analysed.",
  errorLabel: "Not analysed",
  networkError: "Could not reach the server. Check the connection and try again.",
  httpError: "The server returned an error ({status}).",
  retryIn: "Trying again in {s} s (retry {n} of {max}).",
  tryNow: "Try now",
  tryAgain: "Try again",
  newMeasurement: "New measurement",

  level_fast: "Fast breathing",
  level_notfast: "Not fast breathing",
  level_recount: "Recount",
  level_out: "Out of scope",
  level_none: "Breathing rate",
  unit: "breaths/min",
  cutoffLine: "Cutoff for this age: {c} breaths/min",
  outOfScope: "IMCI cutoffs are for children under 5.",
  addAge: "Add the child's age to apply the IMCI cutoff.",
  countManually: "Count manually for 60 seconds.",
  meta: "{d} s clip · analysed in {p} s",
  stripCaption: "Each mark is one detected breath: {n} marks in {d} s",
  stripNotCounted: "Not counted. The trace is shown dimmed, without breath marks.",
  notCounted: "Not counted",
  stripAria: "Breathing trace over {d} seconds with {n} breaths marked.",
  stripAriaNot: "Breathing trace over {d} seconds. Breaths were not counted.",
  stripAriaEmpty: "Empty breathing chart.",
  axisSeconds: "{s} s",
  rulerBelow: "Not fast",
  rulerAbove: "Fast",
  rulerCutoff: "cutoff {c}",
  rulerAria: "Scale from {lo} to {hi} breaths/min. Reading {r}.",
  rulerAriaCutoff: "Scale from {lo} to {hi} breaths/min. Reading {r}, cutoff {c}.",
  changeAge: "Change age",
};

export const STRINGS = { en };
export const LANG = "en";

/** Look up a string and fill {placeholders}. */
export function t(key, vars = {}) {
  const s = STRINGS[LANG][key] ?? STRINGS.en[key] ?? key;
  return s.replace(/\{(\w+)\}/g, (_, k) => (vars[k] ?? "").toString());
}

/** Fill every element that has data-i18n="key". */
export function applyStrings(root = document) {
  document.documentElement.lang = LANG;
  document.title = t("title");
  for (const el of root.querySelectorAll("[data-i18n]")) el.textContent = t(el.dataset.i18n);
}
