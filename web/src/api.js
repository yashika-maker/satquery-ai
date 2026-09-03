// Backend client (FastAPI on :8000, proxied under /api by Vite).
const BASE = "/api";

export const sampleUrl = (fileOrName) => `${BASE}/samples/${fileOrName}`;

export async function getSamples() {
  const r = await fetch(`${BASE}/samples`);
  if (!r.ok) throw new Error("Could not load samples");
  return r.json();
}

export async function getModelStatus() {
  try {
    const r = await fetch(`${BASE}/model-status`);
    return await r.json();
  } catch {
    return null;
  }
}

export async function runQuery({ question, sample, file, imageToken }) {
  const fd = new FormData();
  fd.append("question", question);
  if (file) fd.append("file", file);
  else if (imageToken) fd.append("image_token", imageToken);
  else if (sample) fd.append("sample", sample);
  const t0 = performance.now();
  const r = await fetch(`${BASE}/query`, { method: "POST", body: fd });
  const ms = (performance.now() - t0) / 1000;
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "Query failed");
  const data = await r.json();
  return { ...data, latency: `${ms.toFixed(2)} s` };
}

export async function runCompare({ question, a, b }) {
  const fd = new FormData();
  fd.append("question", question || "What changed between these two images?");
  if (a?.file) fd.append("file_a", a.file); else if (a?.sample) fd.append("sample_a", a.sample);
  if (b?.file) fd.append("file_b", b.file); else if (b?.sample) fd.append("sample_b", b.sample);
  const r = await fetch(`${BASE}/compare`, { method: "POST", body: fd });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "Compare failed");
  return r.json();
}

// Turn a backend response's details into the design's "detections" rows.
export function detectionsFrom(resp) {
  const d = resp.details || {};
  const rows = [];
  const pct = (x) => `${Math.round((x || 0) * 100)}%`;
  if (resp.task === "count") {
    rows.push({ num: "01", label: labelFor(d.target), score: String(d.count ?? 0) });
    if (typeof d.count === "number" && d.count > 0)
      rows.push({ num: "02", label: "Bounding boxes drawn", score: String((d.boxes || []).length) });
  } else if (resp.task === "presence") {
    rows.push({ num: "01", label: labelFor(d.target), score: d.present ? "present" : "absent" });
    rows.push({ num: "02", label: "Area coverage", score: pct(d.coverage) });
  } else if (resp.task === "coverage") {
    if (d.coverage && typeof d.coverage === "object") {
      const keys = Object.keys(d.coverage).sort((a, b) => d.coverage[b] - d.coverage[a]);
      keys.forEach((k, i) => rows.push({ num: `0${i + 1}`, label: labelFor(k), score: pct(d.coverage[k]) }));
    } else if (d.target) {
      rows.push({ num: "01", label: labelFor(d.target), score: pct(d.coverage) });
    } else if ("land" in d) {
      rows.push({ num: "01", label: "Land", score: pct(d.land) });
      rows.push({ num: "02", label: "Water", score: pct(d.water) });
    }
  } else if (resp.task === "highlight") {
    rows.push({ num: "01", label: labelFor(d.target), score: pct(d.coverage) });
  } else if (resp.task === "scene") {
    const cov = d.coverage || {};
    Object.keys(cov).sort((a, b) => cov[b] - cov[a]).forEach((k, i) =>
      rows.push({ num: `0${i + 1}`, label: labelFor(k), score: pct(cov[k]) }));
  } else if (resp.task === "change") {
    rows.push({ num: "01", label: "Area changed", score: `${Math.round(d.changed_pct || 0)}%` });
    rows.push({ num: "02", label: "Change regions", score: String(d.n_regions ?? 0) });
  }
  return rows;
}

function labelFor(t) {
  return {
    water: "Water", vegetation: "Vegetation", builtup: "Built-up area",
  }[t] || (t ? t[0].toUpperCase() + t.slice(1) : "Detected");
}
