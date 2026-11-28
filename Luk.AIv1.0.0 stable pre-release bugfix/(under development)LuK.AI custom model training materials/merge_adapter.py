"""Merge a trained LoRA adapter into its base model for GGUF conversion."""

from __future__ import annotations

import argparse
from pathlib import Path

import torch
from peft import AutoPeftModelForCausalLM
from transformers import AutoTokenizer


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", type=Path, required=True, help="Directory produced by train_lora.py")
    parser.add_argument("--output", type=Path, default=Path("outputs/lukai-gemma2-merged"))
    args = parser.parse_args()
    if not args.adapter.is_dir():
        parser.error(f"Adapter directory does not exist: {args.adapter}")

    model = AutoPeftModelForCausalLM.from_pretrained(
        str(args.adapter),
        torch_dtype=torch.float16,
        device_map="auto",
    )
    merged_model = model.merge_and_unload(safe_merge=True)
    args.output.mkdir(parents=True, exist_ok=True)
    merged_model.save_pretrained(str(args.output), safe_serialization=True, max_shard_size="2GB")
    tokenizer = AutoTokenizer.from_pretrained(str(args.adapter))
    tokenizer.save_pretrained(str(args.output))
    print(f"Merged model saved to {args.output.resolve()}")


if __name__ == "__main__":
    main()
