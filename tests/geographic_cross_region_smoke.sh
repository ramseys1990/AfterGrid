#!/bin/bash
# Disposable CI-only proof. Two extracts from the identical pinned snapshot,
# not independent publisher downloads. Never run against production content.
set -euo pipefail
root=$(realpath "$1")
test "$(git hash-object "$root/source.osm.pbf")" = 2c5877699db20b0b5bdab999586528c3ddb0ae63
mkdir "$root/routing"
image=ghcr.io/valhalla/valhalla:3.9.3
# Overlapping split boxes intentionally exercise OSM-aware deduplication.
# Start and destination lie on different sides of the nominal division.
osmium extract --strategy=complete_ways -b 9.45,47.02,9.5224,47.28 "$root/source.osm.pbf" -o "$root/west.osm.pbf"
osmium extract --strategy=complete_ways -b 9.5222,47.02,9.65,47.28 "$root/source.osm.pbf" -o "$root/east.osm.pbf"
osmium merge "$root/west.osm.pbf" "$root/east.osm.pbf" -o "$root/routing/region.osm.pbf"
osmium check-refs "$root/routing/region.osm.pbf"
{
  echo "fixture=single_snapshot_split_extracts"
  stat -c '%n %s bytes' "$root/"*.osm.pbf "$root/routing/region.osm.pbf"
  osmium fileinfo -e "$root/routing/region.osm.pbf"
} | tee "$root/measurements.txt"
docker run --rm --network none --pull never --read-only --tmpfs /tmp \
  --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" \
  -v "$root/routing:/routing" -v "$PWD/modules/routing:/aftergrid:ro" \
  --entrypoint /bin/sh "$image" -ec '
    start=$(date +%s)
    /bin/sh /aftergrid/build.sh initial
    echo "build_elapsed_seconds=$(($(date +%s)-start))"
    echo "retained_graph_bytes=$(du -sb /routing/tiles | cut -f1)"
    if test -r /sys/fs/cgroup/memory.peak; then
      echo "container_peak_memory_bytes=$(cat /sys/fs/cgroup/memory.peak)"
    else
      echo "container_peak_memory_bytes=unavailable"
    fi
  ' | tee -a "$root/measurements.txt"
container=aftergrid-cross-region-proof
trap 'docker rm -f "$container" >/dev/null 2>&1 || true' EXIT
docker run -d --name "$container" --network none --pull never --read-only --tmpfs /tmp \
  --cap-drop ALL --security-opt no-new-privileges --user "$(id -u):$(id -g)" \
  -v "$root/routing:/routing:ro" -v "$PWD/modules/routing:/aftergrid:ro" \
  --entrypoint /bin/sh "$image" /aftergrid/serve.sh
docker exec -i "$container" python3 - <<'PY' | tee -a "$root/measurements.txt"
import json, socket, time, urllib.request
assert {name for _,name in socket.if_nameindex()}=={"lo"}
base="http://127.0.0.1:8002"
for _ in range(90):
    try:
        with urllib.request.urlopen(base+"/status",timeout=2) as response:
            assert response.status==200
        break
    except OSError:time.sleep(1)
else:raise RuntimeError("Offline routing engine not ready")
start={"lon":9.5209,"lat":47.1394}
end={"lon":9.5238,"lat":47.1417}
assert start["lon"]<9.5222<9.5224<end["lon"]
for mode in ("auto","pedestrian","bicycle"):
    data=json.dumps({"locations":[start,end],"costing":mode,"units":"kilometers"}).encode()
    req=urllib.request.Request(base+"/route",data=data,headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=30) as response:
        trip=json.load(response)["trip"]
    assert trip["summary"]["length"]>0 and trip["summary"]["time"]>0
    assert trip["legs"] and trip["legs"][0]["maneuvers"]
    print("Offline route across split boundary:",mode,trip["summary"])
PY
