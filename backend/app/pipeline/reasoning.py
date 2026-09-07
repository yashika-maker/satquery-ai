"""Spatial + relational reasoning over the land-cover masks.

Turns the water / vegetation / built-up masks into a structured "scene report"
(coverage, where each class sits, density, water type, adjacency, dominance)
and answers a wide range of plain-English questions — presence, counting,
coverage, location, density, land-use, spatial relations ("what is north of the
water body", "which side has the densest vegetation", "is the settlement near
the water") — with a rich descriptive fallback for anything unmatched.
"""
from __future__ import annotations
import numpy as np
from scipy import ndimage

from ..imagery import Scene, load_scene, brightness
from . import vision_ops as ops

PRETTY = {"water": "water", "vegetation": "vegetation", "builtup": "built-up area",
          "bare": "bare / open ground"}
PL = {"water": "water bodies", "vegetation": "vegetated areas",
      "builtup": "built-up areas", "bare": "bare ground"}
COLOR_TARGET = {"water": "water", "vegetation": "vegetation", "builtup": "builtup",
                "bare": "default"}


def _pct(x):
    return f"{round(x * 100)}%"


def _region_name(x, y):
    ns = "north" if y < 0.40 else "south" if y > 0.60 else ""
    ew = "west" if x < 0.40 else "east" if x > 0.60 else ""
    if ns and ew:
        return f"{ns}-{ew}"
    return ns or ew or "centre"


def _centroid(mask):
    ys, xs = np.where(mask)
    if xs.size == 0:
        return None
    return (float(xs.mean()) / mask.shape[1], float(ys.mean()) / mask.shape[0])


def _largest_frac(mask):
    """Fraction of the image covered by the single largest connected blob."""
    lbl, n = ndimage.label(mask)
    if n == 0:
        return 0.0
    sizes = ndimage.sum(np.ones_like(lbl), lbl, range(1, n + 1))
    return float(sizes.max()) / mask.size


def _linear_score(scene: Scene) -> float:
    """Rough fraction of the image occupied by long, thin, straight edge
    structures — the shape a road / highway / runway takes. Conservative: only
    components that are strongly elongated AND sparse in their bounding box
    (i.e. a line, not a blob or a field boundary patch) count."""
    b = brightness(scene)
    gx = ndimage.sobel(b, axis=1)
    gy = ndimage.sobel(b, axis=0)
    grad = np.hypot(gx, gy)
    edges = grad > (grad.mean() + 1.5 * grad.std())
    edges = ndimage.binary_closing(edges, iterations=1)
    lbl, n = ndimage.label(edges)
    if n == 0:
        return 0.0
    total = 0
    min_len = 0.10 * max(b.shape)          # a road spans a fair part of the tile
    for i in range(1, n + 1):
        ys, xs = np.where(lbl == i)
        if xs.size < 0.001 * b.size:
            continue
        h = ys.max() - ys.min() + 1
        w = xs.max() - xs.min() + 1
        elong = max(h, w) / (min(h, w) + 1)
        fill = xs.size / (h * w)
        if max(h, w) >= min_len and elong > 5 and fill < 0.25:
            total += xs.size
    return total / b.size


def _top_cell(mask):
    H, W = mask.shape
    names = [["north-west", "north", "north-east"],
             ["west", "centre", "east"],
             ["south-west", "south", "south-east"]]
    best, bestv = "centre", -1.0
    for i in range(3):
        for j in range(3):
            cell = mask[i * H // 3:(i + 1) * H // 3, j * W // 3:(j + 1) * W // 3]
            v = float(cell.mean())
            if v > bestv:
                bestv, best = v, names[i][j]
    return best


def _side(mask, axis):
    H, W = mask.shape
    if axis == "x":
        return "west" if mask[:, :W // 2].sum() > mask[:, W // 2:].sum() else "east"
    return "north" if mask[:H // 2].sum() > mask[H // 2:].sum() else "south"


def _density(frac):
    return "sparse" if frac < 0.12 else "moderate" if frac < 0.35 else "dense"


def _water_type(wmask):
    if wmask.mean() < 0.02:
        return None
    if wmask.mean() > 0.80:
        return "open water"
    lbl, n = ndimage.label(wmask)
    if n == 0:
        return None
    sizes = ndimage.sum(np.ones_like(lbl), lbl, range(1, n + 1))
    comp = lbl == (1 + int(np.argmax(sizes)))
    ys, xs = np.where(comp)
    H, W = wmask.shape
    h, w = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
    aspect = max(h, w) / max(1, min(h, w))
    fill = comp.sum() / (h * w)
    edges = sum([ys.min() <= 1, ys.max() >= H - 2, xs.min() <= 1, xs.max() >= W - 2])
    if aspect > 2.2 and fill < 0.55:
        return "river"
    if edges >= 2 and fill < 0.6:
        return "river or channel"
    if edges >= 1 and comp.mean() > 0.15 and fill > 0.55:
        return "coastline / sea"
    return "lake / reservoir"


def _shape_regularity(mask):
    """Compactness (4*pi*area/perimeter^2) of the largest blob: ~1 = round/
    regular, low = elongated/jagged/irregular."""
    lbl, n = ndimage.label(mask)
    if n == 0:
        return None
    sizes = ndimage.sum(np.ones_like(lbl), lbl, range(1, n + 1))
    comp = lbl == (1 + int(np.argmax(sizes)))
    area = float(comp.sum())
    if area < 1:
        return None
    per = float((comp ^ ndimage.binary_erosion(comp)).sum())
    return 1.0 if per < 1 else 4 * np.pi * area / (per * per)


def _touches_edge(mask):
    ys, xs = np.where(mask)
    if xs.size == 0:
        return False
    H, W = mask.shape
    return bool(xs.min() <= 1 or xs.max() >= W - 2 or ys.min() <= 1 or ys.max() >= H - 2)


def _adjacent_frac(a, b, it=5):
    """Fraction of a's border that touches b."""
    border = ndimage.binary_dilation(a, iterations=it) & ~a
    if border.sum() == 0:
        return 0.0
    return float((border & b).sum()) / float(border.sum())


def scene_report(scene: Scene) -> dict:
    w = ops.water_mask(scene)
    v = ops.vegetation_mask(scene) & ~w
    bu = ops.builtup_mask(scene) & ~w & ~v
    bare = ~(w | v | bu)
    masks = {"water": w, "vegetation": v, "builtup": bu, "bare": bare}
    cls = {}
    for k, m in masks.items():
        frac = float(m.mean())
        present = frac > 0.02
        # A water body is a COHERENT thing, not a scatter of specks. Only call
        # water "present" when its largest connected blob is itself substantial
        # — this stops a few stray dark/blue pixels (shadows, soil, plume edges)
        # summing to ~3% and being announced as "a lake / reservoir".
        if k == "water" and present and _largest_frac(m) < 0.012:
            present = False
        cls[k] = {"frac": frac, "present": present, "centroid": _centroid(m),
                  "region": _top_cell(m) if present else None,
                  "density": _density(frac)}
    dom = max(("water", "vegetation", "builtup", "bare"), key=lambda k: cls[k]["frac"])
    # texture -> surface variability (a weak proxy, never claimed as elevation)
    tex = ops._texture(scene).mean()
    rep = {
        "masks": masks, "cls": cls, "dominant": dom,
        "water_type": _water_type(w),
        "veg_around_water": _adjacent_frac(w, v),
        "builtup_around_water": _adjacent_frac(w, bu),
        "settlement_near_water": bool((ndimage.binary_dilation(bu, iterations=8) & w).sum()
                                      > 0.01 * w.size) if cls["water"]["present"] and cls["builtup"]["present"] else False,
        "texture": float(tex),
        "modality": scene.modality,
    }
    # urban vs rural
    bf, vf = cls["builtup"]["frac"], cls["vegetation"]["frac"]
    if bf >= 0.25 and bf >= vf:
        rep["setting"] = "predominantly urban / built-up"
    elif vf >= 0.25 and vf > bf:
        rep["setting"] = "predominantly rural / vegetated"
    elif cls["water"]["frac"] > 0.5:
        rep["setting"] = "predominantly water"
    else:
        rep["setting"] = "a mix of built-up, vegetation and open land"
    return rep


# ---- question answering ------------------------------------------------
CLASS_WORDS = {
    "water": ["water", "lake", "river", "pond", "sea", "ocean", "reservoir", "coast", "wetland"],
    "vegetation": ["vegetation", "forest", "forested", "tree", "green", "crop", "agricultur", "field", "farm", "plantation"],
    "builtup": ["building", "buildings", "built", "urban", "settlement", "city", "town", "house", "road", "roads", "residential", "industrial", "infrastructure"],
}


WATER_WORDS = ("water", "lake", "river", "sea", "ocean", "pond", "reservoir",
               "coast", "coastline", "lagoon", "wetland", "bay", "estuary")


def _classes_in(q):
    found = []
    for c, ws in CLASS_WORDS.items():
        pos = min([q.find(w) for w in ws if w in q], default=-1)
        if pos >= 0:
            found.append((pos, c))
    found.sort()
    return [c for _, c in found]


def _present_line(rep, c):
    info = rep["cls"][c]
    if info["present"]:
        return (f"Yes — {PL[c]} are visible, covering about {_pct(info['frac'])} "
                f"of the image, concentrated in the {info['region']}.")
    return f"No — I don't detect significant {PRETTY[c]} in this image."


def evidence_summary(scene: Scene) -> dict:
    """JSON-safe grounding facts handed to SatQuery-VL (no numpy)."""
    rep = scene_report(scene)
    cls = rep["cls"]

    def c(k):
        i = cls[k]
        return {"present": bool(i["present"]), "frac": round(float(i["frac"]), 4),
                "region": i["region"]}

    return {
        "coverage": {k: round(float(cls[k]["frac"]), 4)
                     for k in ("water", "vegetation", "builtup")},
        "water": c("water"), "vegetation": c("vegetation"), "builtup": c("builtup"),
        "dominant": rep["dominant"],
        "water_type": rep["water_type"] if cls["water"]["present"] else None,
        "setting": rep.get("setting"),
        "adjacency": {"builtup": round(float(rep["builtup_around_water"]), 4),
                      "vegetation": round(float(rep["veg_around_water"]), 4)},
    }


def answer_question(question: str, scene: Scene) -> dict:
    q = (question or "").lower().strip()
    rep = scene_report(scene)
    cls = rep["cls"]
    classes = _classes_in(q)
    primary = classes[0] if classes else None

    def out(answer, target=None, task="reasoning", details=None):
        return {"task": task, "answer": answer, "target": target,
                "details": details or {}}

    # --- greeting / chit-chat / "what can you do" / off-topic ---------------
    # These aren't questions about the image, so answering with a scene report
    # is a non-sequitur. Respond conversationally and point the user at what the
    # tool actually does, grounded with a one-line read of the current tile.
    words = q.replace("?", " ").replace("!", " ").replace(",", " ").replace(".", " ").split()
    first = words[0] if words else ""
    GREET = {"hi", "hello", "hey", "yo", "sup", "hiya", "howdy", "hola", "namaste"}
    greeting = first in GREET or any(p in q for p in (
        "what's up", "whats up", "how are you", "how's it going", "hows it going",
        "good morning", "good afternoon", "good evening"))
    meta = any(p in q for p in (
        "what can you do", "what can u do", "who are you", "what are you",
        "how does this work", "what is this", "what do you do", "your capabilities",
        "what can i ask", "help me", "how do i use"))
    thanks = any(p in q for p in ("thank you", "thanks", "thankyou", "thx"))
    if thanks and len(words) <= 4:
        return out("You're welcome! Ask me anything about this tile — water, "
                   "vegetation, built-up areas, counts, or 'describe this scene'.",
                   target=None)
    if greeting or meta:
        d = rep["dominant"]
        return out(
            "Hi — I'm SatQuery. I read the satellite tile you've uploaded and "
            "answer questions about it. Try: “describe this scene”, "
            "“highlight the water”, “how much vegetation is there”, "
            "or “how many water bodies”. For the tile open now, it looks "
            f"{rep['setting']} (mostly {PRETTY[d]}).",
            target=None)

    # --- change on a single image -> needs Compare
    if any(k in q for k in ["deforestation", "changed", "what changed", "change detection",
                            "vegetation loss", "before and after"]):
        return out("This needs two dates — use Compare mode and upload the BEFORE "
                   "and AFTER images, and I'll segment and describe the change.",
                   task="change")

    # --- terrain / elevation (honest: not derivable from one optical tile)
    if "mountain" in q or "flat" in q or "elevation" in q or "terrain" in q or "hilly" in q:
        rough = "varied / textured" if rep["texture"] > 0.09 else "relatively uniform"
        return out(f"Elevation can't be measured from a single optical image, so I "
                   f"can't confirm flat vs mountainous. The surface texture looks "
                   f"{rough}. (Use a DEM/elevation layer for true relief.)")

    # --- roads / highways / railways (honest: a single optical tile cannot say
    # whether a road is a *national* highway vs a local road — that needs a road
    # network / label layer. So report what CAN be seen and say so plainly,
    # instead of falling through to an unrelated vegetation answer.)
    if any(k in q for k in ["highway", "road", "street", "motorway", "expressway",
                            "freeway", "railway", "railroad", "rail line"]):
        bf = cls["builtup"]["frac"]
        lin = _linear_score(scene)
        if bf > 0.12 or lin > 0.015:
            return out(
                f"The scene contains developed land and linear road-like features "
                f"(built-up ~{_pct(bf)} of the image), so roads are present. But I "
                f"can't tell whether any is a national highway specifically — road "
                f"class (national vs state vs local) can't be read from a single "
                f"optical tile; that needs a road-network layer such as "
                f"OpenStreetMap. I can highlight the built-up network if useful.",
                target="builtup")
        return out(
            f"No clear major road or highway stands out — the scene is "
            f"{rep['setting']} with little developed land (built-up ~{_pct(bf)}). "
            f"Any roads present would be minor rural tracks, and road type can't be "
            f"classified from a single optical image.",
            target=None)

    # --- dominant land cover / what dominates / land use
    if ("dominant" in q or "dominate" in q or "land-cover" in q or "land cover" in q
            or "land use" in q or "land-use" in q) and "urban or rural" not in q:
        d = rep["dominant"]
        parts = ", ".join(f"{PL[k]} {_pct(cls[k]['frac'])}" for k in
                          sorted(cls, key=lambda k: -cls[k]["frac"]) if cls[k]["frac"] > 0.03)
        return out(f"The dominant land cover is {PRETTY[d]} (~{_pct(cls[d]['frac'])}). "
                   f"Breakdown — {parts}.", target=COLOR_TARGET[d])

    # --- urban or rural
    if "urban or rural" in q or "rural or urban" in q or ("urban" in q and "rural" in q):
        return out(f"The area is {rep['setting']} — built-up ~{_pct(cls['builtup']['frac'])} "
                   f"vs vegetation ~{_pct(cls['vegetation']['frac'])}.",
                   target="builtup" if "urban" in rep["setting"] else "vegetation")

    # --- urban vs vegetated comparison ("is the area more urban or vegetated /
    # greener / built-up vs forest") — NOT about the water's edge (no water word)
    if (("urban" in q or "built" in q or "developed" in q or "city" in q
            or "settlement" in q or "concrete" in q)
            and any(k in q for k in ["vegetat", "green", "forest", "rural", "tree", "natural"])
            and not any(wk in q for wk in WATER_WORDS)):
        bf, vf = cls["builtup"]["frac"], cls["vegetation"]["frac"]
        if bf >= vf:
            return out(f"The area is more urban than vegetated — built-up ~{_pct(bf)} "
                       f"vs vegetation ~{_pct(vf)}.", target="builtup")
        return out(f"The area is more vegetated than urban — vegetation ~{_pct(vf)} "
                   f"vs built-up ~{_pct(bf)}.", target="vegetation")

    # --- major features / what is visible / what do you see
    if ("major" in q and "feature" in q) or "features are visible" in q or \
       "what do you see" in q or "what is visible" in q or "what features" in q:
        present = [k for k in ("water", "vegetation", "builtup") if cls[k]["present"]]
        bits = []
        if "water" in present:
            wt = rep["water_type"] or "a water body"
            bits.append(f"a {wt} in the {cls['water']['region']}")
        if "vegetation" in present:
            bits.append(f"{_density(cls['vegetation']['frac'])} vegetation in the {cls['vegetation']['region']}")
        if "builtup" in present:
            bits.append(f"built-up area in the {cls['builtup']['region']}")
        if not bits:
            bits = ["mostly bare or open ground"]
        return out("Visible features: " + "; ".join(bits) + f". Overall this is {rep['setting']}.",
                   target=COLOR_TARGET[rep["dominant"]])

    # --- spatial relation: what is <direction> of the <feature>
    DIRS = {"north": ("y", 0), "above": ("y", 0), "south": ("y", 1), "below": ("y", 1),
            "east": ("x", 1), "right": ("x", 1), "west": ("x", 0), "left": ("x", 0)}
    if " of the" in q or " of " in q:
        for dword, (axis, hi) in DIRS.items():
            if dword in q and classes:
                ref = classes[-1]  # the feature referenced ("north of the WATER")
                rc = cls[ref]["centroid"]
                if rc is None:
                    continue
                masks = rep["masks"]
                H, W = masks["water"].shape
                if axis == "y":
                    cut = int(rc[1] * H)
                    sl = (slice(0, cut), slice(None)) if hi == 0 else (slice(cut, H), slice(None))
                else:
                    cut = int(rc[0] * W)
                    sl = (slice(None), slice(cut, W)) if hi == 1 else (slice(None), slice(0, cut))
                fr = {k: float(masks[k][sl].mean()) for k in ("water", "vegetation", "builtup", "bare")}
                # "what lies <dir> of the water" wants what is BEYOND the water,
                # not the water itself — so report the strongest NON-reference
                # cover. Only say "still water" when that side really is open water.
                non_ref = {k: v for k, v in fr.items() if k != ref}
                best_non = max(non_ref, key=non_ref.get)
                if fr.get(ref, 0.0) > 0.5 and non_ref[best_non] < 0.10:
                    return out(f"The {PRETTY[ref]} continues to the {dword} — that side is "
                               f"still mostly open {PRETTY[ref]}.", target=COLOR_TARGET[ref])
                label = ("open land (bare or sparsely vegetated ground)"
                         if best_non == "bare" else PRETTY[best_non])
                return out(f"To the {dword} of the {PRETTY[ref]} lies mostly {label} "
                           f"(~{_pct(non_ref[best_non])} of that area).",
                           target=COLOR_TARGET[best_non])

    # --- east/west or side comparisons for two features
    if ("east or west" in q or "west or east" in q or "left or right" in q) and classes:
        a = classes[0]
        ref = classes[1] if len(classes) > 1 else ("water" if a != "water" else "builtup")
        ca, cr = cls[a]["centroid"], cls[ref]["centroid"]
        if ca and cr:
            rel = "east" if ca[0] > cr[0] else "west"
            return out(f"The {PRETTY[a]} lies to the {rel} of the {PRETTY[ref]}.",
                       target=COLOR_TARGET[a])

    # --- which side / which part has the most X (not a relational 'near' query)
    if (("which side" in q or "which part" in q or "where is" in q or "where's" in q
            or "concentrated" in q or "highest" in q or "densest" in q or "location" in q
            or "located" in q)
            and not any(k in q for k in ["near", "around", "surround", "adjacent",
                                         "between", "along", "border", "next to"])):
        c = primary or rep["dominant"]
        info = cls[c]
        if not info["present"]:
            return out(f"There isn't significant {PRETTY[c]} in this image to locate.",
                       target=None)
        return out(f"The highest concentration of {PRETTY[c]} is in the "
                   f"{info['region']} of the image (about {_pct(info['frac'])} overall).",
                   target=COLOR_TARGET[c])

    # --- density: dense / moderate / sparse
    if "dense" in q or "sparse" in q or "moderate" in q or "how much vegetation" in q:
        c = primary or "vegetation"
        info = cls[c]
        return out(f"The {PRETTY[c]} looks {info['density']} — about {_pct(info['frac'])} "
                   f"of the image, concentrated in the {info['region'] or 'centre'}.",
                   target=COLOR_TARGET[c])

    # --- water type
    if ("type" in q or "kind" in q) and any(k in q for k in [
            "water", "lake", "river", "reservoir", "coastline", "sea",
            "channel", "wetland", "feature"]):
        wt = rep["water_type"]
        if wt:
            art = "" if wt.split()[0] in ("open",) else \
                  ("an " if wt[0].lower() in "aeiou" else "a ")
            return out(f"The water feature looks like {art}{wt}, in the "
                       f"{cls['water']['region']} (~{_pct(cls['water']['frac'])} of the image).",
                       target="water")
        return out("I don't detect a clear water body in this image.", target=None)

    # --- water shape: irregular vs regular
    if "shape" in q or "irregular" in q or ("regular" in q and "water" in q):
        if not cls["water"]["present"]:
            return out("There isn't a clear water body in this image to describe.", target=None)
        reg = _shape_regularity(rep["masks"]["water"])
        wt = rep["water_type"]
        if wt in ("river", "river or channel", "coastline / sea") or (reg is not None and reg < 0.045):
            return out(f"The water body has an irregular shape — an elongated / branching "
                       f"outline, typical of a {wt or 'river or natural water body'}.", target="water")
        return out("The water body has a fairly regular, compact shape — a rounded outline "
                   "like a lake or reservoir.", target="water")

    # --- narrow channels / connected to a larger system
    if ("connected" in q or "narrow" in q or ("larger" in q and "system" in q)) and cls["water"]["present"]:
        if "narrow" in q or "channel" in q:
            is_ch = rep["water_type"] in ("river", "river or channel")
            return out(("Yes — narrow, elongated water channels are visible." if is_ch
                        else "No obvious narrow channels — the water reads as an open body."),
                       target="water")
        touches = _touches_edge(rep["masks"]["water"])
        return out(("Yes — the water reaches the edge of the frame, so it likely connects to a "
                    "larger river or coastal system beyond the image." if touches
                    else "The water body appears self-contained within the frame."), target="water")

    # --- adjacency / surrounding / around / between / follow river
    if any(k in q for k in ["around", "surround", "surrounding", "adjacent", "next to",
                            "along", "border", "boundary", "near", "beside", "between"]):
        # only treat proximity as "relative to the water" when the water is
        # actually named — otherwise "fields near the settlement" wrongly got
        # answered as settlement-near-water.
        if any(wk in q for wk in WATER_WORDS) and rep["cls"]["water"]["present"]:
            vf, bf = rep["veg_around_water"], rep["builtup_around_water"]
            has_veg = any(k in q for k in ["vegetation", "forest", "green", "tree"])
            has_urb = any(k in q for k in ["urban", "building", "built", "settlement", "city"])
            if has_veg and not has_urb:
                yes = vf > 0.30
                return out((f"Yes — vegetation lines much of the water body "
                            f"(~{_pct(vf)} of its edge)." if yes
                            else f"Not really — only ~{_pct(vf)} of the water's edge is vegetation."),
                           target="vegetation")
            if has_urb and not has_veg:
                return out((f"Yes — built-up land sits next to the water (~{_pct(bf)} of its edge)."
                            if rep["settlement_near_water"] else
                            f"The settlement is not immediately on the water (~{_pct(bf)} of the edge is built-up)."),
                           target="builtup")
            around, tgt = ("built-up land", "builtup") if bf >= vf else ("vegetation", "vegetation")
            return out(f"The water body is bordered mostly by {around} "
                       f"(built-up ~{_pct(bf)}, vegetation ~{_pct(vf)} of its edge).",
                       target=tgt)

    # --- river through settlement
    if "pass through" in q or "run through" in q or ("river" in q and "settlement" in q):
        near = rep["settlement_near_water"] and rep["builtup_around_water"] > 0.35
        return out(("Yes — the water runs through the built-up area, with the city "
                    "on both sides." if near
                    else "The water doesn't clearly run through the settlement."),
                   target="water")

    # --- vegetation vs bare land
    if "more area than bare" in q or ("vegetation" in q and "bare" in q):
        vf, bf = cls["vegetation"]["frac"], cls["bare"]["frac"]
        return out((f"Vegetation (~{_pct(vf)}) covers {'more' if vf > bf else 'less'} area "
                    f"than bare ground (~{_pct(bf)})."), target="vegetation")

    # --- continuous vs fragmented
    if "fragment" in q or "continuous" in q or "patches" in q:
        c = primary or "vegetation"
        _, n = ndimage.label(ops.mask_for(scene, c) if c in ("water", "vegetation", "builtup")
                             else rep["masks"][c])
        label = "fragmented into many patches" if n > 12 else "fairly continuous"
        return out(f"The {PRETTY[c]} is {label} (about {_pct(cls[c]['frac'])} of the image).",
                   target=COLOR_TARGET[c])

    # --- agriculture / cultivated fields
    if "agricultur" in q or "farm" in q or "crop" in q:
        vf = cls["vegetation"]["frac"]
        if cls["vegetation"]["present"]:
            loc = cls["vegetation"]["region"] or "the scene"
            return out(f"There is vegetation covering about {_pct(vf)} of the image, mostly "
                       f"in the {loc}, some of which may be cultivated fields. From optical "
                       f"imagery, cultivated land and natural vegetation can look similar.",
                       target="vegetation")
        return out("I don't see significant vegetation or cultivated fields in this image.",
                   target=None)

    # --- counting
    if any(k in q for k in ["how many", "number of", "count"]):
        c = primary or "water"
        n, boxes, _ = ops.count_regions(scene, c) if c in ("water", "vegetation", "builtup") else (0, [], [])
        frac = cls[c]["frac"]
        if c == "builtup":
            return out(f"The built-up area covers about {_pct(frac)} of the image, in "
                       f"{n} connected cluster{'s' if n != 1 else ''}.", target="builtup",
                       details={"count": n, "boxes": boxes})
        word = PRETTY[c] if n == 1 else PL[c]
        return out(f"I found {n} distinct {word}, covering about {_pct(frac)} of the image.",
                   target=COLOR_TARGET[c], details={"count": n, "boxes": boxes})

    # --- coverage: how much / what percentage / does it occupy large portion
    if any(k in q for k in ["how much", "percent", "percentage", "fraction", "portion",
                            "coverage", "occupy", "cover"]):
        c = primary or rep["dominant"]
        return out(f"About {_pct(cls[c]['frac'])} of the image is {PRETTY[c]}"
                   + (", concentrated in the " + cls[c]["region"] if cls[c]["region"] else "") + ".",
                   target=COLOR_TARGET[c])

    # --- highlight / show / mark / where
    if any(k in q for k in ["highlight", "show me", "mark", "segment", "outline", "locate"]):
        c = primary or rep["dominant"]
        return out(f"Highlighted the {PL[c]} — about {_pct(cls[c]['frac'])} of the image, "
                   f"concentrated in the {cls[c]['region'] or 'centre'}.", target=COLOR_TARGET[c])

    # --- presence: is there / are there / visible / does it contain
    if any(k in q for k in ["is there", "are there", "visible", "contain", "any ",
                            "do you see", "present", "is a", "is an"]):
        c = primary or rep["dominant"]
        return out(_present_line(rep, c), target=COLOR_TARGET[c] if cls[c]["present"] else None)

    # --- fallback: full spatial description of the scene
    present = [k for k in ("water", "vegetation", "builtup") if cls[k]["present"]]
    bits = []
    if "water" in present:
        wt = rep["water_type"] or "water"
        bits.append(f"a {wt} in the {cls['water']['region']} (~{_pct(cls['water']['frac'])})")
    if "vegetation" in present:
        bits.append(f"{_density(cls['vegetation']['frac'])} vegetation in the {cls['vegetation']['region']} (~{_pct(cls['vegetation']['frac'])})")
    if "builtup" in present:
        bits.append(f"built-up area in the {cls['builtup']['region']} (~{_pct(cls['builtup']['frac'])})")
    desc = "; ".join(bits) if bits else "mostly bare or open ground"
    return out(f"This is {rep['setting']}. I can see {desc}.",
               target=COLOR_TARGET[rep["dominant"]])
