#!/usr/bin/env bash
set -eu
TASK_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$TASK_DIR"
export PYTHONUNBUFFERED=1
mkdir -p build/codex_batch
python3 -u source/codex_batch.py "$@" >> build/codex_batch/run.log 2>&1
