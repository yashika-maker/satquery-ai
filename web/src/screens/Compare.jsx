import React, { useRef, useState } from "react";
import { runCompare } from "../api.js";
const mono = "'IBM Plex Mono',monospace";

export default function Compare() {
  const [a, setA] = useState(null); // {file, url}
  const [b, setB] = useState(null);
  const [wipe, setWipe] = useState(50);
  const [dragging, setDragging] = useState(false);
  const [resp, setResp] = useState(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState(null);
  const wipeEl = useRef();
  const aUp = useRef();
  const bUp = useRef();

  function setWipeFromEvent(e) {
    const el = wipeEl.current; if (!el) return;
    const r = el.getBoundingClientRect();
    setWipe(Math.max(2, Math.min(98, ((e.clientX - r.left) / r.width) * 100)));
  }
  function upload(which, e) {
    const f = e.target.files?.[0]; if (!f) return;
    const slot = { file: f, url: URL.createObjectURL(f) };
    which === "A" ? setA(slot) : setB(slot); setResp(null); setErr(null);
  }
  async function run() {
    if (!a || !b) { setErr("Upload both a BEFORE and an AFTER image."); return; }
    setLoading(true); setErr(null);
    try { setResp(await runCompare({ question: "What changed between these two images?", a, b })); }
    catch (e) { setErr(e.message); } finally { setLoading(false); }
  }

  const afterImg = resp?.annotated_image || b?.url;
  const d = resp?.details || {};
  const cards = resp ? [
    { value: `${Math.round(d.changed_pct || 0)}%`, label: "Of the area changed between the two dates" },
    { value: String(d.n_regions ?? 0), label: "Distinct change regions detected" },
    { value: resp.modality?.toUpperCase() || "OPTICAL", label: "Imagery type analysed" },
    { value: "grounded", label: "Change map overlaid on the AFTER image" },
  ] : [
    { value: "—", label: "Upload BEFORE and AFTER, then detect change" },
    { value: "—", label: "Distinct change regions detected" },
    { value: "—", label: "Imagery type analysed" },
    { value: "—", label: "Change map overlaid on the AFTER image" },
  ];
  const narrative = err ? err : resp ? resp.answer
    : "Upload two images of the same area at different dates, then run Detect change. SatQuery segments the difference and describes it.";

  const upBtn = { fontFamily: mono, fontSize: 11, letterSpacing: "0.1em", padding: "10px 16px", borderRadius: 999, border: "1px dashed rgba(var(--ink-rgb),0.3)", background: "none", color: "var(--ink-2)", cursor: "pointer" };

  return (
    <div style={{ padding: "92px clamp(16px,4vw,40px) 80px" }}>
      <div style={{ maxWidth: 1180, margin: "0 auto" }}>
        <span style={{ fontFamily: mono, fontSize: 11, letterSpacing: "0.14em", textTransform: "uppercase", color: "var(--muted-2)" }}>Compare</span>
        <h1 style={{ margin: "10px 0 0", fontWeight: 400, fontSize: "clamp(28px,3.4vw,44px)", lineHeight: 1.04, letterSpacing: "-0.03em" }}>What changed between two dates</h1>
        <p style={{ margin: "12px 0 0", maxWidth: 520, fontSize: 15, lineHeight: 1.55, color: "var(--muted)" }}>Upload the same area at two dates. Drag the divider to wipe between them; SatQuery segments the difference and describes it.</p>

        {/* wipe */}
        <div ref={wipeEl}
          onPointerDown={(e) => { setDragging(true); setWipeFromEvent(e); e.currentTarget.setPointerCapture(e.pointerId); }}
          onPointerMove={(e) => dragging && setWipeFromEvent(e)}
          onPointerUp={() => setDragging(false)}
          style={{ position: "relative", marginTop: 20, borderRadius: 20, overflow: "hidden", height: "min(52vh,500px)", minHeight: 220, background: "var(--slot-bg)", cursor: a && b ? "ew-resize" : "default", touchAction: "none", userSelect: "none" }}>
          {!a && !b && (
            <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center", color: "var(--muted-2)", fontFamily: mono, fontSize: 12, letterSpacing: "0.14em" }}>UPLOAD A BEFORE AND AN AFTER IMAGE</div>
          )}
          {afterImg && <img src={afterImg} alt="after" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover", clipPath: `inset(0 0 0 ${wipe}%)` }} />}
          {a?.url && <img src={a.url} alt="before" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover", clipPath: `inset(0 ${100 - wipe}% 0 0)` }} />}
          {(a || b) && <>
            <span style={{ position: "absolute", left: 16, bottom: 16, fontFamily: mono, fontSize: 10, letterSpacing: "0.14em", padding: "5px 11px", borderRadius: 999, background: "rgba(var(--ink-rgb),0.62)", color: "#F4F5F3", pointerEvents: "none" }}>BEFORE</span>
            <span style={{ position: "absolute", right: 16, bottom: 16, fontFamily: mono, fontSize: 10, letterSpacing: "0.14em", padding: "5px 11px", borderRadius: 999, background: "rgba(var(--ink-rgb),0.62)", color: "#F4F5F3", pointerEvents: "none" }}>AFTER</span>
            <div style={{ position: "absolute", top: 0, bottom: 0, left: `${wipe}%`, width: 2, background: "#F4F5F3", boxShadow: "0 0 18px rgba(0,0,0,0.35)", pointerEvents: "none" }}>
              <span style={{ position: "absolute", top: "50%", left: "50%", transform: "translate(-50%,-50%)", width: 44, height: 44, borderRadius: "50%", background: "#F4F5F3", boxShadow: "0 6px 20px rgba(0,0,0,0.3)", display: "flex", alignItems: "center", justifyContent: "center", fontFamily: mono, fontSize: 12, color: "#111" }}>↔</span>
            </div>
          </>}
          {loading && <div style={{ position: "absolute", inset: 0, background: "rgba(var(--ink-rgb),0.4)", display: "flex", alignItems: "center", justifyContent: "center", color: "#F4F5F3", fontFamily: mono, fontSize: 12, letterSpacing: "0.14em" }}>DETECTING CHANGE…</div>}
        </div>

        {/* controls */}
        <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 10, marginTop: 14 }}>
          <button onClick={() => aUp.current?.click()} className="sq-preset" style={upBtn}>{a ? "✓ BEFORE uploaded — replace" : "UPLOAD BEFORE"}</button>
          <button onClick={() => bUp.current?.click()} className="sq-preset" style={upBtn}>{b ? "✓ AFTER uploaded — replace" : "UPLOAD AFTER"}</button>
          <input ref={aUp} type="file" accept="image/*" hidden onChange={(e) => upload("A", e)} />
          <input ref={bUp} type="file" accept="image/*" hidden onChange={(e) => upload("B", e)} />
          <button onClick={run} disabled={loading || !a || !b} className="sq-solid" style={{ marginLeft: "auto", border: "none", background: "var(--btn-bg)", color: "var(--btn-fg)", fontSize: 14, padding: "11px 26px", borderRadius: 999, cursor: "pointer", opacity: loading || !a || !b ? 0.5 : 1 }}>{loading ? "Detecting…" : "Detect change"}</button>
        </div>

        {/* change cards */}
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(230px,1fr))", gap: 16, marginTop: 20 }}>
          {cards.map((c, i) => (
            <div key={i} style={{ padding: 24, borderRadius: 18, background: "var(--surface)", boxShadow: "0 1px 2px rgba(var(--ink-rgb),0.06)" }}>
              <div style={{ fontSize: 28, fontWeight: 300, letterSpacing: "-0.03em", color: "var(--accent)" }}>{c.value}</div>
              <div style={{ marginTop: 8, fontSize: 14, lineHeight: 1.5, color: "var(--muted)" }}>{c.label}</div>
            </div>
          ))}
        </div>

        {/* narrative */}
        <div style={{ marginTop: 16, padding: 28, borderRadius: 18, background: "var(--btn-bg)", color: "var(--btn-fg)" }}>
          <div style={{ fontFamily: mono, fontSize: 11, letterSpacing: "0.1em", textTransform: "uppercase", color: "rgba(var(--surface-rgb),0.5)" }}>Change narrative</div>
          <p style={{ margin: "14px 0 0", maxWidth: 760, fontSize: 19, lineHeight: 1.55, letterSpacing: "-0.01em" }}>{narrative}</p>
        </div>
      </div>
    </div>
  );
}
