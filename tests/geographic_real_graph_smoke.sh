#!/bin/bash
# CI-only disposable native graph measurement from real independent sources.
set -euo pipefail
root=$(realpath "$1")
test -f "$root/report.json"
test -f "$root/routing/region.osm.pbf"
mode=${2:-build}
run_user=${3:-$(id -u):$(id -g)}
case "$mode" in
  build) test ! -e "$root/routing/tiles";;
  verify-restored) test -f "$root/routing/tiles/.aftergrid-ready";;
  *) exit 2;;
esac
python3 - "$root" <<'PY'
import hashlib,json,sys
from pathlib import Path
p=Path(sys.argv[1])
r=json.loads((p/"report.json").read_text())
assert r["kind"]=="routing" and len(r["members"])==2
with (p/"routing/region.osm.pbf").open("rb") as f:
    assert hashlib.file_digest(f,"sha256").hexdigest()==r["sha256"]
PY
image=ghcr.io/valhalla/valhalla:3.9.3
container=aftergrid-real-provider-graph
trap 'docker rm -f "$container" >/dev/null 2>&1 || true' EXIT
if test "$mode" = build; then
# Preserve the small existing source cap and measure a 512 MiB graph build
# envelope. This is a pilot measurement, not a forecast for large datasets.
docker run --rm --network none --pull never --read-only --tmpfs /tmp \
  --memory=512m --memory-swap=512m --cap-drop ALL --security-opt no-new-privileges \
  --user "$run_user" \
  -v "$root/routing:/routing" -v "$PWD/modules/routing:/aftergrid:ro" \
  --entrypoint /bin/sh "$image" -ec '
    start=$(date +%s)
    /bin/sh /aftergrid/build.sh initial
    echo "build_elapsed_seconds=$(($(date +%s)-start))"
    echo "source_bytes=$(stat -c %s /routing/region.osm.pbf)"
    echo "retained_graph_bytes=$(du -sb /routing/tiles | cut -f1)"
    if test -r /sys/fs/cgroup/memory.peak; then
      echo "container_peak_memory_bytes=$(cat /sys/fs/cgroup/memory.peak)"
    else
      echo "container_peak_memory_bytes=unavailable"
    fi
    echo "build_memory_limit_bytes=536870912"
  ' | tee "$root/graph-measurements.txt"
else
  printf "Verifying recovered graph without rebuilding\n" > "$root/graph-measurements.txt"
fi
docker run -d --name "$container" --network none --pull never --read-only --tmpfs /tmp \
  --memory=512m --memory-swap=512m --cap-drop ALL --security-opt no-new-privileges \
  --user "$run_user" \
  -v "$root/routing:/routing:ro" -v "$PWD/modules/routing:/aftergrid:ro" \
  --entrypoint /bin/sh "$image" /aftergrid/serve.sh
docker exec -i "$container" python3 - <<'PY' | tee -a "$root/graph-measurements.txt"
import json,socket,time,urllib.request
assert {name for _,name in socket.if_nameindex()}=={"lo"}
base="http://127.0.0.1:8002"
for _ in range(90):
    try:
        with urllib.request.urlopen(base+"/status",timeout=2) as response:
            assert response.status==200
        break
    except OSError:time.sleep(1)
else:raise RuntimeError("Offline routing engine not ready")
regions={"Liechtenstein":([9.5209,47.1394],[9.5238,47.1417]),
         "Monaco":([7.426,43.738],[7.429,43.739])}
for name,(start,end) in regions.items():
    for mode in ("auto","pedestrian","bicycle"):
        data=json.dumps({"locations":[{"lon":p[0],"lat":p[1]} for p in (start,end)],"costing":mode,"units":"kilometers"}).encode()
        req=urllib.request.Request(base+"/route",data=data,headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req,timeout=30) as response:
            trip=json.load(response)["trip"]
        assert trip["summary"]["length"]>0 and trip["summary"]["time"]>0
        assert trip["legs"] and trip["legs"][0]["maneuvers"]
        print("Offline route in independently acquired region:",name,mode,trip["summary"])
PY
