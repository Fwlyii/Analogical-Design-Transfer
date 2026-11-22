#!/usr/bin/env bash
set -u
task_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$task_root/build/intent_transfer"
cd "$task_root"
rm -f build/intent_transfer/worker-exit-code.txt build/intent_transfer/worker-finished.txt
date -Is > build/intent_transfer/worker-started.txt
/usr/bin/python3 source/intent/record_run.py
/usr/bin/python3 -u source/intent/queue.py --max-hours 24 >> build/intent_transfer/worker.log 2>&1
worker_exit=$?
printf '%s\n' "$worker_exit" > build/intent_transfer/worker-exit-code.txt
date -Is > build/intent_transfer/worker-finished.txt
exit "$worker_exit"
