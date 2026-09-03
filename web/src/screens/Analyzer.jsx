import React, { useRef, useState } from "react";
import { runQuery, detectionsFrom } from "../api.js";
const mono = "'IBM Plex Mono',monospace";

const DEFAULT_PRESETS = ["Describe this scene", "Highlight the water", "How many water bodies are here?"];
let _uid = 0;

function exportResult(resp, question) {
  if (!resp) return;
  const payload = {
    question, task: resp.task, answer: resp.answer, modality: resp.modality,
    details: resp.details || {}, engine: "SatQuery AI — classic-CV engine",
    generated_at: new Date().toISOString(),
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = `satquery-${resp.task}-result.json`;
  document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
}

export default function Analyzer() {
  // gallery of uploads; each remembers its own token + last answer
  const [images, setImages] = useState([]); // {id, name, file, url, token, resp, ran, question}
  const [activeId, setActiveId] = useState(null);
  const [draft, setDraft] = useState("");
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState(null);
  const [wide, setWide] = useState(typeof window !== "undefined" ? window.matchMedia("(min-width: 900px)").matches : true);
  const fileRef = useRef();

  const active = images.find((i) => i.id === activeId) || null;

  React.useEffect(() => {
    const mq = window.matchMedia("(min-width: 900px)");
    const f = () => setWide(mq.matches); mq.addEventListener("change", f);
    return () => mq.removeEventListener("change", f);
  }, []);

  function onUpload(e) {
    const files = Array.from(e.target.files || []);
    if (!files.length) return;
    const added = files.map((f) => ({
      id: ++_uid, name: f.name, file: f, url: URL.createObjectURL(f),
      token: null, resp: null, ran: false, question: "Describe this scene",
    }));
    setImages((prev) => [...prev, ...added]);
    setActiveId(added[0].id);
    setErr(null);
    e.target.value = ""; // allow re-selecting the same file later
  }

  function selectImage(id) { setActiveId(id); setErr(null); }

  function removeImage(id, e) {
    e?.stopPropagation();
    setImages((prev) => {
      const next = prev.filter((i) => i.id !== id);
      if (id === activeId) setActiveId(next.length ? next[next.length - 1].id : null);
      return next;
    });
  }

  function patchActive(patch) {
    setImages((prev) => prev.map((i) => (i.id === activeId ? { ...i, ...patch } : i)));
  }

  async function run() {
    if (!active) { setErr("Upload a satellite image first."); return; }
    const q = (draft.trim() || active.question || "Describe this scene");
    setLoading(true); setErr(null);
    try {
      const r = await runQuery({
        question: q,
        file: active.token ? null : active.file,
        imageToken: active.token || undefined,
      });
      patchActive({ resp: r, ran: true, question: q, token: r.details?.image_token || active.token });
    } catch (e) { setErr(e.message); } finally { setLoading(false); }
  }

  const resp = active?.resp || null;
  const ran = !!active?.ran;
  const question = active?.question || "Describe this scene";
  const mainImg = ran && resp?.annotated_image ? resp.annotated_image : active?.url || null;
  const metaA = active ? "YOUR UPLOAD · SATELLITE TILE" : "AWAITING UPLOAD";
  const metaB = ran && resp ? `${resp.task.toUpperCase()} · GROUNDED` : "AWAITING QUERY";
  const detections = ran && resp ? detectionsFrom(resp) : [];
  const result = err ? err : ran && resp ? resp.answer : "Upload a satellite image, then run the query.";
  const grid = wide ? "minmax(0,1.05fr) minmax(0,1fr)" : "minmax(0,1fr)";

  return (
    <div style={{ maxWidth: 1320, margin: "0 auto", padding: "clamp(96px,7vw,116px) clamp(20px,4vw,48px) clamp(48px,5vw,72px)" }}>
      <div style={{ paddingBottom: "clamp(24px,2.6vw,36px)", borderBottom: "1px solid rgba(var(--ink-rgb),0.16)" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 9, fontFamily: mono, fontSize: 10, letterSpacing: "0.16em", textTransform: "uppercase", color: "var(--accent)" }}>
          <span style={{ width: 6, height: 6, borderRadius: "50%", background: "var(--accent)", display: "block" }} />Analyzer
        </div>
        <h1 style={{ margin: "16px 0 0", fontWeight: 300, fontSize: "clamp(34px,5.4vw,72px)", lineHeight: 0.98, letterSpacing: "-0.042em", color: "var(--ink)" }}>Point at a pixel. <span style={{ color: "var(--accent)" }}>Get a sentence.</span></h1>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: grid, gap: "clamp(20px,3vw,48px)", alignItems: "start", marginTop: "clamp(26px,3vw,44px)" }}>
        {/* LEFT: image + gallery + upload */}
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div style={{ position: "relative", borderRadius: 18, overflow: "hidden", background: "var(--slot-bg)", height: "min(56vh,540px)", minHeight: 280 }}>
            {mainImg
              ? <img src={mainImg} alt="" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "contain", background: "var(--slot-bg)", display: "block" }} />
              : <button onClick={() => fileRef.current?.click()} style={{ position: "absolute", inset: 0, width: "100%", border: "none", background: "none", cursor: "pointer", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 10, color: "var(--muted-2)" }}>
                  <span style={{ fontSize: 30, lineHeight: 1 }}>+</span>
                  <span style={{ fontFamily: mono, fontSize: 12, letterSpacing: "0.14em" }}>DROP OR CLICK TO UPLOAD TILES</span>
                </button>}
            {loading && <div style={{ position: "absolute", inset: 0, background: "rgba(var(--ink-rgb),0.35)", display: "flex", alignItems: "center", justifyContent: "center", color: "#F4F5F3", fontFamily: mono, fontSize: 12, letterSpacing: "0.14em" }}>ANALYSING…</div>}
            <div style={{ position: "absolute", left: 16, bottom: 14, display: "flex", flexDirection: "column", gap: 5, fontFamily: mono, fontSize: 10, letterSpacing: "0.14em", color: "#F4F5F3", textShadow: "0 1px 8px rgba(0,0,0,0.75)", pointerEvents: "none" }}>
              <span>{metaA}</span><span>{metaB}</span>
            </div>
          </div>

          {/* thumbnail tray — quick-switch between uploaded tiles */}
          {images.length > 0 && (
            <div style={{ display: "flex", gap: 10, overflowX: "auto", paddingBottom: 4 }}>
              {images.map((im) => {
                const on = im.id === activeId;
                return (
                  <div key={im.id} onClick={() => selectImage(im.id)} title={im.name}
                    style={{ position: "relative", flex: "none", width: 68, height: 68, borderRadius: 12, overflow: "hidden", cursor: "pointer",
                      border: on ? "2px solid var(--accent)" : "1px solid rgba(var(--ink-rgb),0.16)",
                      boxShadow: on ? "0 0 0 3px rgba(var(--accent-rgb,0,0,0),0.12)" : "none", background: "var(--slot-bg)" }}>
                    <img src={im.url} alt="" style={{ width: "100%", height: "100%", objectFit: "cover", display: "block", opacity: on ? 1 : 0.7 }} />
                    {im.ran && <span style={{ position: "absolute", left: 4, top: 4, width: 7, height: 7, borderRadius: "50%", background: "var(--accent)", boxShadow: "0 0 0 2px rgba(0,0,0,0.35)" }} />}
                    <button onClick={(e) => removeImage(im.id, e)} aria-label="Remove"
                      style={{ position: "absolute", right: 3, top: 3, width: 16, height: 16, lineHeight: "14px", textAlign: "center", borderRadius: "50%", border: "none", cursor: "pointer", background: "rgba(0,0,0,0.55)", color: "#fff", fontSize: 11, padding: 0 }}>×</button>
                  </div>
                );
              })}
              <button onClick={() => fileRef.current?.click()} title="Add more tiles"
                style={{ flex: "none", width: 68, height: 68, borderRadius: 12, border: "1px dashed rgba(var(--ink-rgb),0.3)", background: "none", cursor: "pointer", color: "var(--muted-2)", fontSize: 22, display: "flex", alignItems: "center", justifyContent: "center" }}>+</button>
            </div>
          )}

          <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
            <button onClick={() => fileRef.current?.click()} className="sq-solid" style={{ display: "flex", alignItems: "center", gap: 8, border: "none", background: "var(--btn-bg)", color: "var(--btn-fg)", cursor: "pointer", fontSize: 14, padding: "12px 22px", borderRadius: 999 }}>
              <span style={{ fontSize: 16, lineHeight: 1 }}>+</span> Upload images
            </button>
            <input ref={fileRef} type="file" accept="image/*" multiple hidden onChange={onUpload} />
            <span style={{ fontFamily: mono, fontSize: 10, letterSpacing: "0.12em", textTransform: "uppercase", color: "var(--muted-2)" }}>{images.length ? `${images.length} tile${images.length > 1 ? "s" : ""} loaded` : "Optical · multispectral · SAR"}</span>
          </div>
        </div>

        {/* RIGHT: query + answer */}
        <div style={{ display: "flex", flexDirection: "column", gap: "clamp(20px,2.2vw,28px)" }}>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", fontFamily: mono, fontSize: 10, letterSpacing: "0.16em", textTransform: "uppercase", color: "var(--muted-2)" }}>
            <span>Analyzer / single scene</span><span>{active ? "UP" : "—"}</span>
          </div>

          <div style={{ border: "1px solid rgba(var(--ink-rgb),0.14)", borderRadius: 16, background: "rgba(var(--ink-rgb),0.04)", padding: "clamp(18px,2vw,26px)" }}>
            <div style={{ fontFamily: mono, fontSize: 10, letterSpacing: "0.16em", textTransform: "uppercase", color: "var(--muted-2)" }}>Question</div>
            <p style={{ margin: "10px 0 0", fontSize: "clamp(17px,1.75vw,23px)", fontWeight: 400, lineHeight: 1.28, letterSpacing: "-0.018em", color: "var(--ink)", overflowWrap: "break-word" }}>{draft.trim() || question || "—"}</p>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginTop: 20 }}>
              {DEFAULT_PRESETS.map((p) => (
                <button key={p} className="sq-preset" onClick={() => { patchActive({ question: p }); setDraft(""); }} style={{ fontFamily: mono, fontSize: 11, padding: "7px 13px", borderRadius: 999, border: "1px solid rgba(var(--ink-rgb),0.14)", background: "none", color: "var(--ink-2)", cursor: "pointer" }}>{p}</button>
              ))}
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 12, marginTop: 18, borderBottom: "1px solid rgba(var(--ink-rgb),0.16)", paddingBottom: 10 }}>
              <input value={draft} onChange={(e) => setDraft(e.target.value)} onKeyDown={(e) => e.key === "Enter" && run()} placeholder="Or type your own question…" style={{ flex: 1, minWidth: 0, border: "none", background: "none", fontFamily: "inherit", fontSize: 15, padding: 0, outline: "none", color: "var(--ink)" }} />
              <button onClick={run} disabled={loading} className="sq-solid" style={{ flex: "none", border: "none", background: "var(--btn-bg)", color: "var(--btn-fg)", fontSize: 14, padding: "10px 24px", borderRadius: 999, cursor: "pointer", opacity: loading ? 0.6 : 1 }}>{loading ? "Running…" : ran ? "Run again" : "Run"}</button>
            </div>
          </div>

          <div style={{ borderTop: "1px solid rgba(var(--ink-rgb),0.16)", paddingTop: "clamp(18px,2vw,26px)" }}>
            <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", fontFamily: mono, fontSize: 10, letterSpacing: "0.16em", textTransform: "uppercase", color: "var(--accent)" }}>
              <span>Answer</span><span style={{ color: "var(--muted-2)" }}>{ran && resp ? resp.latency : "idle"}</span>
            </div>
            <p style={{ margin: "16px 0 0", fontSize: "clamp(18px,2vw,26px)", fontWeight: 300, lineHeight: 1.42, letterSpacing: "-0.022em", color: err ? "#c0493f" : "var(--ink-2)" }}>{result}</p>
            <div style={{ display: "flex", flexDirection: "column", marginTop: "clamp(16px,1.8vw,24px)" }}>
              {detections.map((d) => (
                <div key={d.num} style={{ display: "grid", gridTemplateColumns: "24px 1fr auto", alignItems: "baseline", gap: 16, padding: "12px 0", borderTop: "1px solid rgba(var(--ink-rgb),0.1)", fontFamily: mono, fontSize: 11, color: "var(--muted-2)" }}>
                  <span>{d.num}</span>
                  <span style={{ fontFamily: "'Outfit',sans-serif", fontSize: 15, color: "var(--ink)" }}>{d.label}</span>
                  <span style={{ color: "var(--accent)" }}>{d.score}</span>
                </div>
              ))}
            </div>
          </div>

          <button onClick={() => exportResult(resp, question)} disabled={!ran || !resp} className="sq-ghost" style={{ alignSelf: "flex-start", border: "1px solid rgba(var(--ink-rgb),0.18)", background: "none", color: "var(--ink)", fontSize: 15, padding: "13px 30px", borderRadius: 999, cursor: ran && resp ? "pointer" : "not-allowed", opacity: ran && resp ? 1 : 0.5 }}>Export result (JSON)</button>
        </div>
      </div>
    </div>
  );
}
