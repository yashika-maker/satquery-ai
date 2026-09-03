#!/usr/bin/env python3
"""Run the fine-tuned LoRA adapter on an image + question (needs a GPU).

Use this to demonstrate your own fine-tuned model, or to pre-compute a few
example outputs you can show at the pitch (running a 7B VLM live on a CPU
laptop is too slow for a smooth demo).

Usage:
    python scripts/run_adapter_infer.py \
        --adapter backend/models/adapter \
        --image data/samples/water_body.png \
        --question "How many water bodies are present?"

Batch a demo set and save answers to JSON:
    python scripts/run_adapter_infer.py --adapter backend/models/adapter \
        --demo-set --out demo_answers.json
"""
import argparse
import json
from pathlib import Path

DEMO = [
    ("data/samples/water_body.png", "Is there a water body in this image?"),
    ("data/samples/city_river.png", "Is there a road present?"),
    ("data/samples/urban_infrared.png", "What is the main land use here?"),
    ("data/samples/coastal_lake.png", "Are there residential buildings?"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", default="backend/models/adapter")
    ap.add_argument("--base", default="llava-hf/llava-1.5-7b-hf")
    ap.add_argument("--image")
    ap.add_argument("--question")
    ap.add_argument("--demo-set", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    import torch
    from transformers import AutoProcessor, LlavaForConditionalGeneration
    from peft import PeftModel
    from PIL import Image

    print("Loading base + adapter …")
    processor = AutoProcessor.from_pretrained(args.base)
    model = LlavaForConditionalGeneration.from_pretrained(
        args.base, torch_dtype=torch.float16, device_map="auto")
    model = PeftModel.from_pretrained(model, args.adapter).eval()

    def answer(image_path, question):
        img = Image.open(image_path).convert("RGB")
        prompt = f"USER: <image>\n{question} ASSISTANT:"
        inputs = processor(images=img, text=prompt, return_tensors="pt").to(model.device)
        with torch.no_grad():
            out = model.generate(**inputs, max_new_tokens=64)
        text = processor.decode(out[0], skip_special_tokens=True)
        return text.split("ASSISTANT:")[-1].strip()

    if args.demo_set:
        results = [{"image": i, "question": q, "answer": answer(i, q)} for i, q in DEMO]
        for r in results:
            print(f"\nQ: {r['question']}\n   [{Path(r['image']).name}] -> {r['answer']}")
        if args.out:
            Path(args.out).write_text(json.dumps(results, indent=2))
            print(f"\nSaved {args.out}")
    else:
        assert args.image and args.question, "provide --image and --question"
        print("\nAnswer:", answer(args.image, args.question))


if __name__ == "__main__":
    main()
