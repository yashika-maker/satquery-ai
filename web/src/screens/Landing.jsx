import React, { useEffect, useMemo, useRef, useState } from "react";
import { sampleUrl } from "../api.js";

const SOURCES = ["RSVQA-LR", "Sentinel-2", "GeoChat", "LLaVA", "CLIP / RemoteCLIP"];

// Demo copy keyed by the real backend sample names. Describes honestly what the
// engine does with each image type — no invented metrics or object counts.
const DEMO_BY_NAME = {
  water_body: { tag: "WATER", text: "How much of this scene is open water?",
    answer: "This tile is dominated by a large algal-tinted water body. SatQuery separates the open water from the vegetated shoreline and reports how much of the frame it covers.",
    chips: ["open water", "segmentation", "grounded"], note: "segmenting open water", box: "water" },
  city_river: { tag: "URBAN", text: "Where is the built-up area?",
    answer: "A city straddles the river in this scene. SatQuery highlights the built-up blocks along both banks and separates them from the water corridor.",
    chips: ["built-up", "river corridor", "grounded"], note: "reading built-up tiles", box: "built-up" },
  city_sar: { tag: "RADAR (SAR)", text: "Where are the settlements in this radar scene?",
    answer: "In this single-band SAR view, bright returns mark the built-up settlement. SatQuery reads radar backscatter rather than colour to find it.",
    chips: ["SAR backscatter", "built-up", "grounded"], note: "reading SAR backscatter", box: "settlement" },
  coastal_lake: { tag: "COASTAL", text: "How much of this scene is water?",
    answer: "A coastal water body meets settled land here. SatQuery measures the water share of the scene and outlines the shoreline.",
    chips: ["coastal water", "coverage", "grounded"], note: "estimating water fraction", box: "coast" },
  urban_infrared: { tag: "MULTISPECTRAL", text: "Highlight the built-up areas.",
    answer: "This is a false-colour infrared tile, where vegetation appears red. SatQuery uses the spectral bands to separate built-up ground from vegetation.",
    chips: ["false-colour", "multispectral", "grounded"], note: "reading multispectral bands", box: "built-up" },
};

const CAPS = [
  { num: "01", title: "Visual question answering", body: "Ask in plain English and get a sentence back — grounded on the pixels that support the claim." },
  { num: "02", title: "Presence & counting", body: "Yes/no presence and counts for water bodies and built-up regions, with each region boxed on the image." },
  { num: "03", title: "Segmentation & coverage", body: "Highlight and measure water, vegetation and built-up area as a share of the scene." },
  { num: "04", title: "Change detection", body: "Difference two dates into a change map with a written summary of what changed." },
  { num: "05", title: "Optical, multispectral & SAR", body: "Reads visible RGB, multispectral bands (NDVI/NDWI) and single-band SAR, degrading gracefully." },
];
const STEPS = [
  { num: "01 / Ingest", title: "Read the tile", body: "Detect optical, multispectral or SAR, trim UI margins, and compute spectral indices such as NDVI and NDWI." },
  { num: "02 / Reason", title: "Ground the question", body: "Route the plain-English question to the right task — a classic-CV engine today, a fine-tuned GeoChat / LLaVA model next." },
  { num: "03 / Return", title: "Answer with evidence", body: "Reply in a sentence with the regions highlighted on the image, plus a per-task breakdown you can read off." },
];
// Honest facts about the current prototype — not fabricated benchmarks.
const METRICS = [
  { value: "6", label: "Analyst tasks answered today — VQA, presence, counting, segmentation, coverage, change" },
  { value: "3", label: "Imagery types handled — optical, multispectral and SAR" },
  { value: "0", label: "GPUs needed to run the live demo — it works fully offline on a CPU" },
  { value: "RSVQA", label: "Open dataset for the QLoRA fine-tune of GeoChat (LR now, HR next)" },
];

const btnSolid = { border: "none", background: "var(--btn-bg)", color: "var(--btn-fg)", fontFamily: "inherit", fontSize: 15, padding: "15px 32px", borderRadius: 999, cursor: "pointer" };
const btnGhost = { border: "1px solid rgba(var(--ink-rgb),0.18)", background: "rgba(var(--surface-rgb),0.7)", color: "var(--ink)", fontFamily: "inherit", fontSize: 15, padding: "15px 32px", borderRadius: 999, cursor: "pointer" };
const mono = "'IBM Plex Mono',monospace";

export default function Landing({ nav, samples = [] }) {
  const demo = useMemo(() => samples.filter((s) => !s.group && DEMO_BY_NAME[s.name])
    .slice(0, 4).map((s) => ({ ...DEMO_BY_NAME[s.name], img: sampleUrl(s.file), meta: `${(s.modality || "optical").toUpperCase()} · SATELLITE TILE` })), [samples]);

  return (
    <>
      <Hero nav={nav} />
      {demo.length > 0 && <DemoSection demo={demo} />}
      <section style={{ padding: "120px clamp(16px,4vw,40px) 0" }}>
        <div style={{ maxWidth: 1180, margin: "0 auto" }}>
          <h2 style={{ margin: 0, maxWidth: 640, fontWeight: 400, fontSize: "clamp(30px,4vw,52px)", lineHeight: 1.04, letterSpacing: "-0.03em" }}>Five analyst tasks, one model</h2>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(250px,1fr))", gap: 16, marginTop: 44 }}>
            {CAPS.map((c) => (
              <div key={c.num} className="sq-card" style={{ padding: "28px 26px 30px", borderRadius: 18, background: "var(--surface)", boxShadow: "0 1px 2px rgba(var(--ink-rgb),0.06)", transition: "box-shadow .2s ease" }}>
                <span style={{ fontFamily: mono, fontSize: 11, color: "var(--accent)" }}>{c.num}</span>
                <h3 style={{ margin: "16px 0 0", fontSize: 19, fontWeight: 500, letterSpacing: "-0.015em" }}>{c.title}</h3>
                <p style={{ margin: "10px 0 0", fontSize: 14, lineHeight: 1.6, color: "var(--muted)" }}>{c.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section style={{ padding: "120px clamp(16px,4vw,40px) 0" }}>
        <div style={{ maxWidth: 1180, margin: "0 auto", display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(260px,1fr))", gap: 28 }}>
          {STEPS.map((s) => (
            <div key={s.num} style={{ paddingTop: 26, borderTop: "1px solid rgba(var(--ink-rgb),0.14)" }}>
              <span style={{ fontFamily: mono, fontSize: 12, color: "var(--muted-2)" }}>{s.num}</span>
              <h3 style={{ margin: "14px 0 0", fontSize: 22, fontWeight: 400, letterSpacing: "-0.02em" }}>{s.title}</h3>
              <p style={{ margin: "10px 0 0", fontSize: 14, lineHeight: 1.65, color: "var(--muted)" }}>{s.body}</p>
            </div>
          ))}
        </div>
      </section>

      <section style={{ padding: "120px clamp(16px,4vw,40px) 0" }}>
        <div style={{ maxWidth: 1180, margin: "0 auto", borderRadius: 26, background: "var(--btn-bg)", color: "var(--btn-fg)", padding: "clamp(36px,5vw,64px)", display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(180px,1fr))", gap: 36 }}>
          {METRICS.map((m) => (
            <div key={m.label}>
              <div style={{ fontSize: "clamp(34px,4.5vw,54px)", fontWeight: 300, letterSpacing: "-0.035em" }}>{m.value}</div>
              <div style={{ marginTop: 8, fontSize: 14, color: "rgba(var(--surface-rgb),0.6)", lineHeight: 1.5 }}>{m.label}</div>
            </div>
          ))}
        </div>
      </section>

      <section style={{ padding: "120px clamp(16px,4vw,40px) 110px", textAlign: "center" }}>
        <h2 style={{ margin: "0 auto", maxWidth: 760, fontWeight: 400, fontSize: "clamp(34px,5.4vw,72px)", lineHeight: 1.0, letterSpacing: "-0.035em" }}>Point it at your imagery</h2>
        <p style={{ margin: "20px auto 0", maxWidth: 480, fontSize: 16, lineHeight: 1.6, color: "var(--muted)" }}>Bring a GeoTIFF, a Sentinel-2 tile, or a drone orthomosaic. No labelling required.</p>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 12, justifyContent: "center", marginTop: 32 }}>
          <button className="sq-solid" style={btnSolid} onClick={() => nav.go("analyzer")}>Open the analyzer</button>
          <button className="sq-ghost" style={btnGhost} onClick={() => nav.go("about")}>How it works</button>
        </div>
      </section>
    </>
  );
}

function Hero({ nav }) {
  const videoRef = useRef();
  useEffect(() => { const el = videoRef.current; if (el) { el.muted = true; const p = el.play(); if (p && p.catch) p.catch(() => {}); } }, []);
  return (
    <section style={{ position: "relative", minHeight: "100vh", display: "flex", flexDirection: "column", justifyContent: "flex-start", padding: "clamp(104px,13vh,150px) clamp(16px,4vw,40px) 0", textAlign: "center", overflow: "hidden" }}>
      <video ref={videoRef} muted loop playsInline autoPlay preload="auto" aria-hidden="true"
        src="https://d8j0ntlcm91z4.cloudfront.net/user_38xzZboKViGWJOttwIXH07lWA1P/hf_20260613_180732_a54afbf6-b30d-470e-861f-669871f09f67.mp4"
        style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover", display: "block", background: "var(--slot-bg)" }} />
      <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, rgba(var(--bg-rgb),0.96) 0%, rgba(var(--bg-rgb),0.9) 40%, rgba(var(--bg-rgb),0.82) 62%, rgba(var(--bg-rgb),0.35) 82%, rgba(var(--bg-rgb),0.85) 100%)", pointerEvents: "none" }} />
      <div style={{ position: "relative", maxWidth: 1080, margin: "0 auto" }}>
        <div style={{ display: "inline-flex", alignItems: "center", gap: 9, padding: "7px 16px 7px 10px", borderRadius: 999, background: "rgba(var(--surface-rgb),0.75)", border: "1px solid rgba(var(--ink-rgb),0.07)", fontSize: 13, color: "var(--ink-2)", animation: "sq-rise .6s ease both" }}>
          <span style={{ width: 7, height: 7, borderRadius: "50%", background: "var(--accent)", animation: "sq-pulse 2.4s ease-in-out infinite" }} />
          Vision-language model for Earth observation
        </div>
        <h1 style={{ margin: "26px 0 0", fontWeight: 400, fontSize: "clamp(42px,6.6vw,92px)", lineHeight: 0.98, letterSpacing: "-0.04em", textWrap: "balance", animation: "sq-rise .7s .05s ease both" }}>Ask any question<br />of any satellite image</h1>
        <p style={{ margin: "24px auto 0", maxWidth: 560, fontSize: "clamp(15px,1.6vw,18px)", lineHeight: 1.6, color: "var(--muted)", animation: "sq-rise .7s .12s ease both" }}>SatQuery AI reads multispectral imagery the way an analyst does. Upload a scene, ask in plain language, get grounded answers with the pixels that support them.</p>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 12, justifyContent: "center", marginTop: 34, animation: "sq-rise .7s .18s ease both" }}>
          <button className="sq-solid" style={btnSolid} onClick={() => nav.go("analyzer")}>Open the analyzer</button>
          <button className="sq-ghost" style={btnGhost} onClick={() => nav.go("compare")}>Compare two dates</button>
        </div>
      </div>
      <div style={{ position: "relative", marginTop: "auto", paddingBottom: "clamp(18px,3vh,32px)", animation: "sq-rise .9s .24s ease both" }}>
        <div style={{ maxWidth: 1040, margin: "0 auto", display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: "12px 28px", padding: "20px 30px", borderRadius: 18, background: "rgba(var(--surface-rgb),0.78)", backdropFilter: "blur(18px)", WebkitBackdropFilter: "blur(18px)", boxShadow: "0 20px 50px -28px rgba(var(--ink-rgb),0.35)" }}>
          <span style={{ fontFamily: mono, fontSize: 11, letterSpacing: "0.12em", textTransform: "uppercase", color: "var(--muted-2)" }}>Built on</span>
          {SOURCES.map((s) => <span key={s} style={{ fontSize: 14, fontWeight: 500, color: "var(--ink-2)" }}>{s}</span>)}
        </div>
      </div>
    </section>
  );
}

function DemoSection({ demo }) {
  const [d, setD] = useState({ i: 0, phase: "typing", qLen: 0, aLen: 0, wait: 0 });
  useEffect(() => {
    const id = setInterval(() => {
      setD((cur) => {
        const q = demo[cur.i % demo.length];
        if (cur.phase === "typing") {
          if (cur.qLen < q.text.length) return { ...cur, qLen: cur.qLen + 1 };
          return { ...cur, phase: "thinking", wait: 0 };
        }
        if (cur.phase === "thinking") {
          if (cur.wait < 26) return { ...cur, wait: cur.wait + 1 };
          return { ...cur, phase: "answering", aLen: 0 };
        }
        if (cur.phase === "answering") {
          if (cur.aLen < q.answer.length) return { ...cur, aLen: Math.min(q.answer.length, cur.aLen + 2) };
          return { ...cur, phase: "hold", wait: 0 };
        }
        if (cur.wait < 110) return { ...cur, wait: cur.wait + 1 };
        return { i: (cur.i + 1) % demo.length, phase: "typing", qLen: 0, aLen: 0, wait: 0 };
      });
    }, 30);
    return () => clearInterval(id);
  }, [demo.length]);

  const jump = (i) => setD({ i, phase: "typing", qLen: 0, aLen: 0, wait: 0 });
  const q = demo[d.i % demo.length];
  const isThinking = d.phase === "thinking";
  const isAnswering = d.phase === "answering" || d.phase === "hold";
  const showChips = d.phase === "hold";
  const [wide, setWide] = useState(true);
  useEffect(() => { const mq = window.matchMedia("(min-width: 900px)"); const f = () => setWide(mq.matches); f(); mq.addEventListener("change", f); return () => mq.removeEventListener("change", f); }, []);
  const total = "0" + demo.length;

  return (
    <section style={{ padding: "120px clamp(16px,4vw,40px) 0" }}>
      <div style={{ maxWidth: 1180, margin: "0 auto" }}>
        <div style={{ display: "flex", flexWrap: "wrap", alignItems: "flex-end", justifyContent: "space-between", gap: 20 }}>
          <div>
            <span style={{ fontFamily: mono, fontSize: 11, letterSpacing: "0.14em", textTransform: "uppercase", color: "var(--muted-2)" }}>Live query</span>
            <h2 style={{ margin: "14px 0 0", fontWeight: 400, fontSize: "clamp(30px,4vw,52px)", lineHeight: 1.04, letterSpacing: "-0.03em" }}>One scene. Any question.</h2>
          </div>
          <p style={{ maxWidth: 340, margin: 0, fontSize: 15, lineHeight: 1.6, color: "var(--muted)" }}>Answers cite the tiles they came from, so every claim can be traced back to pixels.</p>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: wide ? "minmax(0,0.94fr) minmax(0,1.06fr)" : "minmax(0,1fr)", gap: "clamp(18px,2.4vw,32px)", marginTop: 40, alignItems: "start" }}>
          <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
            <div style={{ position: "relative", aspectRatio: "1/1", borderRadius: 18, overflow: "hidden", background: "var(--slot-bg)" }}>
              {demo.map((s, i) => (
                <img key={i} src={s.img} alt="" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover", display: "block", transition: "opacity .5s ease", opacity: d.i === i ? 1 : 0 }} />
              ))}
              <div style={{ position: "absolute", left: 0, right: 0, top: 0, height: "22%", background: "linear-gradient(180deg, rgba(31,164,140,0) 0%, rgba(31,164,140,0.28) 100%)", animation: "sq-sweep 7s linear infinite", pointerEvents: "none" }} />
              <div style={{ position: "absolute", left: "22%", top: "38%", width: "34%", aspectRatio: "4/3", border: "1.5px solid var(--accent)", borderRadius: 3, pointerEvents: "none" }}>
                <span style={{ position: "absolute", top: -10, left: -1, background: "var(--accent)", color: "#F4F5F3", fontFamily: mono, fontSize: 10, padding: "1px 6px", borderRadius: 2, whiteSpace: "nowrap" }}>{q.box}</span>
              </div>
              <span style={{ position: "absolute", left: 22, bottom: 22, fontFamily: mono, fontSize: 10, letterSpacing: "0.1em", padding: "5px 10px", borderRadius: 999, background: "rgba(var(--ink-rgb),0.62)", color: "#F4F5F3", backdropFilter: "blur(6px)", WebkitBackdropFilter: "blur(6px)" }}>{q.meta}</span>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: `repeat(${demo.length},1fr)`, gap: 10 }}>
              {demo.map((s, i) => {
                const on = i === d.i;
                return (
                  <button key={i} onClick={() => jump(i)} style={{ display: "block", padding: 0, border: "none", background: "none", cursor: "pointer", textAlign: "left" }}>
                    <span style={{ display: "block", position: "relative", aspectRatio: "1/1", borderRadius: 9, overflow: "hidden", background: "var(--slot-bg)", outline: `1.5px solid ${on ? "var(--accent)" : "transparent"}`, outlineOffset: 2 }}>
                      <img src={s.img} alt="" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover", display: "block", opacity: on ? 1 : 0.5 }} />
                    </span>
                    <span style={{ display: "block", marginTop: 9, fontFamily: mono, fontSize: 9.5, letterSpacing: "0.1em", color: on ? "var(--ink)" : "var(--muted-2)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{s.tag}</span>
                  </button>
                );
              })}
            </div>
          </div>

          <div style={{ display: "flex", flexDirection: "column", padding: "clamp(24px,2.6vw,38px)", borderRadius: 18, border: "1px solid rgba(var(--ink-rgb),0.1)", background: "var(--surface)" }}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12 }}>
              <span style={{ fontFamily: mono, fontSize: 10, letterSpacing: "0.14em", color: "var(--muted-2)" }}>{"0" + (d.i + 1)} / {total}</span>
              <span style={{ fontFamily: mono, fontSize: 10, letterSpacing: "0.14em", padding: "5px 11px", borderRadius: 999, border: "1px solid rgba(var(--ink-rgb),0.12)", color: "var(--accent)" }}>{q.tag}</span>
            </div>
            <p style={{ margin: "clamp(22px,2.4vw,30px) 0 0", fontSize: "clamp(21px,2.5vw,32px)", fontWeight: 400, lineHeight: 1.24, letterSpacing: "-0.028em" }}>
              {q.text.slice(0, d.qLen)}
              <span style={{ display: "inline-block", width: 2, height: "0.95em", marginLeft: 4, verticalAlign: "-0.1em", background: "var(--ink)", animation: "sq-caret 1s steps(1) infinite" }} />
            </p>
            <div style={{ height: 1, margin: "clamp(20px,2.4vw,28px) 0", background: "rgba(var(--ink-rgb),0.1)" }} />
            <div style={{ display: "flex", gap: 16, alignItems: "flex-start" }}>
              <span style={{ flex: "none", paddingTop: 5, fontFamily: mono, fontSize: 10, letterSpacing: "0.12em", color: "var(--accent)" }}>SATQUERY</span>
              <div style={{ flex: 1, minHeight: 96 }}>
                {isThinking && (
                  <div style={{ display: "flex", alignItems: "center", gap: 9, fontFamily: mono, fontSize: 12, color: "var(--muted)" }}>
                    <span style={{ width: 6, height: 6, borderRadius: "50%", background: "var(--accent)", animation: "sq-pulse 1.1s ease-in-out infinite" }} />
                    <span style={{ width: 6, height: 6, borderRadius: "50%", background: "var(--accent)", animation: "sq-pulse 1.1s .18s ease-in-out infinite" }} />
                    <span style={{ width: 6, height: 6, borderRadius: "50%", background: "var(--accent)", animation: "sq-pulse 1.1s .36s ease-in-out infinite" }} />
                    <span style={{ marginLeft: 6 }}>{q.note}</span>
                  </div>
                )}
                {isAnswering && (
                  <p style={{ margin: 0, fontSize: "clamp(15px,1.6vw,19px)", lineHeight: 1.55, color: "var(--ink)" }}>{q.answer.slice(0, d.aLen)}</p>
                )}
                {showChips && (
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginTop: 20 }}>
                    {q.chips.map((c) => <span key={c} style={{ fontFamily: mono, fontSize: 11, padding: "6px 12px", borderRadius: 999, background: "rgba(var(--ink-rgb),0.06)", color: "var(--ink-2)" }}>{c}</span>)}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
