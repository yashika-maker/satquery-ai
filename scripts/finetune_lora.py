#!/usr/bin/env python3
"""QLoRA fine-tuning of a vision-language model on RSVQA-LR.

Target: GeoChat (remote-sensing-tuned LLaVA-1.5). Fallbacks: LLaVA-1.5-7B,
BLIP-2. Uses 4-bit quantisation (bitsandbytes) + LoRA (PEFT) so it fits on a
free Colab T4 (16 GB). This script needs a CUDA GPU — it is NOT meant to run on
the CPU demo machine. See notebooks/SatQuery_QLoRA_RSVQA_LR.ipynb for the
one-click Colab version.

Quick prototype (Colab T4):
    python scripts/finetune_lora.py \
        --data data/rsvqa_lr --base llava-hf/llava-1.5-7b-hf \
        --max-steps 300 --batch 1 --grad-accum 8 --out backend/models/adapter

Scale up later (RSVQA-HR / more steps) by pointing --data at the HR jsonl and
raising --max-steps / --epochs.
"""
import argparse
import json
from pathlib import Path


def load_jsonl(path):
    with open(path) as f:
        return [json.loads(l) for l in f]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/rsvqa_lr")
    ap.add_argument("--base", default="llava-hf/llava-1.5-7b-hf",
                    help="base VLM. GeoChat: 'MBZUAI/geochat-7B' (LLaVA-1.5 arch)")
    ap.add_argument("--out", default="backend/models/adapter")
    ap.add_argument("--max-steps", type=int, default=300)
    ap.add_argument("--epochs", type=float, default=1.0)
    ap.add_argument("--batch", type=int, default=1)
    ap.add_argument("--grad-accum", type=int, default=8)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--lora-r", type=int, default=16)
    ap.add_argument("--max-samples", type=int, default=None)
    args = ap.parse_args()

    # Heavy imports kept inside main so `--help` works without a GPU stack.
    import torch
    from transformers import (AutoProcessor, LlavaForConditionalGeneration,
                              BitsAndBytesConfig, TrainingArguments, Trainer)
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from PIL import Image

    print(f"Loading base model {args.base} in 4-bit …")
    bnb = BitsAndBytesConfig(
        load_in_4bit=True, bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.float16, bnb_4bit_use_double_quant=True,
    )
    processor = AutoProcessor.from_pretrained(args.base)
    model = LlavaForConditionalGeneration.from_pretrained(
        args.base, quantization_config=bnb, torch_dtype=torch.float16,
        device_map="auto",
    )
    model = prepare_model_for_kbit_training(model)

    lora = LoraConfig(
        r=args.lora_r, lora_alpha=args.lora_r * 2, lora_dropout=0.05,
        bias="none", task_type="CAUSAL_LM",
        # attention + MLP projections of the language tower
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj",
                        "gate_proj", "up_proj", "down_proj"],
    )
    model = get_peft_model(model, lora)
    model.print_trainable_parameters()

    rows = load_jsonl(Path(args.data) / "train.jsonl")
    if args.max_samples:
        rows = rows[: args.max_samples]
    print(f"Training on {len(rows)} RSVQA-LR samples")

    PROMPT = ("USER: <image>\n{q} Answer concisely for a satellite image. "
              "ASSISTANT: {a}")

    def collate(batch):
        images, texts = [], []
        for ex in batch:
            images.append(Image.open(ex["image"]).convert("RGB"))
            texts.append(PROMPT.format(q=ex["question"], a=ex["answer"]))
        enc = processor(images=images, text=texts, return_tensors="pt",
                        padding=True)
        enc["labels"] = enc["input_ids"].clone()
        return enc

    targs = TrainingArguments(
        output_dir=args.out, per_device_train_batch_size=args.batch,
        gradient_accumulation_steps=args.grad_accum, learning_rate=args.lr,
        max_steps=args.max_steps, num_train_epochs=args.epochs,
        fp16=True, logging_steps=10, save_steps=args.max_steps,
        report_to=[], remove_unused_columns=False,
        optim="paged_adamw_8bit", warmup_ratio=0.03,
    )
    trainer = Trainer(model=model, args=targs, train_dataset=rows,
                      data_collator=collate)
    trainer.train()

    Path(args.out).mkdir(parents=True, exist_ok=True)
    model.save_pretrained(args.out)
    processor.save_pretrained(args.out)
    print(f"\n✓ LoRA adapter saved to {args.out}")
    print("Copy it to the demo machine at backend/models/adapter to light up the "
          "'GeoChat adapter' status pill, or run scripts/run_adapter_infer.py.")


if __name__ == "__main__":
    main()
