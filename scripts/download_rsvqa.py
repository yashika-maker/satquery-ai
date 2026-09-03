#!/usr/bin/env python3
"""Download & preprocess the RSVQA-LR dataset for LoRA fine-tuning.

RSVQA (Lobry et al., IEEE TGRS 2020) — https://rsvqa.sylvainlobry.com/
RSVQA-LR = Low-Resolution split (Sentinel-2 over the Netherlands), the right
size for a hackathon prototype. RSVQA-HR / RSVQAxBEN are optional larger runs.

This produces JSONL files of {image, question, answer, type} that
`finetune_lora.py` and the Colab notebook consume:

    data/rsvqa_lr/
        Images_LR/*.tif
        train.jsonl  val.jsonl  test.jsonl

Usage:
    python scripts/download_rsvqa.py --out data/rsvqa_lr
    python scripts/download_rsvqa.py --out data/rsvqa_lr --max 2000   # quick subset

NOTE: Zenodo record IDs occasionally change. If a URL 404s, grab the current
links from https://rsvqa.sylvainlobry.com/ (LR section) and pass --images-url /
--json-base, or drop the files into --out manually.
"""
import argparse
import json
import sys
import zipfile
from pathlib import Path
from urllib.request import urlretrieve

# Official RSVQA-LR assets (Zenodo). Override via CLI if these move.
ZENODO = "https://zenodo.org/record/6344334/files"
IMAGES_URL = f"{ZENODO}/Images_LR.zip"
JSON_FILES = {
    "train": ("LR_split_train_questions.json", "LR_split_train_answers.json"),
    "val": ("LR_split_val_questions.json", "LR_split_val_answers.json"),
    "test": ("LR_split_test_questions.json", "LR_split_test_answers.json"),
}


def _fetch(url: str, dest: Path):
    if dest.exists():
        print(f"  ✓ {dest.name} (cached)")
        return
    print(f"  ↓ {url}")
    try:
        urlretrieve(url, dest)
    except Exception as e:
        print(f"    ! failed: {e}\n    Grab it manually from "
              f"https://rsvqa.sylvainlobry.com/ and place at {dest}")
        raise


def build_split(out: Path, split: str, images_dir: Path, limit: int | None):
    q_file, a_file = JSON_FILES[split]
    _fetch(f"{ZENODO}/{q_file}", out / q_file)
    _fetch(f"{ZENODO}/{a_file}", out / a_file)
    questions = json.loads((out / q_file).read_text())["questions"]
    answers = {a["id"]: a["answer"] for a in
               json.loads((out / a_file).read_text())["answers"]}

    rows = []
    for q in questions:
        if not q.get("active", True):
            continue
        ans_ids = q.get("answers_ids") or []
        ans = answers.get(ans_ids[0]) if ans_ids else q.get("answer")
        if ans is None:
            continue
        rows.append({
            "image": str(images_dir / f"{q['img_id']}.tif"),
            "question": q["question"],
            "answer": str(ans),
            "type": q.get("type", "unknown"),
        })
        if limit and len(rows) >= limit:
            break

    dest = out / f"{split}.jsonl"
    with dest.open("w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"  → {dest.name}: {len(rows)} samples")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/rsvqa_lr")
    ap.add_argument("--max", type=int, default=None,
                    help="cap samples per split (quick prototype run)")
    ap.add_argument("--images-url", default=IMAGES_URL)
    ap.add_argument("--skip-images", action="store_true")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    images_dir = out / "Images_LR"

    if not args.skip_images and not images_dir.exists():
        zip_path = out / "Images_LR.zip"
        _fetch(args.images_url, zip_path)
        print("  … extracting images")
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(out)

    for split in ("train", "val", "test"):
        build_split(out, split, images_dir, args.max)

    print("\nDone. Point finetune_lora.py at", out)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit(1)
