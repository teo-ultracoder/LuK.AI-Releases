"""Download a bounded, license-checked public SFT dataset for offline training."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from datasets import load_dataset
from huggingface_hub import HfApi

from validate_dataset import validate_messages

DEFAULT_DATASET = "HuggingFaceH4/ultrachat_200k"


def dataset_license(dataset_id: str) -> str:
    info = HfApi().dataset_info(dataset_id)
    card = getattr(info, "card_data", None) or getattr(info, "cardData", None)
    if card is None:
        return ""
    if hasattr(card, "get"):
        return str(card.get("license", "")).lower()
    return str(getattr(card, "license", "")).lower()


def download_split(dataset_id: str, split: str, destination: Path, limit: int) -> dict[str, int]:
    stream = load_dataset(dataset_id, split=split, streaming=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    kept = 0
    skipped = 0
    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as output:
            for row_number, row in enumerate(stream, start=1):
                if kept >= limit:
                    break
                example: dict[str, Any] = {"messages": row.get("messages")}
                try:
                    validate_messages(example, f"{dataset_id}:{split}:{row_number}")
                except ValueError:
                    skipped += 1
                    continue
                output.write(json.dumps(example, ensure_ascii=False) + "\n")
                kept += 1
        if kept == 0:
            raise ValueError(f"No valid conversations were found in split {split!r}.")
        os.replace(temporary, destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return {"kept": kept, "skipped": skipped}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", default=DEFAULT_DATASET)
    parser.add_argument("--train-limit", type=int, default=20000)
    parser.add_argument("--eval-limit", type=int, default=1000)
    parser.add_argument("--output-dir", type=Path, default=Path("training/data"))
    parser.add_argument("--accept-mit-license", action="store_true", help="Confirm you reviewed the dataset card/license.")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    if args.train_limit < 1 or args.eval_limit < 1:
        parser.error("train/eval limits must be positive")
    if not args.accept_mit_license:
        parser.error("Review the dataset card and pass --accept-mit-license to explicitly approve this download.")

    train_path = args.output_dir / "train.jsonl"
    eval_path = args.output_dir / "eval.jsonl"
    manifest_path = args.output_dir / "download-manifest.json"
    existing = [path for path in (train_path, eval_path, manifest_path) if path.exists()]
    if existing and not args.overwrite:
        parser.error("Output already exists; choose another --output-dir or pass --overwrite.")

    try:
        license_name = dataset_license(args.dataset)
        if license_name != "mit":
            raise ValueError(f"Dataset license must be MIT for this importer; found {license_name or 'unspecified'}.")
        args.output_dir.mkdir(parents=True, exist_ok=True)
        train_result = download_split(args.dataset, "train_sft", train_path, args.train_limit)
        eval_result = download_split(args.dataset, "test_sft", eval_path, args.eval_limit)
        manifest = {
            "dataset": args.dataset,
            "license": license_name,
            "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
            "train": train_result,
            "eval": eval_result,
            "note": "Review upstream dataset card and provenance before training or redistribution.",
        }
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(manifest, indent=2))
        return 0
    except Exception as error:
        print(f"Dataset download failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
