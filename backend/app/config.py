"""Central configuration for the SatQuery AI backend."""
import os
from pathlib import Path

# ---- paths -------------------------------------------------------------
BACKEND_DIR = Path(__file__).resolve().parent.parent          # .../backend
PROJECT_ROOT = BACKEND_DIR.parent                              # .../satquery-ai
SAMPLES_DIR = PROJECT_ROOT / "data" / "samples"
MODELS_DIR = BACKEND_DIR / "models"
CLIP_DIR = MODELS_DIR / "clip"

# ---- SatQuery-VL : our fine-tuned Qwen2-VL-2B (served via Apple MLX) ----
# The vision-language brain. It reads the image + the CV evidence and answers
# ANY question in natural language. Served locally on Apple Silicon via MLX —
# no external API, so it stays entirely our own trained model.
#   * SATQUERY_VLM_MODEL : path to the fine-tuned MLX model dir, or an MLX repo id.
#   * SATQUERY_USE_VLM   : "0" to force the offline classic-CV engine.
# Our fine-tuned merged model (HF format), served directly with Transformers.
VLM_MODEL = os.environ.get("SATQUERY_VLM_MODEL", str(MODELS_DIR / "satquery-vl-merged"))
# Device: "auto" picks Apple MPS if available, else CPU. Override with "mps",
# "cpu", or "cuda".
VLM_DEVICE = os.environ.get("SATQUERY_VLM_DEVICE", "auto")
# The processor (tokenizer + image handling) is loaded from the clean base repo
# — fine-tuning changes weights, not the processor, and the merged folder's
# processor config can trip transformers' loader.
VLM_PROCESSOR = os.environ.get("SATQUERY_VLM_PROCESSOR", "Qwen/Qwen2-VL-2B-Instruct")
USE_VLM = os.environ.get("SATQUERY_USE_VLM", "1") != "0"
VLM_MAX_TOKENS = int(os.environ.get("SATQUERY_VLM_MAX_TOKENS", "320"))

# ---- CLIP / semantic layer --------------------------------------------
# The demo runs fully offline on the classic-CV pipeline with NO model.
# The CLIP layer is an OPTIONAL semantic boost. If open_clip + weights are
# available locally it is used automatically; otherwise it disables itself.
CLIP_MODEL_NAME = "ViT-B-32"
CLIP_PRETRAINED = "laion2b_s34b_b79k"   # used only if downloaded via prefetch
# Set to False to force the pure classic-CV pipeline even if CLIP is present.
ENABLE_CLIP = True

# ---- land-use vocabulary (RSVQA / EuroSAT flavoured) -------------------
LANDUSE_CLASSES = [
    "a residential area", "an industrial area", "a commercial area",
    "farmland or agricultural fields", "a forest", "a body of water",
    "a river", "bare land or desert", "a road or highway",
    "a coastal area", "a port or harbour",
]

# ---- tunable thresholds (calibrated on the seeded demo tiles) ----------
WATER_MIN_AREA_FRAC = 0.004      # min blob size (fraction of image) to count
BUILTUP_MIN_AREA_FRAC = 0.004
PRESENCE_FRAC = 0.02             # >2% of pixels => "present"
CHANGE_THRESH_STD = 2.0          # change if |diff| > mean + k*std of diff
