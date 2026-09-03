"""Orchestrator: question + image -> grounded natural-language answer + overlay."""
from __future__ import annotations
from PIL import Image
import numpy as np

from ..imagery import Scene, load_scene
from ..router import parse_intent
from .. import config
from . import vision_ops as ops
from .change import detect_change
from . import reasoning
from .vlm_engine import VLM
from ..annotate import overlay_mask, draw_boxes, to_base64_png

# our fine-tuned Qwen2-VL-2B (Apple MLX). Loads once; falls back to classic-CV
# automatically when unavailable (non-Mac box, or model not yet trained).
_VLM = VLM()

PRETTY = {"water": "water body", "vegetation": "vegetation",
          "builtup": "built-up area"}
PRETTY_PL = {"water": "water bodies", "vegetation": "vegetated areas",
             "builtup": "built-up areas"}


def _pct(x):  # fraction -> "12%"
    return f"{round(x * 100)}%"


# purely descriptive / classification questions don't call for a highlight —
# the image should show plain so the previous overlay is cleared automatically.
_DESCRIPTIVE = (
    "describe", "description", "what is in", "what's in", "what is this",
    "what type of area", "what kind of area", "what sort of area",
    "urban or rural", "rural or urban", "major feature", "features are visible",
    "what do you see", "what is visible", "what features", "overview",
    "summary", "summarise", "summarize", "dominant", "land cover", "land-cover",
    "land use", "land-use", "terrain", "mountain", "flat", "elevation", "hilly",
    "what kind of water", "what type of water", "what sort of water",
)


def _wants_highlight(question: str) -> bool:
    q = (question or "").lower()
    return not any(k in q for k in _DESCRIPTIVE)


def answer_query(source, question: str, clip=None) -> dict:
    """SatQuery-VL first (understands any phrasing); classic-CV as fallback.
    Either way the highlight overlay is drawn from the grounded CV masks."""
    scene = load_scene(source)

    # 1) our fine-tuned vision-language model
    if _VLM.available:
        try:
            ev = reasoning.evidence_summary(scene)
            r = _VLM.answer(scene, question, ev)
            target = r.get("highlight")
            if target in ("water", "vegetation", "builtup") and \
                    ev.get(target, {}).get("present"):
                rgb = overlay_mask(scene.rgb, ops.exclusive_masks(scene)[target], target)
            else:
                target = None
                rgb = scene.rgb
            return _pack("vlm", r["answer"], rgb, scene.modality,
                         {"engine": "satquery-vl", "coverage": ev["coverage"],
                          "target": target})
        except Exception as e:  # never hard-fail — drop to classic engine
            print(f"[vlm] inference error -> classic fallback: {e}")

    # 2) classic-CV reasoning engine (offline, deterministic)
    res = reasoning.answer_question(question, scene)
    target = res.get("target") if _wants_highlight(question) else None
    boxes = res.get("details", {}).get("boxes")
    if target in ("water", "vegetation", "builtup"):
        mask = ops.exclusive_masks(scene)[target]
        rgb = overlay_mask(scene.rgb, mask, target)
        if boxes:
            rgb = draw_boxes(rgb, boxes, target)
    else:
        rgb = scene.rgb
    return _pack(res.get("task", "reasoning"), res["answer"], rgb,
                 scene.modality, res.get("details", {}))


def _coverage_answer(scene, target, modality):
    cov = ops.coverage(scene)
    if target == "land":
        water = cov["water"]
        land = max(0.0, 1.0 - water)
        ans = (f"About {_pct(land)} of the image is land and {_pct(water)} is "
               f"water. (The water is highlighted below.)")
        rgb = overlay_mask(scene.rgb, ops.water_mask(scene), "water")
        return _pack("coverage", ans, rgb, modality,
                     {"land": land, "water": water})
    if target in ("water", "vegetation", "builtup"):
        cover_noun = {"water": "water", "vegetation": "vegetation",
                      "builtup": "built-up area"}[target]
        frac = cov[target]
        ans = f"About {_pct(frac)} of the image is {cover_noun}."
        rgb = overlay_mask(scene.rgb, ops.mask_for(scene, target), target)
        return _pack("coverage", ans, rgb, modality,
                     {"target": target, "coverage": frac})
    # no specific target -> full breakdown (mutually exclusive, sums <=100%)
    excl = ops.exclusive_coverage(scene)
    parts = [f"{PRETTY_PL[k]} {_pct(v)}"
             for k, v in sorted(excl.items(), key=lambda kv: -kv[1])]
    ans = ("Approximate land-cover breakdown — " + ", ".join(parts) +
           f". (Imagery type: {modality}.)")
    dom = max(excl, key=excl.get)
    rgb = overlay_mask(scene.rgb, ops.mask_for(scene, dom), dom)
    return _pack("coverage", ans, rgb, modality, {"coverage": cov})


def compare_images(source_a, source_b, question: str) -> dict:
    a = load_scene(source_a)
    b = load_scene(source_b)
    res = detect_change(a, b)
    rgb = overlay_mask(res["b_rgb"], res["mask"], "change", dim_bg=False)
    rgb = draw_boxes(rgb, res["boxes"], "change")
    if res["changed_pct"] < 1.5:
        ans = "Very little has changed between the two images (<2% of the area)."
    else:
        ans = (f"About {res['changed_pct']:.0f}% of the area changed, across "
               f"{res['n_regions']} region(s). The highlighted zones on the AFTER "
               f"image show where the surface differs most — typical of new "
               f"built-up areas, cleared land, or water-level change.")
    return _pack("change", ans, rgb, b.modality,
                 {"changed_pct": res["changed_pct"], "n_regions": res["n_regions"]})


def _pack(task, answer, rgb, modality, details):
    return {
        "task": task,
        "answer": answer,
        "annotated_image": to_base64_png(rgb),
        "modality": modality,
        "details": details,
    }
