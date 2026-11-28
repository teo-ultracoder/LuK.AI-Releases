#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "LuK.AI custom model build starter"
echo "This script is intended for a Linux CUDA cloud runtime with NVIDIA drivers and Python 3.11/3.12."

if ! command -v python >/dev/null 2>&1; then
  echo "Python is not installed or not on PATH." >&2
  exit 1
fi

if command -v nvidia-smi >/dev/null 2>&1; then
  echo "NVIDIA runtime detected:"
  nvidia-smi --query-gpu=name,driver_version --format=csv,noheader || true
else
  echo "nvidia-smi not found. This build requires a CUDA-capable GPU environment." >&2
  exit 1
fi

python -m pip install -r training/requirements-cloud.txt
python training/download_public_data.py --accept-mit-license --train-limit 20000 --eval-limit 1000
python training/validate_dataset.py --train training/data/train.jsonl --eval training/data/eval.jsonl
python training/train_lora.py --train training/data/train.jsonl --eval training/data/eval.jsonl --output outputs/lukai-gemma2-lora
python training/merge_adapter.py --adapter outputs/lukai-gemma2-lora --output outputs/lukai-gemma2-merged

echo "Merged model created at outputs/lukai-gemma2-merged"
echo "Next: convert to GGUF and create the Ollama model on the target machine."
