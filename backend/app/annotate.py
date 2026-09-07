"""Draw grounded overlays (masks / boxes) and encode to base64 PNG."""
from __future__ import annotations
import base64
import io
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw

COLORS = {
    "water": (56, 152, 236),
    "vegetation": (46, 158, 91),
    "builtup": (240, 90, 90),
    "change": (255, 196, 0),
    "default": (46, 117, 182),
}


def overlay_mask(rgb: np.ndarray, mask: np.ndarray, target="default", alpha=0.45,
                 dim_bg=True):
    """Highlight the masked region.

    dim_bg=True (default): a "spotlight" — everything OUTSIDE the mask is
    darkened while the masked region stays bright with a light tint and a crisp
    outline. This is visible on ANY base colour (e.g. highlighting water on an
    already-blue sea, where a plain blue tint would be invisible).

    dim_bg=False: a simple translucent tint (used for change overlays where the
    whole frame must stay visible).
    """
    base = rgb.astype(np.float32)
    color = np.array(COLORS.get(target, COLORS["default"]), dtype=np.float32)
    m = mask.astype(bool)
    if dim_bg and m.any():
        # Spotlight: dim everything outside the mask, and give the masked region
        # a STRONG colour fill so it is unmistakable even when it covers most of
        # the frame or sits on a same-coloured base (e.g. green vegetation shown
        # on red false-colour infrared, or water on an already-blue sea). A weak
        # tint there reads only as a confusing outline around the holes.
        out = base * 0.55                       # darken the whole frame
        out[m] = base[m] * 0.45 + color * 0.55  # restore + strong tint inside
        edge = m ^ ndimage.binary_erosion(m, iterations=1)
        out[edge] = color * 0.85 + base[edge] * 0.15   # crisp outline
    else:
        out = base.copy()
        out[m] = (1 - alpha) * base[m] + alpha * color
    return np.clip(out, 0, 255).astype(np.uint8)


def draw_boxes(rgb: np.ndarray, boxes, target="default", width=3):
    img = Image.fromarray(rgb.copy())
    d = ImageDraw.Draw(img)
    color = COLORS.get(target, COLORS["default"])
    for (x0, y0, x1, y1) in boxes:
        d.rectangle([x0, y0, x1, y1], outline=color, width=width)
    return np.asarray(img)


def to_base64_png(rgb: np.ndarray) -> str:
    img = Image.fromarray(rgb)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
