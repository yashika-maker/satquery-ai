"""SatQuery AI — FastAPI application (single process, model in-process)."""
from __future__ import annotations
import json
import uuid
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from . import config
from .schemas import QueryResponse, SampleInfo, ModelStatus
from .pipeline.clip_engine import ClipEngine
from .pipeline.answer import answer_query, compare_images, _VLM

app = FastAPI(title="SatQuery AI", version="0.1.0",
              description="Vision-Language assistant for satellite imagery "
                          "(SIH 2026 · ISRO PS SIH26167)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)

# Load the optional semantic layer once at startup (best-effort, never fatal).
CLIP = ClipEngine()


def _load_samples() -> list[dict]:
    meta = config.SAMPLES_DIR / "samples.json"
    if not meta.exists():
        return []
    return json.loads(meta.read_text())


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "satquery-ai"}


@app.get("/api/model-status", response_model=ModelStatus)
def model_status():
    adapter = (config.MODELS_DIR / "adapter").exists()
    return ModelStatus(
        classic_cv=True,
        clip_semantic=CLIP.available,
        clip_model=(config.CLIP_MODEL_NAME if CLIP.available else None),
        finetuned_adapter=adapter,
        vlm_available=_VLM.available,
        vlm_model=(_VLM.model_id if _VLM.available else None),
        engine=("satquery-vl" if _VLM.available else "classic-cv"),
    )


@app.get("/api/samples", response_model=list[SampleInfo])
def samples():
    return _load_samples()


@app.get("/api/samples/{name}")
def sample_image(name: str):
    safe = Path(name).name
    path = config.SAMPLES_DIR / safe
    if not path.exists():
        raise HTTPException(404, "sample not found")
    return FileResponse(path)


def _sample_path(sample: str) -> Path:
    """Resolve a sample by its `name` (preferred) or its file name."""
    key = Path(sample).name
    for s in _load_samples():
        if s["name"] == sample or s["file"] == key:
            return config.SAMPLES_DIR / s["file"]
    return config.SAMPLES_DIR / key  # fallback: treat as a filename


# uploaded images are cached so re-runs ("Run again") never re-upload
_IMAGE_CACHE: dict[str, bytes] = {}


def _cache_put(data: bytes) -> str:
    tok = uuid.uuid4().hex
    _IMAGE_CACHE[tok] = data
    if len(_IMAGE_CACHE) > 40:
        _IMAGE_CACHE.pop(next(iter(_IMAGE_CACHE)))
    return tok


def _resolve(sample, file, token=None):
    """Return (source, token). token is a cache key for re-querying an upload."""
    if token and token in _IMAGE_CACHE:
        return _IMAGE_CACHE[token], token
    if file is not None:
        try:
            file.file.seek(0)
        except Exception:
            pass
        data = file.file.read()
        if not data:
            raise HTTPException(400, "The uploaded file was empty — please re-upload the image.")
        return data, _cache_put(data)
    if sample:
        path = _sample_path(sample)
        if not path.exists():
            raise HTTPException(404, f"sample '{sample}' not found")
        return str(path), None
    raise HTTPException(400, "provide an uploaded 'file', an 'image_token', or a 'sample' name")


@app.post("/api/query", response_model=QueryResponse)
async def query(
    question: str = Form(...),
    sample: str | None = Form(None),
    file: UploadFile | None = File(None),
    image_token: str | None = Form(None),
):
    source, token = _resolve(sample, file, image_token)
    try:
        res = answer_query(source, question, clip=CLIP)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception:  # pragma: no cover
        raise HTTPException(500, "Inference failed — please try another image or question.")
    if token:
        res.setdefault("details", {})["image_token"] = token
    return res


@app.post("/api/compare", response_model=QueryResponse)
async def compare(
    question: str = Form("What changed between these two images?"),
    sample_a: str | None = Form(None),
    sample_b: str | None = Form(None),
    file_a: UploadFile | None = File(None),
    file_b: UploadFile | None = File(None),
):
    src_a, _ = _resolve(sample_a, file_a)
    src_b, _ = _resolve(sample_b, file_b)
    try:
        return compare_images(src_a, src_b, question)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception:  # pragma: no cover
        raise HTTPException(500, "Change detection failed — please try other images.")


@app.get("/")
def root():
    return {"message": "SatQuery AI backend. See /docs for the API.",
            "clip_semantic": CLIP.available}
