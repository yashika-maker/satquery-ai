#!/usr/bin/env python3
"""Download & cache the optional CLIP / RemoteCLIP weights for OFFLINE use.

Run this ONCE with internet access. Weights are cached into
`backend/models/clip/` so the semantic layer then works with no network at the
pitch. The demo works fine WITHOUT this — it just falls back to the classic-CV
pipeline.

Usage:
    python scripts/prefetch_models.py                 # open_clip ViT-B-32 (laion2b)
    python scripts/prefetch_models.py --remoteclip    # RemoteCLIP (RS-tuned) hint
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLIP_DIR = ROOT / "backend" / "models" / "clip"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="ViT-B-32")
    ap.add_argument("--pretrained", default="laion2b_s34b_b79k")
    ap.add_argument("--remoteclip", action="store_true",
                    help="print instructions to fetch RemoteCLIP RS-tuned weights")
    args = ap.parse_args()

    CLIP_DIR.mkdir(parents=True, exist_ok=True)

    try:
        import open_clip
    except ImportError:
        print("open_clip not installed. Install the optional ML deps first:\n"
              "  pip install torch --index-url https://download.pytorch.org/whl/cpu\n"
              "  pip install open_clip_torch")
        sys.exit(1)

    print(f"Downloading {args.model}/{args.pretrained} into {CLIP_DIR} ...")
    open_clip.create_model_and_transforms(
        args.model, pretrained=args.pretrained, cache_dir=str(CLIP_DIR)
    )
    print("Done. The backend will now auto-enable the CLIP semantic layer.")

    if args.remoteclip:
        print("\nRemoteCLIP (remote-sensing tuned, recommended for better accuracy):")
        print("  1. pip install huggingface_hub")
        print("  2. from huggingface_hub import hf_hub_download")
        print("     hf_hub_download('chendelong/RemoteCLIP',")
        print("                     'RemoteCLIP-ViT-B-32.pt', local_dir=str(CLIP_DIR))")
        print("  3. In backend/app/config.py set CLIP_PRETRAINED to that .pt path.")


if __name__ == "__main__":
    main()
