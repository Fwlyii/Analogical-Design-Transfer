#!/usr/bin/env bash
set -euo pipefail
export OPENCV_FOR_THREADS_NUM=1
exec bash "$(dirname -- "$0")/codegen-sandbox.sh" "$@"
