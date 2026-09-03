import React, { useState, useRef, useEffect } from "react";
import { askQuery, sampleUrl } from "../api";
import SampleGallery from "./SampleGallery";

const TASK_LABEL = {
  presence: "Presence",
  count: "Counting",
  coverage: "Coverage",
  highlight: "Segmentation",
  scene: "Scene / land-use",
  change: "Change",
};

export default function AskMode({ samples }) {
  const [selected, setSelected] = useState(null); // {name,file,...} or {upload:true}
  const [preview, setPreview] = useState(null); // url of the source image
  const [file, setFile] = useState(null);
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState(null);
  const [showResult, setShowResult] = useState(true);
  const fileRef = useRef();

  useEffect(() => {
    if (samples.length && !selected) pickSample(samples[0]);
    // eslint-disable-next-line
  }, [samples]);

  function pickSample(s) {
    setSelected(s.name);
    setFile(null);
    setPreview(sampleUrl(s.file));
    setResult(null);
    setErr(null);
    setQuestion(s.example_queries?.[0] || "");
  }

  function onUpload(e) {
    const f = e.target.files?.[0];
    if (!f) return;
    setSelected("__upload__");
    setFile(f);
    setPreview(URL.createObjectURL(f));
    setResult(null);
    setErr(null);
  }

  async function run() {
    if (!question.trim()) return;
    setLoading(true);
    setErr(null);
    try {
      const r = await askQuery({
        question,
        file,
        sample: file ? null : selected,
      });
      setResult(r);
      setShowResult(true);
    } catch (e) {
      setErr(e.message);
    } finally {
      setLoading(false);
    }
  }

  const activeSample = samples.find((s) => s.name === selected);
  const chips = activeSample?.example_queries || [
    "Highlight the water",
    "How many water bodies are here?",
    "Is there a built-up area?",
    "Describe this scene",
  ];
  const shownImage = showResult && result ? result.annotated_image : preview;

  return (
    <div className="grid lg:grid-cols-[1fr_320px] gap-5">
      {/* main column */}
      <div className="space-y-4">
        <div className="rounded-xl bg-space-900 border border-space-700 p-3">
          <div className="flex items-center justify-between mb-2">
            <div className="flex gap-2">
              <button
                onClick={() => setShowResult(false)}
                className={"text-xs px-3 py-1 rounded-md " + (!showResult ? "bg-accent text-white" : "bg-space-700 text-slate-300")}
              >
                Original
              </button>
              <button
                onClick={() => setShowResult(true)}
                disabled={!result}
                className={"text-xs px-3 py-1 rounded-md disabled:opacity-40 " + (showResult ? "bg-accent text-white" : "bg-space-700 text-slate-300")}
              >
                Result overlay
              </button>
            </div>
            {result && (
              <span className="text-xs px-2 py-1 rounded-md bg-space-700 text-slate-200">
                {TASK_LABEL[result.task] || result.task} · {result.modality}
              </span>
            )}
          </div>
          <div className="rounded-lg overflow-hidden bg-space-950 flex items-center justify-center min-h-[280px]">
            {shownImage ? (
              <img src={shownImage} alt="scene" className="max-h-[440px] w-auto object-contain" />
            ) : (
              <span className="text-slate-500 text-sm">Select or upload a satellite image</span>
            )}
          </div>
        </div>

        {/* answer card */}
        {err && (
          <div className="rounded-lg bg-red-500/10 border border-red-500/40 text-red-300 px-4 py-3 text-sm">
            {err}
          </div>
        )}
        {result && (
          <div className="rounded-xl bg-space-800 border border-space-600 p-4">
            <div className="text-[11px] uppercase tracking-wide text-accent mb-1">Answer</div>
            <p className="text-slate-100 leading-relaxed">{result.answer}</p>
          </div>
        )}

        {/* question bar */}
        <div className="rounded-xl bg-space-900 border border-space-700 p-3">
          <div className="flex flex-wrap gap-2 mb-2">
            {chips.map((c) => (
              <button
                key={c}
                onClick={() => setQuestion(c)}
                className="text-xs px-2.5 py-1 rounded-full bg-space-700 hover:bg-space-600 text-slate-200"
              >
                {c}
              </button>
            ))}
          </div>
          <div className="flex gap-2">
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && run()}
              placeholder="Ask this image in plain English…"
              className="flex-1 bg-space-950 border border-space-600 rounded-lg px-3 py-2 text-sm outline-none focus:border-accent"
            />
            <button
              onClick={run}
              disabled={loading || !preview}
              className="px-4 py-2 rounded-lg bg-accent hover:bg-accent/90 disabled:opacity-50 text-white text-sm font-medium"
            >
              {loading ? "Analysing…" : "Ask"}
            </button>
          </div>
        </div>
      </div>

      {/* sidebar */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-200">Sample imagery</h3>
          <button
            onClick={() => fileRef.current?.click()}
            className="text-xs px-2.5 py-1 rounded-md bg-space-700 hover:bg-space-600 text-slate-200"
          >
            + Upload
          </button>
          <input ref={fileRef} type="file" accept="image/*" hidden onChange={onUpload} />
        </div>
        <SampleGallery
          samples={samples}
          selected={selected}
          onPick={pickSample}
          filter={(s) => !s.group}
        />
        <p className="text-[11px] text-slate-500 leading-relaxed">
          Public-domain imagery: NASA Earth Observatory · USGS (Landsat) · ESA
          Copernicus (Sentinel-1). Upload your own optical, multispectral or SAR
          tile to try it.
        </p>
      </div>
    </div>
  );
}
