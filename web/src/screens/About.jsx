import React from "react";
const mono = "'IBM Plex Mono',monospace";

const PIPELINE = [
  { num: "01", title: "Imagery layer", body: "Optical, multispectral and SAR tiles are read on CPU. Spectral indices (NDVI, NDWI) and morphology produce the grounded masks the demo shows today." },
  { num: "02", title: "Question router", body: "A rule-based router maps each plain-English question to presence, counting, segmentation, coverage or change. An optional CLIP / RemoteCLIP layer adds zero-shot scene labels." },
  { num: "03", title: "Fine-tuned model — in progress", body: "GeoChat, a remote-sensing LLaVA, is being fine-tuned with QLoRA on the RSVQA-LR dataset to replace the heuristics for open-ended question answering." },
  { num: "04", title: "Serving", body: "One FastAPI process serves the API and the grounded overlays. The demo needs no GPU; fine-tuning runs on a free Colab T4." },
];
const DATASETS = [
  { name: "RSVQA-LR", use: "Question-answering fine-tuning (Sentinel-2, low resolution)", res: "10 m" },
  { name: "RSVQA-HR", use: "Higher-resolution question answering (optional, next)", res: "0.15 m" },
  { name: "RSVQAxBEN", use: "Large-scale VQA over BigEarthNet / Sentinel-2 (optional)", res: "10 m" },
  { name: "GeoChat / LLaVA", use: "Base vision-language models we fine-tune", res: "—" },
  { name: "CLIP / RemoteCLIP", use: "Optional zero-shot scene labels", res: "—" },
  { name: "NASA · USGS · ESA", use: "Public-domain sample imagery used in the demo", res: "—" },
];

export default function About() {
  return (
    <div style={{ padding: "92px clamp(16px,4vw,40px) 80px" }}>
      <div style={{ maxWidth: 1180, margin: "0 auto" }}>
        <span style={{ fontFamily: mono, fontSize: 11, letterSpacing: "0.14em", textTransform: "uppercase", color: "var(--muted-2)" }}>About</span>
        <h1 style={{ margin: "14px 0 0", maxWidth: 820, fontWeight: 400, fontSize: "clamp(34px,5vw,64px)", lineHeight: 1.02, letterSpacing: "-0.035em" }}>A vision-language stack built for overhead imagery</h1>
        <p style={{ margin: "22px 0 0", maxWidth: 640, fontSize: 17, lineHeight: 1.65, color: "var(--muted)" }}>General multimodal models are trained on ground-level photographs. SatQuery AI is built for overhead imagery — nadir geometry, multispectral bands and SAR. A fast classic computer-vision engine runs the live demo today, while a remote-sensing vision-language model (GeoChat, fine-tuned on RSVQA) is being trained to take over open-ended answering.</p>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(240px,1fr))", gap: 28, marginTop: 64 }}>
          {PIPELINE.map((p) => (
            <div key={p.num} style={{ paddingTop: 24, borderTop: "1px solid rgba(var(--ink-rgb),0.14)" }}>
              <span style={{ fontFamily: mono, fontSize: 12, color: "var(--accent)" }}>{p.num}</span>
              <h3 style={{ margin: "12px 0 0", fontSize: 20, fontWeight: 500, letterSpacing: "-0.02em" }}>{p.title}</h3>
              <p style={{ margin: "10px 0 0", fontSize: 14, lineHeight: 1.65, color: "var(--muted)" }}>{p.body}</p>
            </div>
          ))}
        </div>

        <h2 style={{ margin: "88px 0 0", fontWeight: 400, fontSize: "clamp(26px,3.4vw,40px)", letterSpacing: "-0.03em" }}>Datasets</h2>
        <div style={{ marginTop: 24, borderRadius: 18, background: "var(--surface)", overflow: "hidden", boxShadow: "0 1px 2px rgba(var(--ink-rgb),0.06)" }}>
          {DATASETS.map((d) => (
            <div key={d.name} style={{ display: "grid", gridTemplateColumns: "minmax(0,1fr) minmax(0,1.6fr) minmax(0,0.7fr)", gap: 16, padding: "20px 26px", borderBottom: "1px solid rgba(var(--ink-rgb),0.06)", alignItems: "center" }}>
              <span style={{ fontSize: 15, fontWeight: 500 }}>{d.name}</span>
              <span style={{ fontSize: 14, color: "var(--muted)", lineHeight: 1.5 }}>{d.use}</span>
              <span style={{ fontFamily: mono, fontSize: 12, color: "var(--muted-2)", textAlign: "right" }}>{d.res}</span>
            </div>
          ))}
        </div>

        <div style={{ marginTop: 64, padding: 36, borderRadius: 20, background: "rgba(var(--ink-rgb),0.035)" }}>
          <h2 style={{ margin: 0, fontWeight: 400, fontSize: "clamp(22px,2.6vw,30px)", letterSpacing: "-0.025em" }}>Limits worth knowing</h2>
          <p style={{ margin: "14px 0 0", maxWidth: 700, fontSize: 15, lineHeight: 1.7, color: "var(--muted)" }}>The live demo runs on classic computer-vision heuristics, so its percentages are approximate and colour-dependent — false-colour and algal scenes can be misread, and it estimates coverage rather than delineating exact boundaries. Nothing shown here is a model-accuracy benchmark: the numbers are grounded measurements taken from the current image. The GeoChat fine-tune (training in progress on RSVQA-LR) is what will improve open-ended answers and remove these edge cases.</p>
        </div>
      </div>
    </div>
  );
}
