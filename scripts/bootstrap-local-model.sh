#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$project_root"
mkdir -p runtime/models
model_path="runtime/models/qwen2.5-3b-instruct-q4_k_m.gguf"
if [[ ! -f "$model_path" ]]; then
  curl -L --fail --retry 2 --max-time 900 \
    "https://hf-mirror.com/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf" \
    -o "$model_path.part"
  mv "$model_path.part" "$model_path"
fi
if [[ ! -d runtime/llama.cpp-b12430 ]]; then
  curl -L --fail --retry 2 --max-time 180 \
    "https://codeload.github.com/ggml-org/llama.cpp/tar.gz/refs/tags/b12430" \
    -o runtime/llama-source.tar.gz
  tar -xzf runtime/llama-source.tar.gz -C runtime
fi
cmake -S runtime/llama.cpp-b12430 -B runtime/llama-build \
  -DGGML_NATIVE=ON -DLLAMA_CURL=OFF -DLLAMA_BUILD_TESTS=OFF \
  -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_TOOLS=ON
cmake --build runtime/llama-build --target llama-server -j 12
