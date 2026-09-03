"""Optional CLIP / RemoteCLIP semantic layer.

This is a graceful add-on. If `torch` + `open_clip` are installed AND weights
are available (bundled in backend/models/clip or downloaded via
`scripts/prefetch_models.py`), it powers better scene classification and
yes/no answers. If anything is missing it disables itself and the app falls
back to the classic-CV pipeline — the demo still works fully offline.
"""
from __future__ import annotations
import os
from .. import config


class ClipEngine:
    def __init__(self):
        self.available = False
        self.model = None
        self.preprocess = None
        self.tokenizer = None
        self._device = "cpu"
        if config.ENABLE_CLIP:
            self._try_load()

    def _try_load(self):
        try:
            import torch  # noqa
            import open_clip
        except Exception as e:  # pragma: no cover
            print(f"[clip] open_clip/torch not installed -> semantic layer OFF ({e})")
            return
        try:
            os.environ.setdefault("HF_HUB_OFFLINE", "0")
            # Prefer locally cached / bundled weights for offline use.
            pretrained = config.CLIP_PRETRAINED
            cache = str(config.CLIP_DIR)
            os.makedirs(cache, exist_ok=True)
            model, _, preprocess = open_clip.create_model_and_transforms(
                config.CLIP_MODEL_NAME, pretrained=pretrained, cache_dir=cache
            )
            self.model = model.eval()
            self.preprocess = preprocess
            self.tokenizer = open_clip.get_tokenizer(config.CLIP_MODEL_NAME)
            self.available = True
            print("[clip] semantic layer ON "
                  f"({config.CLIP_MODEL_NAME}/{pretrained})")
        except Exception as e:  # pragma: no cover
            print(f"[clip] weights unavailable -> semantic layer OFF ({e}). "
                  "Run scripts/prefetch_models.py to enable it.")

    # --- inference helpers ------------------------------------------------
    def _embed_image(self, pil_img):
        import torch
        x = self.preprocess(pil_img).unsqueeze(0)
        with torch.no_grad():
            feat = self.model.encode_image(x)
            feat /= feat.norm(dim=-1, keepdim=True)
        return feat

    def _embed_text(self, prompts):
        import torch
        toks = self.tokenizer(prompts)
        with torch.no_grad():
            feat = self.model.encode_text(toks)
            feat /= feat.norm(dim=-1, keepdim=True)
        return feat

    def classify(self, pil_img, prompts):
        """Return (best_prompt, prob) plus full prob list."""
        if not self.available:
            return None
        import torch
        img = self._embed_image(pil_img)
        txt = self._embed_text(prompts)
        probs = (100.0 * img @ txt.T).softmax(dim=-1).squeeze(0)
        idx = int(torch.argmax(probs))
        return {
            "label": prompts[idx],
            "prob": float(probs[idx]),
            "all": [(p, float(s)) for p, s in zip(prompts, probs.tolist())],
        }

    def yes_no(self, pil_img, positive, negative):
        """Return probability that `positive` describes the image better."""
        if not self.available:
            return None
        res = self.classify(pil_img, [positive, negative])
        return res["all"][0][1]  # prob of positive
