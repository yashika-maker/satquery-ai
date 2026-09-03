import React from "react";
import { sampleUrl } from "../api";

const MOD_COLOR = {
  optical: "text-sky-300",
  multispectral: "text-fuchsia-300",
  sar: "text-amber-300",
};

export default function SampleGallery({ samples, selected, onPick, filter }) {
  const list = filter ? samples.filter(filter) : samples;
  return (
    <div className="grid grid-cols-2 gap-2">
      {list.map((s) => (
        <button
          key={s.name}
          onClick={() => onPick(s)}
          className={
            "group rounded-lg overflow-hidden border text-left transition " +
            (selected === s.name
              ? "border-accent ring-2 ring-accent/40"
              : "border-space-600 hover:border-space-500")
          }
        >
          <img
            src={sampleUrl(s.file)}
            alt={s.title}
            className="w-full h-20 object-cover"
          />
          <div className="px-2 py-1.5 bg-space-800">
            <div className="text-[11px] leading-tight text-slate-200 truncate">
              {s.title}
            </div>
            <div className={"text-[10px] uppercase tracking-wide " + (MOD_COLOR[s.modality] || "text-slate-400")}>
              {s.modality}
            </div>
          </div>
        </button>
      ))}
    </div>
  );
}
