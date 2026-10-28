#!/usr/bin/env bash
set -u
task_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$task_root"
export ANALOGY_RUN=transfer_search
task_out="build/$ANALOGY_RUN"
mkdir -p "$task_out"
date -Is > "$task_out/worker-started.txt"
python3 -u source/analogy/run.py --max-hours 36 --call-cap 900 --repetitions 2 >> "$task_out/worker.log" 2>&1
worker_exit=$?
printf '%s\n' "$worker_exit" > "$task_out/worker-exit-code.txt"
date -Is > "$task_out/worker-finished.txt"
exit "$worker_exit"
