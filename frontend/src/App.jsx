import React, { useEffect, useState } from "react";
import { getSamples, getModelStatus } from "./api";
import StatusBar from "./components/StatusBar";
import AskMode from "./components/AskMode";
import CompareMode from "./components/CompareMode";

export default function App() {
  const [samples, setSamples] = useState([]);
  const [status, setStatus] = useState(null);
  const [tab, setTab] = useState("ask");
  const [offline, setOffline] = useState(false);

  useEffect(() => {
    getSamples().then(setSamples).catch(() => setOffline(true));
    getModelStatus().then(setStatus).catch(() => {});
  }, []);

  return (
    <div className="min-h-full">
      {/* header */}
      <header className="border-b border-space-700 bg-space-900/70 backdrop-blur sticky top-0 z-10">
        <div className="max-w-6xl mx-auto px-5 py-3 flex flex-wrap items-center gap-4 justify-between">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-accent to-accent2 grid place-items-center font-bold">
              🛰
            </div>
            <div>
              <div className="font-bold text-lg leading-none">SatQuery&nbsp;AI</div>
              <div className="text-[11px] text-slate-400">
                Vision-Language assistant for satellite imagery · SIH 2026 · ISRO PS SIH26167
              </div>
            </div>
          </div>
          <StatusBar status={status} />
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-5 py-6">
        {/* tabs */}
        <div className="flex gap-2 mb-5">
          <button
            onClick={() => setTab("ask")}
            className={"px-4 py-2 rounded-lg text-sm font-medium " + (tab === "ask" ? "bg-accent text-white" : "bg-space-800 text-slate-300 hover:bg-space-700")}
          >
            Ask an image
          </button>
          <button
            onClick={() => setTab("compare")}
            className={"px-4 py-2 rounded-lg text-sm font-medium " + (tab === "compare" ? "bg-accent2 text-white" : "bg-space-800 text-slate-300 hover:bg-space-700")}
          >
            Compare · change detection
          </button>
        </div>

        {offline && (
          <div className="mb-4 rounded-lg bg-amber-500/10 border border-amber-500/40 text-amber-200 px-4 py-3 text-sm">
            Can't reach the backend. Start it with <code>cd backend &amp;&amp; ./run.sh</code> (or
            <code> uvicorn app.main:app --port 8000</code>) and refresh.
          </div>
        )}

        {tab === "ask" ? (
          <AskMode samples={samples} />
        ) : (
          <CompareMode samples={samples} />
        )}

        <footer className="mt-10 text-center text-[11px] text-slate-500">
          Team TechTonics · Answers are visually grounded on the image · Classic-CV
          engine runs fully offline; CLIP/GeoChat layers optional.
        </footer>
      </main>
    </div>
  );
}
