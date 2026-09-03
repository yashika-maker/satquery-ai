import React, { useState, useEffect } from "react";
import { compareImages, sampleUrl } from "../api";
import SampleGallery from "./SampleGallery";

function Slot({ label, img, onUpload }) {
  return (
    <div className="rounded-xl bg-space-900 border border-space-700 p-3">
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs font-semibold text-slate-200">{label}</span>
        <label className="text-xs px-2 py-1 rounded-md bg-space-700 hover:bg-space-600 text-slate-200 cursor-pointer">
          Upload
          <input type="file" accept="image/*" hidden onChange={onUpload} />
        </label>
      </div>
      <div className="rounded-lg overflow-hidden bg-space-950 flex items-center justify-center h-48">
        {img ? (
          <img src={img} alt={label} className="max-h-48 object-contain" />
        ) : (
          <span className="text-slate-500 text-sm">Pick a sample below or upload</span>
        )}
      </div>
    </div>
  );
}

export default function CompareMode({ samples }) {
  const [a, setA] = useState(null); // {sample, url} or {file, url}
  const [b, setB] = useState(null);
  const [target, setTarget] = useState("A");
  const [question, setQuestion] = useState("What changed between these two images?");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState(null);

  useEffect(() => {
    const before = samples.find((s) => s.group === "before");
    const after = samples.find((s) => s.group === "after");
    if (before) setA({ sample: before.name, url: sampleUrl(before.file) });
    if (after) setB({ sample: after.name, url: sampleUrl(after.file) });
  }, [samples]);

  function pick(s) {
    const slot = { sample: s.name, url: sampleUrl(s.file) };
    target === "A" ? setA(slot) : setB(slot);
    setResult(null);
  }
  function upload(which, e) {
    const f = e.target.files?.[0];
    if (!f) return;
    const slot = { file: f, url: URL.createObjectURL(f) };
    which === "A" ? setA(slot) : setB(slot);
    setResult(null);
  }

  async function run() {
    if (!a || !b) return;
    setLoading(true);
    setErr(null);
    try {
      const r = await compareImages({ question, a, b });
      setResult(r);
    } catch (e) {
      setErr(e.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="grid lg:grid-cols-[1fr_320px] gap-5">
      <div className="space-y-4">
        <div className="grid grid-cols-2 gap-4">
          <Slot label="BEFORE" img={a?.url} onUpload={(e) => upload("A", e)} />
          <Slot label="AFTER" img={b?.url} onUpload={(e) => upload("B", e)} />
        </div>

        <div className="rounded-xl bg-space-900 border border-space-700 p-3">
          <div className="flex gap-2">
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && run()}
              className="flex-1 bg-space-950 border border-space-600 rounded-lg px-3 py-2 text-sm outline-none focus:border-accent"
            />
            <button
              onClick={run}
              disabled={loading || !a || !b}
              className="px-4 py-2 rounded-lg bg-accent2 hover:bg-accent2/90 disabled:opacity-50 text-white text-sm font-medium"
            >
              {loading ? "Detecting…" : "Detect change"}
            </button>
          </div>
        </div>

        {err && (
          <div className="rounded-lg bg-red-500/10 border border-red-500/40 text-red-300 px-4 py-3 text-sm">
            {err}
          </div>
        )}
        {result && (
          <div className="space-y-3">
            <div className="rounded-xl bg-space-900 border border-space-700 p-3">
              <div className="text-[11px] uppercase tracking-wide text-accent2 mb-2">
                Change map (overlaid on AFTER)
              </div>
              <div className="rounded-lg overflow-hidden bg-space-950 flex justify-center">
                <img src={result.annotated_image} alt="change" className="max-h-[380px] object-contain" />
              </div>
            </div>
            <div className="rounded-xl bg-space-800 border border-space-600 p-4">
              <div className="text-[11px] uppercase tracking-wide text-accent2 mb-1">Answer</div>
              <p className="text-slate-100 leading-relaxed">{result.answer}</p>
            </div>
          </div>
        )}
      </div>

      <div className="space-y-3">
        <div className="flex gap-2">
          <button
            onClick={() => setTarget("A")}
            className={"flex-1 text-xs py-1.5 rounded-md " + (target === "A" ? "bg-accent text-white" : "bg-space-700 text-slate-300")}
          >
            Set BEFORE
          </button>
          <button
            onClick={() => setTarget("B")}
            className={"flex-1 text-xs py-1.5 rounded-md " + (target === "B" ? "bg-accent text-white" : "bg-space-700 text-slate-300")}
          >
            Set AFTER
          </button>
        </div>
        <SampleGallery samples={samples} selected={null} onPick={pick} />
        <p className="text-[11px] text-slate-500 leading-relaxed">
          Tip: the seeded deforestation pair (BEFORE 2024 / AFTER 2026) shows
          bi-temporal change detection out of the box.
        </p>
      </div>
    </div>
  );
}
