"""Rule-based query router: maps a plain-English question to a task + target.

Keeps the demo deterministic and offline. The optional CLIP engine is used
later (in answer.py) to *refine* scene/land-use answers, not to route.
"""
from __future__ import annotations

TARGET_KEYWORDS = {
    "water": ["water", "lake", "river", "pond", "sea", "ocean", "reservoir",
              "wetland", "flood", "coast"],
    "vegetation": ["vegetation", "forest", "tree", "trees", "green", "crop",
                   "crops", "field", "fields", "farm", "agricultur", "plantation"],
    "builtup": ["building", "buildings", "built-up", "built up", "builtup",
                "urban", "settlement", "city", "house", "houses", "road",
                "roads", "residential", "industrial", "infrastructure"],
    "land": ["land", "terrain", "ground", "landmass", "bare"],
}

# order matters: check more specific phrasings first
COUNT = ["how many", "number of", "count"]
COVERAGE = ["how much", "what percent", "percent", "percentage", "what fraction",
            "fraction", "what portion", "portion", "coverage", "covered",
            "covering", "what part", "how much part", "area of"]
HIGHLIGHT = ["highlight", "show me", "mark", "segment", "where is", "where are",
             "locate", "outline", "identify the"]
CHANGE = ["change", "changed", "difference", "differ", "compare",
          "before and after", "grown", "increased", "decreased", "expand"]
PRESENCE = ["is there", "are there", "is a", "any ", "do you see", "does the",
            "present", "can you find", "exist"]


def _find_target(q: str):
    # Pick the target the question is actually ABOUT — the one whose keyword
    # appears earliest (its grammatical subject) — rather than a fixed priority.
    # e.g. "is vegetation present near the water body" -> vegetation, not water.
    best, best_pos = None, len(q) + 1
    for target in ("water", "vegetation", "builtup", "land"):
        for w in TARGET_KEYWORDS[target]:
            i = q.find(w)
            if 0 <= i < best_pos:
                best_pos, best = i, target
    return best


def parse_intent(question: str) -> dict:
    q = (question or "").lower().strip()
    target = _find_target(q)

    if any(k in q for k in CHANGE):
        intent = "change"
    elif any(k in q for k in COUNT):
        intent = "count"
    elif any(k in q for k in COVERAGE):
        intent = "coverage"
    elif any(k in q for k in HIGHLIGHT):
        intent = "highlight"
    elif any(k in q for k in PRESENCE):
        intent = "presence"
    else:
        intent = "scene"  # describe / land-use / open question

    # 'land' isn't a segmentable mask; answer it as a coverage split
    if target == "land" and intent in ("count", "highlight", "presence"):
        intent = "coverage"
    # vegetation isn't sensibly "counted" -> report coverage instead
    if target == "vegetation" and intent == "count":
        intent = "coverage"

    return {"intent": intent, "target": target, "normalised": q}
