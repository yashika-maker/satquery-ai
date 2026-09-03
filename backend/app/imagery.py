"""Image loading + modality detection + spectral indices.

Handles three kinds of remote-sensing imagery gracefully:
  * optical      -> normal 3-band RGB
  * multispectral-> >3 bands (e.g. GeoTIFF with NIR); real NDVI/NDWI
  * sar          -> single-band radar (grayscale, speckle)

For plain RGB tiles we compute *pseudo* indices from the visible bands so the
demo still produces sensible vegetation / water / built-up masks. Where a true
NIR band exists we use the physically-correct formulas.
"""
from __future__ import annotations
import io
from dataclasses import dataclass
import numpy as np
from PIL import Image


@dataclass
class Scene:
    rgb: np.ndarray        # HxWx3 uint8, for display
    bands: np.ndarray      # HxWxB float32 in [0,1], all available bands
    modality: str          # 'optical' | 'multispectral' | 'sar'
    has_nir: bool
    false_color: bool = False   # false-colour infrared (vegetation shows red)

    @property
    def size(self):
        return self.rgb.shape[1], self.rgb.shape[0]  # (w, h)


def _open_any(source):
    """Open an image robustly. Tries PIL first, then imageio / tifffile as
    fallbacks (GeoTIFF, JP2, WebP, multi-band tiles). Raises a friendly
    ValueError if nothing can decode it."""
    if isinstance(source, Image.Image):
        return source
    raw = bytes(source) if isinstance(source, (bytes, bytearray)) else None

    def _pil():
        return Image.open(io.BytesIO(raw)) if raw is not None else Image.open(source)
    try:
        im = _pil()
        im.load()
        return im
    except Exception:
        pass
    # imageio handles many formats PIL misses
    try:
        import imageio.v3 as iio
        arr = iio.imread(io.BytesIO(raw)) if raw is not None else iio.imread(source)
        return Image.fromarray(_to_uint8(arr))
    except Exception:
        pass
    # tifffile for GeoTIFF / multi-band
    try:
        import tifffile
        arr = tifffile.imread(io.BytesIO(raw)) if raw is not None else tifffile.imread(source)
        return Image.fromarray(_to_uint8(arr))
    except Exception:
        pass
    raise ValueError(
        "Couldn't read that image. Please upload a PNG or JPG screenshot of the "
        "tile — GeoTIFF / JP2 satellite files may need converting first.")


def _to_uint8(arr):
    arr = np.asarray(arr)
    if arr.ndim == 2:
        arr = np.stack([arr, arr, arr], -1)
    if arr.shape[-1] > 3:
        arr = arr[..., :3]
    if arr.dtype != np.uint8:
        lo, hi = np.percentile(arr, 2), np.percentile(arr, 98)
        arr = np.clip((arr.astype(np.float32) - lo) / (hi - lo + 1e-6), 0, 1) * 255
        arr = arr.astype(np.uint8)
    return arr


def load_scene(source) -> Scene:
    """`source` may be a file path, bytes, or a PIL.Image."""
    img = _open_any(source)

    # Strip alpha first: RGBA/LA/palette PNGs (screenshots, Bhuvan/EO exports)
    # would otherwise look like a 4-band "multispectral" image and the alpha
    # channel would be mistaken for a near-infrared band.
    if img.mode in ("P", "PA"):
        img = img.convert("RGBA")
    if "A" in img.getbands():
        img = img.convert("L" if img.mode in ("LA", "La") else "RGB")

    # Auto-crop solid UI margins (white page borders, black bars) so only the
    # actual satellite imagery is analysed. Textured map content is kept; only
    # near-uniform edge rows/columns are trimmed.
    img = _autocrop_borders(img)

    raw_mode = img.mode
    # genuine multi-band TIFFs expose extra bands via getbands()
    n_bands = len(img.getbands())

    if raw_mode in ("L", "I", "I;16", "F") or n_bands == 1:
        modality = "sar"
        g = np.asarray(img.convert("F"), dtype=np.float32)
        g = _normalise(g)
        rgb = np.stack([g, g, g], axis=-1)
        rgb8 = (rgb * 255).astype(np.uint8)
        bands = g[..., None]
        return Scene(rgb8, bands, modality, has_nir=False)

    if n_bands > 3:
        modality = "multispectral"
        arr = np.asarray(img, dtype=np.float32)
        arr = _normalise(arr)
        # Assume band order R,G,B,NIR,... (common export order)
        rgb8 = (arr[..., :3] * 255).astype(np.uint8)
        return Scene(rgb8, arr, modality, has_nir=arr.shape[-1] >= 4)

    # default: optical RGB
    img = img.convert("RGB")
    rgb8 = np.asarray(img, dtype=np.uint8)
    bands = rgb8.astype(np.float32) / 255.0
    # Detect false-colour infrared (NIR->red): the frame is strongly red-
    # dominant, i.e. vegetation renders red rather than green.
    r, g, b = bands[..., 0], bands[..., 1], bands[..., 2]
    red_dom = float(((r > g) & (r > b)).mean())
    false_color = (r.mean() - g.mean() > 0.06) and red_dom > 0.4
    return Scene(rgb8, bands, "optical", has_nir=False, false_color=false_color)


def _autocrop_borders(img: Image.Image) -> Image.Image:
    """Trim near-uniform (solid-colour) margins around textured imagery."""
    g = np.asarray(img.convert("L"), dtype=np.float32)
    if g.ndim != 2 or min(g.shape) < 8:
        return img
    row_std = g.std(axis=1)
    col_std = g.std(axis=0)
    thr = 3.0  # a row/col is "border" if almost constant in brightness
    ys = np.where(row_std > thr)[0]
    xs = np.where(col_std > thr)[0]
    if ys.size == 0 or xs.size == 0:
        return img
    y0, y1 = int(ys[0]), int(ys[-1]) + 1
    x0, x1 = int(xs[0]), int(xs[-1]) + 1
    # only crop if the kept region is still most of the image (avoid nuking
    # legitimate dark water / bright sand that spans an edge)
    if (y1 - y0) >= 0.5 * g.shape[0] and (x1 - x0) >= 0.5 * g.shape[1]:
        if (y0, x0, y1, x1) != (0, 0, g.shape[0], g.shape[1]):
            return img.crop((x0, y0, x1, y1))
    return img


def _normalise(a: np.ndarray) -> np.ndarray:
    a = a.astype(np.float32)
    lo, hi = np.percentile(a, 2), np.percentile(a, 98)
    if hi - lo < 1e-6:
        hi = a.max() if a.max() > lo else lo + 1.0
    return np.clip((a - lo) / (hi - lo), 0, 1)


# ---- spectral indices --------------------------------------------------
def _rgb_float(scene: Scene):
    r = scene.bands[..., 0]
    g = scene.bands[..., 1]
    b = scene.bands[..., 2] if scene.bands.shape[-1] > 2 else scene.bands[..., 0]
    return r, g, b


def ndvi(scene: Scene) -> np.ndarray:
    """Vegetation index. True NDVI if NIR exists, else Excess-Green pseudo-NDVI."""
    r, g, b = _rgb_float(scene)
    if scene.has_nir:
        nir = scene.bands[..., 3]
        return (nir - r) / (nir + r + 1e-6)
    # pseudo: Excess Green normalised to ~[-1,1]
    exg = 2 * g - r - b
    return np.clip(exg, -1, 1)


def ndwi(scene: Scene) -> np.ndarray:
    """Water index. True NDWI (McFeeters) if NIR exists, else visible-band proxy."""
    r, g, b = _rgb_float(scene)
    if scene.has_nir:
        nir = scene.bands[..., 3]
        return (g - nir) / (g + nir + 1e-6)
    # proxy: water is comparatively blue/green and dark-red
    return (np.maximum(g, b) - r) / (np.maximum(g, b) + r + 1e-6)


def brightness(scene: Scene) -> np.ndarray:
    r, g, b = _rgb_float(scene)
    return (r + g + b) / 3.0


def saturation(scene: Scene) -> np.ndarray:
    r, g, b = _rgb_float(scene)
    mx = np.maximum(np.maximum(r, g), b)
    mn = np.minimum(np.minimum(r, g), b)
    return (mx - mn) / (mx + 1e-6)
