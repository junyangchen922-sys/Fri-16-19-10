#!/usr/bin/env bash
set -Eeuo pipefail
project_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$project_root/frontend"
npm ci
VITE_API_BASE_URL=/api/v1 npm run build
source_commit=$(git -C "$project_root" rev-parse HEAD)
python3 - "$source_commit" "$project_root" <<'PY'
import json, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
Path('dist/deployment-build.json').write_text(json.dumps({
    'apiBase': '/api/v1', 'sourceCommit': sys.argv[1],
    'sourceDirty': bool(subprocess.check_output(['git', '-C', sys.argv[2], 'status', '--porcelain']).strip()),
    'builtAtUtc': datetime.now(timezone.utc).isoformat(),
}) + '\n')
PY
