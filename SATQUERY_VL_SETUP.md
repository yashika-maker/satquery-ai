# SatQuery-VL — your own fine-tuned model (setup)

SatQuery now has two brains, and it uses the best one available automatically:

1. **SatQuery-VL** — *your* fine-tuned **Qwen2-VL-2B**, served locally on your Mac with
   Apple **MLX**. It reads the image + the measured CV evidence and answers **any**
   question in natural language. No external API — it is entirely your trained model.
2. **Classic-CV engine** — the offline numpy/scipy pipeline. Runs with zero setup and is
   the automatic fallback whenever the VLM isn't loaded (non-Mac machine, or before you've
   trained the model). It also always draws the highlight overlay.

You can demo today on the classic engine, and switch to SatQuery-VL the moment training
finishes — no code changes needed.

---

## Step 1 — Train your model (once, free, on Colab)

Open `training/SatQuery_VL_Train.ipynb` in **Google Colab**:

- Runtime → Change runtime type → **T4 GPU**.
- Run all cells. It downloads **RSVQA** (satellite VQA benchmark), LoRA-fine-tunes
  Qwen2-VL-2B, merges the adapter, and downloads `satquery-vl-merged.zip` (~4 GB).

Takes roughly 1–2 hours. Lower `MAX_SAMPLES` in the dataset cell for a faster first run.

## Step 2 — Convert to MLX + install (on your Mac)

```bash
pip install mlx-vlm

cd ~/Downloads && unzip satquery-vl-merged.zip -d satquery-vl-merged

# HF -> MLX, 4-bit (small + fast on Apple Silicon)
python -m mlx_vlm.convert --hf-path ~/Downloads/satquery-vl-merged \
       --mlx-path ~/Downloads/satquery-ai/backend/models/satquery-vl-mlx -q
```

## Step 3 — Run

```bash
cd ~/Downloads/satquery-ai/backend
pip install -r requirements-mac-vlm.txt      # mlx-vlm, Apple Silicon only
uvicorn app.main:app --port 8000 --reload
```

Confirm it loaded — visit **http://localhost:8000/api/model-status**. You want:

```json
{ "engine": "satquery-vl", "vlm_available": true, "vlm_model": ".../satquery-vl-mlx" }
```

Now the Analyzer answers with your model; the CV pipeline still paints the highlight.

---

## Controls

| Environment variable | Effect |
|---|---|
| `SATQUERY_USE_VLM=0` | Force the offline classic-CV engine (skip the VLM). |
| `SATQUERY_VLM_MODEL=/path` | Point at a different MLX model dir or MLX repo id. |
| `SATQUERY_VLM_MAX_TOKENS=220` | Max answer length. |

## Try it before training finishes

Want to see the VLM path immediately? The backend will pull a **base** (un-fine-tuned)
`mlx-community/Qwen2-VL-2B-Instruct-4bit` if no fine-tuned model is present — useful to
verify wiring. It won't be satellite-specialised until you drop in your trained model.

## For the jury

> "We fine-tuned Qwen2-VL-2B with LoRA on the RSVQA remote-sensing question-answering
> benchmark to build SatQuery-VL, and ground its answers with our own classic-CV
> segmentation pipeline (NDWI/NDVI indices, texture, connected components) which produces
> the highlighted regions. The model runs fully on-device via Apple MLX — no third-party
> API." 

That is a defensible, self-built contribution: your data pipeline, your fine-tuning, your
grounding layer, your serving stack.
