# CLIP / RemoteCLIP weights (optional semantic layer)

The demo runs **fully offline without anything in this folder** — the classic-CV
engine needs no model. This folder is where the *optional* CLIP semantic layer
caches its weights so it, too, works offline.

To enable it, run once (with internet):

```bash
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install open_clip_torch
python scripts/prefetch_models.py            # caches ViT-B-32 here
# better accuracy on satellite imagery:
python scripts/prefetch_models.py --remoteclip
```

After caching, the backend auto-detects the weights and flips the
**"CLIP semantic"** status pill on. No internet is needed at demo time.
