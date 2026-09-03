"""SatQuery-VL — our fine-tuned Qwen2-VL-2B, served locally with Apple MLX.

This is the reasoning brain. Unlike the keyword router it *understands* the
question, so any phrasing works. It is grounded two ways:

  * it sees the actual satellite image, and
  * it is handed the measured CV "evidence" (coverage %, regions, adjacency)
    so its numbers stay honest.

It runs fully on-device on Apple Silicon (no external API), so it remains
entirely our own trained model. If MLX or the model weights are unavailable
(e.g. on a non-Mac box, or before training is done) it reports
``available = False`` and the caller falls back to the offline classic-CV
engine — the demo never hard-fails.
"""
from __future__ import annotations
import io
import os
import re
import tempfile
from pathlib import Path

from .. import config

_HL_RE = re.compile(r"highlight\s*[:=]\s*(water|vegetation|built[\s-]?up|none)", re.I)

SYSTEM = (
    "You are SatQuery-VL, a remote-sensing image analyst. You are shown one "
    "satellite / aerial image and a question about it. Answer the question "
    "directly and concisely (1-3 sentences) in plain English, as a helpful "
    "assistant would. Base your answer on what is visible in the image, using "
    "the measured EVIDENCE below for quantities and locations — do not invent "
    "numbers beyond it. If something cannot be determined from a single optical "
    "image (e.g. exact elevation, water depth, place names), say so honestly "
    "instead of guessing. After your answer, on a new line output exactly one "
    "tag naming the single most relevant layer to highlight for this question, "
    "or 'none' if highlighting is not useful:\n"
    "HIGHLIGHT: <water|vegetation|builtup|none>"
)


def _evidence_text(ev: dict) -> str:
    """Render the CV evidence dict as a short, model-friendly block."""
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
    if ev.get("counts"):
        lines.append("- distinct regions: " + ", ".join(
            f"{k}={v}" for k, v in ev["counts"].items()))
    return "\n".join(lines)


class VLM:
    """Lazy wrapper around an MLX Qwen2-VL model. Import/loads are best-effort."""

    def __init__(self):
        self.available = False
        self.model = None
        self.processor = None
        self.model_id = None
        self._load = None
        self._generate = None
        if not config.USE_VLM:
            self._reason = "disabled via SATQUERY_USE_VLM=0"
            return
        try:
            from mlx_vlm import load, generate  # noqa
            from mlx_vlm.prompt_utils import apply_chat_template  # noqa
            self._load = load
            self._generate = generate
            self._apply_chat_template = apply_chat_template
        except Exception as e:  # mlx only exists on Apple Silicon
            self._reason = f"mlx-vlm not importable ({e})"
            return
        self._try_load()

    def _try_load(self):
        fine = Path(config.VLM_MODEL)
        target = str(fine) if fine.exists() else config.VLM_BASE_FALLBACK
        try:
            self.model, self.processor = self._load(target)
            self.model_id = target
            self.available = True
            self._reason = "ready"
            tag = "fine-tuned" if fine.exists() else "base (not yet fine-tuned)"
            print(f"[vlm] SatQuery-VL loaded: {target}  [{tag}]")
        except Exception as e:
            self._reason = f"load failed ({e})"
            print(f"[vlm] SatQuery-VL unavailable -> classic-CV fallback: {e}")

    # -- inference --------------------------------------------------------
    def answer(self, scene, question: str, evidence: dict) -> dict:
        """Return {'answer': str, 'highlight': water|vegetation|builtup|None}."""
        if not self.available:
            raise RuntimeError("VLM not available")
        img_path, tmp = self._image_path(scene)
        try:
            prompt_body = (
                f"{_evidence_text(evidence)}\n\nQUESTION: {question.strip()}"
            )
            formatted = self._apply_chat_template(
                self.processor, getattr(self.model, "config", None),
                f"{SYSTEM}\n\n{prompt_body}", num_images=1)
            text = self._generate(
                self.model, self.processor, formatted, [img_path],
                max_tokens=config.VLM_MAX_TOKENS, temperature=0.2, verbose=False)
        finally:
            if tmp:
                try: os.unlink(img_path)
                except OSError: pass
        text = _as_text(text)
        return {"answer": self._clean(text), "highlight": self._highlight(text)}

    def _image_path(self, scene):
        """MLX wants a file path. `scene` is our Scene (has .rgb uint8 HxWx3)."""
        from PIL import Image
        f = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        Image.fromarray(scene.rgb).save(f.name)
        return f.name, True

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
        """Drop the HIGHLIGHT tag line from the user-facing answer."""
        text = _HL_RE.sub("", text or "").strip()
        # tidy trailing separators / whitespace the tag left behind
        return re.sub(r"\s*\n\s*$", "", text).strip() or \
            "I couldn't produce a description for this image."


def _as_text(out) -> str:
    # mlx-vlm versions return either a str or an object with .text
    if isinstance(out, str):
        return out
    for attr in ("text", "response"):
        if hasattr(out, attr):
            return str(getattr(out, attr))
    return str(out)
