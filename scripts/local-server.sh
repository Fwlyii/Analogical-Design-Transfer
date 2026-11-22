#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
model_file="${ANALOGY_MODEL_FILE:-$project_root/runtime/models/qwen2.5-3b-instruct-q4_k_m.gguf}"
exec "$project_root/runtime/llama-build/bin/llama-server" \
  --model "$model_file" \
  --host 127.0.0.1 --port 18088 --alias local-qwen \
  --ctx-size 16384 --parallel 2 --threads 8 --threads-batch 12 \
  --n-predict 3072 --seed 20261116
