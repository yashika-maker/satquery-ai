# 🛰 SatQuery AI

**An interactive vision-language assistant for satellite / remote-sensing imagery.**
Upload or select a satellite image, ask questions in plain English — *"how many
water bodies are here?"*, *"is there a building present?"*, *"highlight built-up
areas"*, *"what changed between these two images?"* — and get a **natural-language
answer with the relevant regions highlighted on the image**.

> SIH 2026 · ISRO Problem Statement **SIH26167** · Theme: Space Technology · Team **TechTonics**

---

## Why this design

Fine-tuning a 7B remote-sensing VLM (GeoChat/LLaVA) needs a GPU and isn't
guaranteed to be smooth in a live pitch. So SatQuery AI ships **two layers**:

| Layer | Runs on | Role |
|-------|---------|------|
| **Classic-CV engine** (default) | any CPU, **fully offline, no downloads** | Real visual grounding — water/vegetation/built-up masks, counting, segmentation, bi-temporal change detection. Always works at the pitch. |
| **CLIP / RemoteCLIP** (optional) | CPU, one-time weight cache | Sharper scene / yes-no answers. Auto-enabled if weights are present. |
| **GeoChat LoRA adapter** (optional) | GPU / Colab | Your *own fine-tuned model*, trained with QLoRA on RSVQA-LR. Proof of a genuinely fine-tuned VLM. |

The demo is snappy and offline; the fine-tuned model is the "we trained our own
model" showcase.

---

## Project structure

```
satquery-ai/
├── backend/                     # FastAPI app (single process, model in-process)
│   ├── app/
│   │   ├── main.py              # API endpoints
│   │   ├── config.py            # paths, thresholds, land-use vocab
│   │   ├── imagery.py           # load image + modality (optical/multispectral/SAR) + indices
│   │   ├── router.py            # plain-English question -> task + target
│   │   ├── annotate.py          # mask/box overlays -> base64 PNG
│   │   ├── schemas.py           # API response models
│   │   └── pipeline/
│   │       ├── vision_ops.py    # water/veg/built-up masks, counting, segmentation
│   │       ├── change.py        # bi-temporal change detection
│   │       ├── clip_engine.py   # optional CLIP/RemoteCLIP (graceful)
│   │       └── answer.py        # orchestrates question -> grounded answer + overlay
│   ├── models/clip/             # (optional) cached CLIP weights go here
│   ├── requirements.txt         # base demo deps (no torch)
│   └── run.sh
├── frontend/                    # React (Vite + Tailwind)
│   └── src/ ... components/     # AskMode, CompareMode, SampleGallery, StatusBar
├── scripts/
│   ├── prefetch_models.py       # cache CLIP for offline semantic layer
│   ├── download_rsvqa.py        # download & preprocess RSVQA-LR -> jsonl
│   ├── finetune_lora.py         # QLoRA fine-tune GeoChat/LLaVA (GPU)
│   ├── run_adapter_infer.py     # run the fine-tuned adapter (GPU)
│   └── requirements-train.txt   # GPU / training deps
├── notebooks/
│   └── SatQuery_QLoRA_RSVQA_LR.ipynb   # one-click Colab QLoRA
├── data/samples/                # seeded real satellite tiles + example queries
└── requirements.txt
```

---

## Quick start (demo — CPU, offline)

Two terminals. **Python 3.10+** and **Node 18+** required.

### 1) Backend
```bash
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
./run.sh                    # or: uvicorn app.main:app --port 8000
```
Backend at http://localhost:8000 — interactive API docs at **/docs**.

### 2) Frontend
```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173**. Pick a sample (or upload a tile), type a
question, hit **Ask**. Use the **Compare** tab for change detection.

That's it — no GPU, no model download, works offline. 🎉

---

## Optional: enable the CLIP semantic layer (offline after one fetch)

```bash
cd backend && source .venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install open_clip_torch
python ../scripts/prefetch_models.py            # caches ViT-B-32 into backend/models/clip
# better on satellite imagery:
python ../scripts/prefetch_models.py --remoteclip
```
Restart the backend — the **CLIP semantic** status pill turns on. No internet
needed afterwards.

---

## Fine-tuning your own model (QLoRA on RSVQA-LR)

You picked **free Colab/Kaggle GPU** — the easiest path:

1. Open `notebooks/SatQuery_QLoRA_RSVQA_LR.ipynb` in Google Colab.
2. Runtime → Change runtime type → **T4 GPU**.
3. Run all cells: it installs deps, downloads an **RSVQA-LR** subset, loads
   GeoChat/LLaVA in **4-bit**, attaches **LoRA**, trains, and saves a small
   adapter to your Drive.
4. Copy the adapter to `backend/models/adapter/` to light up the **GeoChat
   adapter** pill, or precompute demo answers:
   ```bash
   python scripts/run_adapter_infer.py --demo-set --out demo_answers.json
   ```

**CLI equivalent (any CUDA GPU):**
```bash
pip install -r scripts/requirements-train.txt
python scripts/download_rsvqa.py --out data/rsvqa_lr --max 2000
python scripts/finetune_lora.py --data data/rsvqa_lr \
    --base llava-hf/llava-1.5-7b-hf --max-steps 300 --out backend/models/adapter
```

**Rough compute:** a 300-step QLoRA prototype on RSVQA-LR runs in ~20–40 min on
a free T4 (16 GB). Use `--base MBZUAI/geochat-7B` for the remote-sensing-tuned
base. *Do not* run the 7B model on the CPU demo laptop — it's too slow for a
live demo; that's what the classic-CV engine is for.

**Scaling up:** point `download_rsvqa.py` / training at **RSVQA-HR** or
**RSVQAxBEN** and raise `--max-steps` for higher accuracy.

---

## Core tasks supported

| Task family | Example question | What you see |
|-------------|------------------|--------------|
| Presence (yes/no) | "Is there a water body?" | Yes/No + highlighted region |
| Counting | "How many water bodies are here?" | Count + boxes on each blob |
| Segmentation / highlight | "Highlight built-up areas" | Coloured mask overlay |
| Scene / land-use | "Describe this scene" | Land-cover breakdown (+ CLIP label) |
| **Change detection** | "What changed between these two images?" | Change map on the AFTER image |

Handles **optical, multispectral (NDVI/NDWI), and SAR** imagery gracefully.

---

## API reference

| Method | Path | Body | Returns |
|--------|------|------|---------|
| GET | `/api/health` | — | service status |
| GET | `/api/model-status` | — | which layers are active |
| GET | `/api/samples` | — | seeded sample list + example queries |
| GET | `/api/samples/{name}` | — | sample image |
| POST | `/api/query` | `question`, `sample` **or** `file` | `{task, answer, annotated_image, modality, details}` |
| POST | `/api/compare` | `question`, `sample_a`/`file_a`, `sample_b`/`file_b` | change result |

`annotated_image` is a `data:image/png;base64,…` string ready for an `<img>` tag.

---

## Troubleshooting

- **"Can't reach the backend"** — start the backend first; the frontend proxies
  `/api` to `:8000` (see `frontend/vite.config.js`).
- **CLIP pill stays off** — that's fine; the demo uses the classic-CV engine.
  Run `scripts/prefetch_models.py` (with `torch` + `open_clip_torch` installed)
  to enable it.
- **RSVQA download 404** — Zenodo record IDs can change; grab current links from
  https://rsvqa.sylvainlobry.com/ and pass `--images-url`.
- **Fine-tuning OOM on T4** — keep `--batch 1 --grad-accum 8`; ensure 4-bit is on.

---

## Credits & licences

- **RSVQA** dataset — Lobry et al., *"RSVQA: Visual Question Answering for Remote
  Sensing Data"*, IEEE TGRS 2020 · https://rsvqa.sylvainlobry.com/ (CC BY).
- **GeoChat** — Kuckreja et al., CVPR 2024 · **LLaVA**, **BLIP-2**, **CLIP**,
  **RemoteCLIP** — respective authors/licences.
- **Sample imagery** — NASA Earth Observatory · USGS (Landsat) · ESA Copernicus
  (Sentinel-1), public domain / CC.

Prototype for Smart India Hackathon 2026. Built by Team TechTonics.
