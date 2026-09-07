#!/usr/bin/env python3
"""Off-script stress test for SatQuery-VL. Fires a battery of varied,
unscripted questions at the live backend and prints which brain answered
(satquery-vl vs classic-cv) plus the full answer, so we can judge quality.

Run from the backend venv:  python3 stress_test.py
"""
import json, textwrap, urllib.request, urllib.parse

BASE = "http://127.0.0.1:8000"

# (sample, question) — deliberately off-script, mixed phrasing / intent
TESTS = [
    ("city_river", "Describe this scene in as much detail as you can."),
    ("city_river", "Is this an urban or a rural area, and how can you tell?"),
    ("city_river", "What is the single most dominant land cover here?"),
    ("city_river", "Could this area be at risk of flooding?"),
    ("city_river", "How much of the image is covered by water?"),
    ("city_river", "What lies on the north side of the river?"),
    ("city_river", "Would this be a good location for new farmland? Why or why not?"),
    ("city_river", "Give me a short environmental summary of this place."),
    ("city_river", "Count the distinct water bodies you can see."),
    ("city_river", "What kind of infrastructure is visible?"),
    ("coastal_lake", "What type of water body is this?"),
    ("coastal_lake", "Describe the coastline and what surrounds the water."),
    ("coastal_lake", "Is the vegetation here healthy or sparse?"),
    ("coastal_lake", "Where is the built-up area relative to the water?"),
    ("water_body", "Does this water look clean or polluted?"),
    ("water_body", "What might explain the colour of this water?"),
    ("urban_infrared", "This is a false-colour infrared image — what am I looking at?"),
    ("urban_infrared", "How dense is the development in this scene?"),
    ("city_river", "Would rooftop solar make sense across this area?"),
    ("city_river", "If I wanted to build a new park, where should it go?"),
]


def ask(sample, question):
    data = urllib.parse.urlencode({"sample": sample, "question": question}).encode()
    req = urllib.request.Request(BASE + "/api/query", data=data)
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)


def main():
    try:
        with urllib.request.urlopen(BASE + "/api/model-status", timeout=10) as r:
            st = json.load(r)
        print(f"ENGINE: {st['engine']}  |  vlm_available={st['vlm_available']}  |  {st.get('vlm_model')}\n")
    except Exception as e:
        print(f"Could not reach backend at {BASE}: {e}")
        return

    vlm_n = 0
    for i, (sample, q) in enumerate(TESTS, 1):
        try:
            res = ask(sample, q)
            eng = res.get("details", {}).get("engine", "?")
            if eng == "satquery-vl":
                vlm_n += 1
            ans = res.get("answer", "").strip()
            print(f"[{i:02d}] ({sample}) {eng}")
            print(f"     Q: {q}")
            for line in textwrap.wrap(ans, 92):
                print(f"     A: {line}" if line is ans else f"        {line}")
            print()
        except Exception as e:
            print(f"[{i:02d}] ({sample}) ERROR: {e}\n")

    print(f"— {vlm_n}/{len(TESTS)} answered by SatQuery-VL —")


if __name__ == "__main__":
    main()
