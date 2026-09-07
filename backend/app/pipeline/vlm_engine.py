"""SatQuery-VL — our fine-tuned Qwen2-VL-2B, served with Transformers.

Runs the merged HF model directly (Apple MPS on a Mac, else CPU). No MLX
conversion step, so it sidesteps the mlx-vlm / transformers version churn.

It is the reasoning brain: it sees the satellite image AND the measured CV
"evidence" (coverage %, regions, adjacency), so any phrasing works and the
numbers stay grounded. If the model or torch/transformers are unavailable it
reports ``available = False`` and the caller falls back to the offline
classic-CV engine — the demo never hard-fails.
"""
from __future__ import annotations
import re
from pathlib import Path

from .. import config

_HL_RE = re.compile(r"highlight\s*[:=]\s*(water|vegetation|built[\s-]?up|none)", re.I)

SYSTEM = (
    "You are SatQuery-VL, a remote-sensing image analyst. You are shown one "
    "satellite / aerial image and a question about it. Answer in 2-4 complete "
    "sentences in plain English: first answer the question directly, then "
    "briefly describe the relevant features and where they are in the scene. "
    "Base your answer on what is visible in the image, using the measured "
    "EVIDENCE below for quantities and locations — do not invent numbers beyond "
    "it. If something cannot be determined from a single optical image (e.g. "
    "exact elevation, water depth, place names), say so honestly instead of "
    "guessing. After your answer, on a new line output exactly one tag naming "
    "the single most relevant layer to highlight for this question, or 'none' "
    "if highlighting is not useful:\n"
    "HIGHLIGHT: <water|vegetation|builtup|none>"
)


def _evidence_text(ev: dict) -> str:
    if not ev:
        return "EVIDENCE: (none)"
    lines = ["EVIDENCE (measured by the grounding pipeline):"]
    cov = ev.get("coverage", {})
    if cov:
        lines.append("- land cover: " + ", ".join(
            f"{k} {round(v * 100)}%" for k, v in cov.items()))
    for k in ("water", "vegetation", "builtup"):
        c = ev.get(k)
        if c and c.get("present"):
            loc = c.get("region") or "the scene"
            lines.append(f"- {k}: present, ~{round(c['frac'] * 100)}%, mostly in {loc}")
    if ev.get("water_type"):
        lines.append(f"- water looks like: {ev['water_type']}")
    if ev.get("setting"):
        lines.append(f"- overall setting: {ev['setting']}")
    adj = ev.get("adjacency")
    if adj:
        lines.append(f"- around the water edge: built-up ~{round(adj.get('builtup',0)*100)}%, "
                     f"vegetation ~{round(adj.get('vegetation',0)*100)}%")
    return "\n".join(lines)


class VLM:
    def __init__(self):
        self.available = False
        self.model = None
        self.processor = None
        self.model_id = None
        self.device = "cpu"
        self._torch = None
        self._reason = "not initialised"
        if not config.USE_VLM:
            self._reason = "disabled via SATQUERY_USE_VLM=0"
            return
        try:
            import torch
            from transformers import Qwen2VLForConditionalGeneration, AutoProcessor
            self._torch = torch
            self._Model = Qwen2VLForConditionalGeneration
            self._AutoProcessor = AutoProcessor
        except Exception as e:  # torch / transformers missing
            self._reason = f"torch/transformers not importable ({e})"
            print(f"[vlm] {self._reason} -> classic-CV fallback")
            return
        self._load()

    def _load(self):
        path = Path(config.VLM_MODEL)
        if not path.exists():
            self._reason = f"model dir not found: {path}"
            print(f"[vlm] {self._reason} -> classic-CV fallback")
            return
        torch = self._torch
        try:
            dev = config.VLM_DEVICE
            if dev == "auto":
                dev = "mps" if torch.backends.mps.is_available() else "cpu"
            self.device = dev
            dtype = torch.float16 if dev in ("mps", "cuda") else torch.float32
            self.model = self._Model.from_pretrained(
                str(path), torch_dtype=dtype).to(dev).eval()
            self.processor = self._AutoProcessor.from_pretrained(config.VLM_PROCESSOR)
            self.model_id = str(path)
            self.available = True
            self._reason = "ready"
            print(f"[vlm] SatQuery-VL loaded (transformers/{dev}): {path}")
        except Exception as e:
            self._reason = f"load failed ({e})"
            print(f"[vlm] {self._reason} -> classic-CV fallback")

    # -- inference --------------------------------------------------------
    def answer(self, scene, question: str, evidence: dict) -> dict:
        if not self.available:
            raise RuntimeError("VLM not available")
        from PIL import Image
        torch = self._torch
        img = Image.fromarray(scene.rgb)
        body = f"{_evidence_text(evidence)}\n\nQUESTION: {question.strip()}"
        messages = [{"role": "user", "content": [
            {"type": "image"},
            {"type": "text", "text": f"{SYSTEM}\n\n{body}"},
        ]}]
        text = self.processor.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True)
        inputs = self.processor(text=[text], images=[img],
                                return_tensors="pt").to(self.device)
        with torch.no_grad():
            out = self.model.generate(**inputs, max_new_tokens=config.VLM_MAX_TOKENS,
                                      do_sample=False)
        gen = out[:, inputs["input_ids"].shape[1]:]
        txt = self.processor.batch_decode(gen, skip_special_tokens=True)[0]
        return {"answer": self._clean(txt), "highlight": self._highlight(txt)}

    @staticmethod
    def _highlight(text: str):
        m = _HL_RE.search(text or "")
        if not m:
            return None
        v = m.group(1).lower().replace("-", "").replace(" ", "")
        return {"water": "water", "vegetation": "vegetation",
                "builtup": "builtup"}.get(v)

    @staticmethod
    def _clean(text: str) -> str:
        text = _HL_RE.sub("", text or "").strip()
        return re.sub(r"\s*\n\s*$", "", text).strip() or \
            "I couldn't produce a description for this image."
