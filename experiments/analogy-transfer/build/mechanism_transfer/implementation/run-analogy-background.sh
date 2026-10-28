#!/usr/bin/env bash
set -u
task_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$task_root"
mkdir -p build/mechanism_transfer
date -Is > build/mechanism_transfer/worker-started.txt
python3 -u source/analogy/run.py --max-hours 48 --call-cap 960 --repetitions 2 >> build/mechanism_transfer/worker.log 2>&1
worker_exit=$?
printf '%s\n' "$worker_exit" > build/mechanism_transfer/worker-exit-code.txt
date -Is > build/mechanism_transfer/worker-finished.txt
exit "$worker_exit"
