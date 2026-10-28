#!/usr/bin/env bash
set -eu
TASK_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$TASK_DIR"
export PYTHONUNBUFFERED=1
python3 -u source/run_pipeline.py "$@" >> build/run.log 2>&1
