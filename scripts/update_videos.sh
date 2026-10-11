#!/usr/bin/env bash
set -euo pipefail

SITE_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
export TV2HTML_DIR="${TV2HTML_DIR:-${SITE_DIR}/../tv2html}"

python3 "${SITE_DIR}/scripts/update_videos.py" "$@"
if [[ "${1:-}" == "--show" ]] && python3 - "$SITE_DIR" "${2:-}" <<'PY'
import json
import sys
from pathlib import Path

shows = json.loads((Path(sys.argv[1]) / "shows.json").read_text(encoding="utf-8"))
selected = next((show for show in shows if show["name"] == sys.argv[2]), None)
sys.exit(0 if selected and selected.get("source") == "zy360" else 1)
PY
then
  echo "360zy playlists prepared; skipping separate site/player validation."
  exit 0
fi
python3 "${SITE_DIR}/validate_site.py"
node "${SITE_DIR}/tests/player_state_test.js"
