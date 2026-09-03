"""Bi-temporal change detection (the 'what changed between these two?' task)."""
from __future__ import annotations
import numpy as np
from scipy import ndimage
from PIL import Image

from ..imagery import Scene, load_scene, brightness
from .vision_ops import _clean


def _otsu(x: np.ndarray) -> float:
    """Otsu threshold on a flattened array in [0,1]."""
    hist, edges = np.histogram(x, bins=64, range=(0, 1))
    hist = hist.astype(float)
    total = hist.sum()
    if total == 0:
        return 0.5
    p = hist / total
    omega = np.cumsum(p)
    mu = np.cumsum(p * ((edges[:-1] + edges[1:]) / 2))
    mu_t = mu[-1]
    denom = omega * (1 - omega)
    denom[denom == 0] = 1e-9
    sigma_b = (mu_t * omega - mu) ** 2 / denom
    idx = int(np.nanargmax(sigma_b))
    return float((edges[idx] + edges[idx + 1]) / 2)


def detect_change(scene_a: Scene, scene_b: Scene):
    """Return dict with change mask, changed-area %, and component boxes."""
    h, w = scene_a.rgb.shape[:2]
    # align B onto A's grid
    b_img = Image.fromarray(scene_b.rgb).resize((w, h))
    b_rgb = np.asarray(b_img, dtype=np.uint8)
    a = brightness(scene_a)
    b = b_rgb.astype(np.float32).mean(-1) / 255.0

    diff = np.abs(a - b)
    diff = ndimage.gaussian_filter(diff, sigma=1.0)
    diff = (diff - diff.min()) / (diff.max() - diff.min() + 1e-6)

    thr = max(_otsu(diff), 0.2)
    mask = diff > thr
    mask = _clean(mask, 0.002)

    labels, n = ndimage.label(mask)
    boxes = []
    for i in range(1, n + 1):
        ys, xs = np.where(labels == i)
        if xs.size < 0.002 * mask.size:
            continue
        boxes.append([int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())])

    return {
        "mask": mask,
        "b_rgb": b_rgb,          # AFTER image resized to A's grid (for overlay)
        "changed_pct": float(mask.mean() * 100.0),
        "n_regions": len(boxes),
        "boxes": boxes,
    }
