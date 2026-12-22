#!/bin/sh
set -eu
. /aftergrid/slot.sh
active=$(selected_slot)
ready_slot "$active" || { echo "Selected routing graph not prepared"; exit 1; }
/bin/sh /aftergrid/config.sh "/routing/$active"
# Keep the module's local-only settings and tune only the serving process.
python3 - <<'PY'
import json
from pathlib import Path

path = Path("/tmp/valhalla.json")
config = json.loads(path.read_text())
config["mjolnir"].update(concurrency=1, max_cache_size=32 * 1024**2)
path.write_text(json.dumps(config))
PY
echo "Serving graph slot $active"
exec valhalla_service /tmp/valhalla.json 1
