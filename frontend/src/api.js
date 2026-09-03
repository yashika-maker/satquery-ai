// Tiny API client for the SatQuery AI backend.
const BASE = "/api";

export const sampleUrl = (name) => `${BASE}/samples/${name}`;

export async function getSamples() {
  const r = await fetch(`${BASE}/samples`);
  if (!r.ok) throw new Error("failed to load samples");
  return r.json();
}

export async function getModelStatus() {
  const r = await fetch(`${BASE}/model-status`);
  return r.json();
}

export async function askQuery({ question, sample, file }) {
  const fd = new FormData();
  fd.append("question", question);
  if (file) fd.append("file", file);
  else if (sample) fd.append("sample", sample);
  const r = await fetch(`${BASE}/query`, { method: "POST", body: fd });
  if (!r.ok) throw new Error((await r.json()).detail || "query failed");
  return r.json();
}

export async function compareImages({ question, a, b }) {
  const fd = new FormData();
  fd.append("question", question || "What changed between these two images?");
  if (a.file) fd.append("file_a", a.file);
  else fd.append("sample_a", a.sample);
  if (b.file) fd.append("file_b", b.file);
  else fd.append("sample_b", b.sample);
  const r = await fetch(`${BASE}/compare`, { method: "POST", body: fd });
  if (!r.ok) throw new Error((await r.json()).detail || "compare failed");
  return r.json();
}
