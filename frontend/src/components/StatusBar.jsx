import React from "react";

function Pill({ on, label, title }) {
  return (
    <span
      title={title}
      className={
        "px-2.5 py-1 rounded-full text-xs font-medium border " +
        (on
          ? "bg-accent2/15 text-accent2 border-accent2/40"
          : "bg-space-700 text-slate-400 border-space-600")
      }
    >
      <span className="mr-1">{on ? "●" : "○"}</span>
      {label}
    </span>
  );
}

export default function StatusBar({ status }) {
  if (!status) return null;
  return (
    <div className="flex flex-wrap gap-2 items-center">
      <Pill on={status.classic_cv} label="Classic-CV engine" title="Offline CV pipeline (always on)" />
      <Pill
        on={status.clip_semantic}
        label={status.clip_semantic ? `CLIP: ${status.clip_model}` : "CLIP semantic (off)"}
        title="Optional CLIP/RemoteCLIP semantic layer"
      />
      <Pill
        on={status.finetuned_adapter}
        label="GeoChat adapter"
        title="Fine-tuned LoRA adapter (train on Colab)"
      />
    </div>
  );
}
