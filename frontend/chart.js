// SVG drawings: the breath strip (chart-recorder paper) and the rate ruler.
// Drawn at the container's pixel width so text stays readable on small phones.
import { t } from "./strings.js";

const NS = "http://www.w3.org/2000/svg";

function el(name, attrs, parent) {
  const e = document.createElementNS(NS, name);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, String(v));
  parent.appendChild(e);
  return e;
}

function text(parent, x, y, str, cls, anchor = "middle") {
  const e = el("text", { x, y, class: cls, "text-anchor": anchor }, parent);
  e.textContent = str;
  return e;
}

function reset(svg, w, h) {
  while (svg.firstChild) svg.firstChild.remove();
  svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
  svg.setAttribute("width", w);
  svg.setAttribute("height", h);
}

/**
 * Breath strip. opts: { width, duration, signal, sampleRate, breaths, counted, animate }.
 * Without a signal it draws the empty graph paper.
 */
export function renderStrip(svg, opts) {
  const W = Math.max(280, Math.round(opts.width || 320));
  const H = 178;
  const top = 48, bottom = 150, padL = 6, padR = 6;
  const dur = Math.max(1, opts.duration || 30);
  const pxs = (W - padL - padR) / dur;
  const x = (s) => padL + Math.min(dur, Math.max(0, s)) * pxs;
  reset(svg, W, H);

  const grid = el("g", { class: "grid" }, svg);
  const rows = 6;
  for (let i = 0; i <= rows; i++) {
    const y = top + ((bottom - top) * i) / rows;
    el("line", { x1: padL, x2: W - padR, y1: y, y2: y, class: i === rows / 2 ? "major" : "minor" }, grid);
  }
  for (let s = 0; s <= Math.floor(dur + 1e-6); s++) {
    const major = s % 5 === 0;
    el("line", { x1: x(s), x2: x(s), y1: top, y2: bottom, class: major ? "major" : "minor" }, grid);
    if (major) {
      const anchor = s === 0 ? "start" : x(s) > W - 24 ? "end" : "middle";
      text(grid, x(s), H - 8, t("axisSeconds", { s }), "axis-label", anchor);
    }
  }

  const signal = opts.signal || [];
  if (!signal.length) {
    svg.setAttribute("aria-label", t("stripAriaEmpty"));
    return 0;
  }
  const fs = opts.sampleRate || 10;
  const mid = (top + bottom) / 2, amp = (bottom - top) / 2 - 5;
  const yv = (v) => mid - Math.max(-1, Math.min(1, Number(v) || 0)) * amp;
  let d = "";
  signal.forEach((v, i) => { d += `${i ? "L" : "M"}${x(i / fs).toFixed(1)} ${yv(v).toFixed(1)}`; });
  const path = el("path", { d, class: opts.counted ? "trace" : "trace dim" }, svg);
  if (opts.animate) {
    path.style.setProperty("--len", `${Math.ceil(path.getTotalLength())}px`);
    path.classList.add("pen");
  }

  const breaths = opts.counted ? opts.breaths || [] : [];
  if (!opts.counted) {
    const g = el("g", { class: "stamp" }, svg);
    const label = t("notCounted").toUpperCase();
    const w = Math.max(120, label.length * 9 + 24);
    el("rect", { x: W / 2 - w / 2, y: 10, width: w, height: 28 }, g);
    text(g, W / 2, 29, label, "stamp-text");
    svg.setAttribute("aria-label", t("stripAriaNot", { d: Math.round(dur) }));
    return 0;
  }

  const g = el("g", { class: "ticks" }, svg);
  let minGap = Infinity;
  for (let i = 1; i < breaths.length; i++) minGap = Math.min(minGap, (breaths[i] - breaths[i - 1]) * pxs);
  const labelAll = minGap >= 17;
  breaths.forEach((tm, i) => {
    const n = i + 1, fifth = n % 5 === 0, tx = x(tm);
    const tick = el("line", { x1: tx, x2: tx, y1: fifth ? 17 : 27, y2: top - 4, class: fifth ? "breath-tick fifth" : "breath-tick" }, g);
    const dot = el("circle", { cx: tx, cy: yv(signal[Math.round(tm * fs)] ?? 0), r: 2.6, class: "breath-dot" }, g);
    const parts = [tick, dot];
    if (labelAll || fifth || n === 1) parts.push(text(g, tx, 12, String(n), fifth ? "tick-label fifth" : "tick-label"));
    if (opts.animate) {
      for (const p of parts) {
        p.style.setProperty("--d", `${Math.round((tm / dur) * 1400)}ms`);
        p.classList.add("reveal");
      }
    }
  });
  svg.setAttribute("aria-label", t("stripAria", { d: Math.round(dur), n: breaths.length }));
  return breaths.length;
}

/** Rate ruler over the measurable range. opts: { width, lo, hi, rate, cutoff }. */
export function renderRuler(svg, { width, lo, hi, rate, cutoff }) {
  const W = Math.max(280, Math.round(width || 320));
  const H = 98, padL = 16, padR = 16, axisY = 52;
  const x = (v) => padL + ((Math.min(hi, Math.max(lo, v)) - lo) / (hi - lo)) * (W - padL - padR);
  reset(svg, W, H);

  if (cutoff != null) {
    el("rect", { x: x(lo), y: axisY - 7, width: x(cutoff) - x(lo), height: 7, class: "zone below" }, svg);
    el("rect", { x: x(cutoff), y: axisY - 7, width: x(hi) - x(cutoff), height: 7, class: "zone above" }, svg);
    text(svg, x(lo), 12, t("rulerBelow").toUpperCase(), "zone-label", "start");
    text(svg, x(hi), 12, t("rulerAbove").toUpperCase(), "zone-label", "end");
  } else {
    el("rect", { x: x(lo), y: axisY - 7, width: x(hi) - x(lo), height: 7, class: "zone plain" }, svg);
  }
  el("line", { x1: x(lo), x2: x(hi), y1: axisY, y2: axisY, class: "axis" }, svg);
  for (let v = Math.ceil(lo / 5) * 5; v <= hi; v += 5) {
    const major = v % 10 === 0;
    el("line", { x1: x(v), x2: x(v), y1: axisY, y2: axisY + (major ? 9 : 5), class: "axis" }, svg);
    if (major) text(svg, x(v), axisY + 22, String(v), "axis-label");
  }
  if (cutoff != null) {
    el("line", { x1: x(cutoff), x2: x(cutoff), y1: 20, y2: axisY + 12, class: "cutoff" }, svg);
    text(svg, x(cutoff), H - 4, t("rulerCutoff", { c: cutoff }).toUpperCase(), "cutoff-label");
  }
  if (rate != null) {
    const xr = x(rate);
    el("path", { d: `M${xr - 7} ${axisY - 21}H${xr + 7}L${xr} ${axisY - 9}Z`, class: "marker" }, svg);
    text(svg, xr, axisY - 25, String(rate), "marker-label");
  }
  svg.setAttribute("aria-label", cutoff != null
    ? t("rulerAriaCutoff", { lo, hi, r: rate, c: cutoff })
    : t("rulerAria", { lo, hi, r: rate }));
}

/** Small shape icon per result level, so the level never depends on colour alone. */
export function renderIcon(svg, level) {
  while (svg.firstChild) svg.firstChild.remove();
  if (level === "fast") el("path", { d: "M12 2.5 22.5 21h-21Z", class: "ico-fill" }, svg);
  else if (level === "notfast") el("circle", { cx: 12, cy: 12, r: 9.5, class: "ico-fill" }, svg);
  else if (level === "recount") {
    el("rect", { x: 3, y: 3, width: 18, height: 18, class: "ico-line" }, svg);
    el("path", { d: "M3 21 21 3", class: "ico-line" }, svg);
  } else if (level === "out") el("circle", { cx: 12, cy: 12, r: 9, class: "ico-line dashed" }, svg);
  else el("path", { d: "M2 14q2.5-8 5 0t5 0 5 0 5 0", class: "ico-line" }, svg);
}
