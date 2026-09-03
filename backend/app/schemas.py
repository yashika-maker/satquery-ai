"""Pydantic response models for the API."""
from __future__ import annotations
from typing import Any, Optional
from pydantic import BaseModel


class QueryResponse(BaseModel):
    task: str
    answer: str
    annotated_image: str            # data:image/png;base64,...
    modality: str
    details: dict[str, Any] = {}


class SampleInfo(BaseModel):
    name: str
    file: str
    title: str
    modality: str
    group: Optional[str] = None     # 'before' / 'after' for compare pairs
    example_queries: list[str] = []


class ModelStatus(BaseModel):
    classic_cv: bool = True
    clip_semantic: bool = False
    clip_model: Optional[str] = None
    finetuned_adapter: bool = False
    vlm_available: bool = False       # SatQuery-VL (fine-tuned Qwen2-VL) loaded
    vlm_model: Optional[str] = None
    engine: str = "classic-cv"        # 'satquery-vl' when the VLM is serving
