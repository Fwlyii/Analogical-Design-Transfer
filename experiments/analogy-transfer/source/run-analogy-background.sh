#!/usr/bin/env bash
set -u
task_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$task_root"
export ANALOGY_RUN=transfer_search_v2
task_out="build/$ANALOGY_RUN"
mkdir -p "$task_out"
remaining_hours=$(python3 - <<'PY'
from datetime import datetime,timezone
from pathlib import Path
import json
previous=json.loads(Path('build/transfer_search/status.json').read_text())
hours=(datetime.fromisoformat(previous['hard_deadline'])-datetime.now(timezone.utc)).total_seconds()/3600
if hours<=0:raise SystemExit('Original wall-clock deadline has already elapsed')
print(min(36,hours))
PY
) || exit 1
date -Is > "$task_out/worker-started.txt"
python3 -u source/analogy/run.py --max-hours "$remaining_hours" --call-cap 840 --repetitions 2 >> "$task_out/worker.log" 2>&1
worker_exit=$?
printf '%s\n' "$worker_exit" > "$task_out/worker-exit-code.txt"
date -Is > "$task_out/worker-finished.txt"
exit "$worker_exit"
