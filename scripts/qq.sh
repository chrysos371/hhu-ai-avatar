#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd "$(dirname "$0")/.." && pwd)"
source "$project_root/scripts/project_env.sh"
if [[ -d "$asset_root/runtime/qq-deps/nonebot" ]]; then
  export PYTHONPATH="$asset_root/runtime/qq-deps${PYTHONPATH:+:$PYTHONPATH}"
fi
cd "$project_root"
exec "$project_root/scripts/project-python" -m avatar.channels.qq "$@"
