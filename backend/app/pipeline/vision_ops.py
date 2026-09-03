"""Classic computer-vision operators that produce *grounded* masks.

These run on any CPU with only numpy + scipy — no model, no download — so the
demo works fully offline out of the box. They implement the visual grounding
for the core RSVQA task families:

  * presence  (is there water / a building ?)
  * counting  (how many water bodies ?)
  * highlight (segment water / vegetation / built-up)
"""
from __future__ import annotations
import numpy as np
from scipy import ndimage

from ..imagery import Scene, ndvi, ndwi, brightness, saturation
from .. import config


def _clean(mask: np.ndarray, min_frac: float) -> np.ndarray:
    """Morphological open + remove tiny blobs."""
    mask = ndimage.binary_opening(mask, iterations=1)
    mask = ndimage.binary_closing(mask, iterations=1)
    labels, n = ndimage.label(mask)
    if n == 0:
        return mask
    min_area = int(min_frac * mask.size)
    out = np.zeros_like(mask)
    for i in range(1, n + 1):
        blob = labels == i
        if blob.sum() >= min_area:
            out |= blob
    return out


def water_mask(scene: Scene) -> np.ndarray:
    w = ndwi(scene)
    v = ndvi(scene)                     # Excess-Green (vegetation) proxy
    bright = brightness(scene)
    sat = saturation(scene)
    r = scene.bands[..., 0]
    g = scene.bands[..., 1]
    b = scene.bands[..., 2] if scene.bands.shape[-1] > 2 else r
    # KEY: green vegetation also has green>red, so a bare NDWI proxy paints land
    # as water. Water is distinguished by being BLUE-leaning (blue >= green) and
    # NOT green-excess (low ExG). Two ways to be water:
    not_veg = v < 0.12
    blueish = b >= g - 0.04            # water: blue>=green; vegetation: green>>blue
    clear = (w > 0.14) & blueish & not_veg           # bright/turbid open water
    dark = (bright < 0.32) & (sat < 0.40) & not_veg  # dark, smooth deep water
    mask = clear | dark
    return _clean(mask, config.WATER_MIN_AREA_FRAC)


def vegetation_mask(scene: Scene) -> np.ndarray:
    w = ndwi(scene)
    if getattr(scene, "false_color", False):
        # false-colour infrared: vegetation is red (high red over green & blue)
        r = scene.bands[..., 0]
        g = scene.bands[..., 1]
        b = scene.bands[..., 2]
        mask = (r > g + 0.05) & (r > b + 0.05) & (w < 0.14)
    else:
        v = ndvi(scene)      # Excess-Green proxy (or true NDVI if NIR present)
        # vegetation: green-excess AND NOT water-like. The water exclusion stops
        # a green algal bloom (high NDWI) being read as vegetation.
        mask = (v > 0.06) & (w < 0.14)
    return _clean(mask, 0.003)


def _texture(scene: Scene) -> np.ndarray:
    """Local brightness standard deviation — high over built-up (rooftops,
    streets, edges), low over smooth water and bare land."""
    b = brightness(scene)
    m = ndimage.uniform_filter(b, size=7)
    sq = ndimage.uniform_filter(b * b, size=7)
    return np.sqrt(np.maximum(sq - m * m, 0.0))


def builtup_mask(scene: Scene) -> np.ndarray:
    bright = brightness(scene)
    sat = saturation(scene)
    grey = (bright > 0.42) & (sat < 0.30)
    tex = _texture(scene)
    # built-up = high-texture developed surfaces (rooftops/streets of any
    # colour) OR grey concrete, that are neither water nor vegetation. The
    # texture cue stops dense cities with coloured roofs being under-counted.
    mask = (ndwi(scene) < 0.05) & (ndvi(scene) < 0.15) & ((tex > 0.05) | grey)
    return _clean(mask, config.BUILTUP_MIN_AREA_FRAC)


MASK_FUNCS = {
    "water": water_mask,
    "vegetation": vegetation_mask,
    "builtup": builtup_mask,
}


def mask_for(scene: Scene, target: str) -> np.ndarray:
    fn = MASK_FUNCS.get(target)
    return fn(scene) if fn else np.zeros(scene.rgb.shape[:2], dtype=bool)


def components(mask: np.ndarray, min_frac: float):
    """Return (count, list_of_boxes[x0,y0,x1,y1], list_of_centroids)."""
    labels, n = ndimage.label(mask)
    boxes, cents = [], []
    min_area = int(min_frac * mask.size)
    for i in range(1, n + 1):
        ys, xs = np.where(labels == i)
        if xs.size < min_area:
            continue
        boxes.append([int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())])
        cents.append([int(xs.mean()), int(ys.mean())])
    return len(boxes), boxes, cents


def coverage(scene: Scene):
    """Raw fraction covered by each land class (classes may overlap)."""
    return {
        "water": float(water_mask(scene).mean()),
        "vegetation": float(vegetation_mask(scene).mean()),
        "builtup": float(builtup_mask(scene).mean()),
    }


def exclusive_masks(scene: Scene):
    """Mutually-exclusive boolean masks (each pixel to one class, priority
    water > vegetation > built-up). Used for BOTH the coverage numbers and the
    highlight overlay, so what the answer says matches what is painted."""
    w = water_mask(scene)
    v = vegetation_mask(scene) & ~w
    bu = builtup_mask(scene) & ~w & ~v
    return {"water": w, "vegetation": v, "builtup": bu}


def exclusive_coverage(scene: Scene):
    """Mutually-exclusive land-cover split so a breakdown sums to <=100%."""
    m = exclusive_masks(scene)
    return {k: float(v.mean()) for k, v in m.items()}


def count_regions(scene: Scene, target: str):
    """Count distinct regions of `target`, merging fragments first so a single
    river split by bridges/roads counts as one water body, not many."""
    m = mask_for(scene, target)
    m = ndimage.binary_closing(m, structure=np.ones((7, 7)), iterations=2)
    m = ndimage.binary_fill_holes(m)
    return components(m, 0.01)
