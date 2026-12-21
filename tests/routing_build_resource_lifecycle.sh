#!/usr/bin/env bash
# Disposable CI only. Exercise the existing Compose service with an ephemeral
# build-only resource override; never use a household appliance or its data.
set -euo pipefail
test "${GITHUB_ACTIONS:-}" = true || { echo "Hosted CI fixture only" >&2; exit 1; }
budget_gib=${1:-4}
case "$budget_gib" in 2|4) ;; *) echo "Unsupported test budget" >&2; exit 1;; esac
export ROUTING_TEST_BUDGET=$((budget_gib * 1024 * 1024 * 1024))
# Refuse before installing a cleanup trap that could remove foreign resources.
test -z "$(docker ps -aq --filter label=com.docker.compose.project=aftergrid-routing-budget-test)"
test -z "$(docker ps -aq --filter name=^/aftergrid-routing-budget-test-builder$)"
if docker network inspect aftergrid-apps >/dev/null 2>&1; then
  echo "Existing network; refusing non-disposable environment" >&2
  exit 1
fi
root=$(mktemp -d "${RUNNER_TEMP:?}/routing-lifecycle.XXXXXX")
export AFTERGRID_ROOT="$root"
project=aftergrid-routing-budget-test
service_name=aftergrid-routing-budget-test-routing-1
builder=aftergrid-routing-budget-test-builder
network=aftergrid-apps
base=(docker compose --project-name "$project" --project-directory "$root/modules/routing" --file "$root/modules/routing/compose.yaml")
limited=("${base[@]}" --file "$PWD/worker/routing-build.yaml" --file "$root/build-only.json")
created_network=0
cleanup() {
  docker rm -f "$builder" >/dev/null 2>&1 || true
  "${base[@]}" down >/dev/null 2>&1 || true
  if [ "$created_network" -eq 1 ]; then docker network rm "$network" >/dev/null 2>&1 || true; fi
  sudo rm -rf -- "$root"
}
trap cleanup EXIT
mkdir -p "$root/modules" "$root/content/routing"
mkdir -p "$root/worker"
cp -a worker/routing "$root/worker/"
cp -a modules/routing "$root/modules/"
# No overwrite or sharing an existing network. This workflow runs only on a
# fresh disposable runner, with the reviewed fixture and native image.
if docker network inspect "$network" >/dev/null 2>&1; then
  echo "Existing network; refusing non-disposable environment" >&2
  exit 1
fi
docker network create --internal "$network" >/dev/null
created_network=1
docker pull ghcr.io/valhalla/valhalla:3.9.3
curl --fail --silent --show-error --location --max-time 60 https://raw.githubusercontent.com/valhalla/valhalla/3.9.3/test/data/liechtenstein-latest.osm.pbf -o "$root/content/routing/region.osm.pbf"
test "$(git hash-object "$root/content/routing/region.osm.pbf")" = 2c5877699db20b0b5bdab999586528c3ddb0ae63
cp "$root/content/routing/region.osm.pbf" "$root/content/routing/incoming.osm.pbf"
sudo chown -R 10001:10001 "$root/content/routing"
printf '{"services":{"routing":{"mem_limit":"%sg","memswap_limit":"%sg","restart":"no"}}}\n' "$budget_gib" "$budget_gib" > "$root/build-only.json"
"${limited[@]}" config -q

build() {
  local slot=$1 mode=${2:-normal}
  "${limited[@]}" run -d --no-deps --pull never --name "$builder" --entrypoint /bin/sh routing -ec '
    test "$(cat /sys/fs/cgroup/memory.max)" = "$3"
    test "$(cat /sys/fs/cgroup/memory.swap.max)" = 0
    echo "Verified effective $3 byte memory cap and zero swap"
    # Bounded gate allows the test to probe the active service before the
    # candidate starts. The graph builder itself is unchanged.
    i=0; while test ! -f /routing/.budget-test-start; do
      i=$((i+1)); test "$i" -lt 30 || exit 125; sleep 1
    done
    if test "$2" = interrupt; then export PATH=/aftergrid/test-bin:$PATH; fi
    exec /bin/sh /builder/build.sh "$1"
  ' sh "$slot" "$mode" "$ROUTING_TEST_BUDGET" >/dev/null
  test "$(docker inspect -f '{{.HostConfig.Memory}} {{.HostConfig.MemorySwap}}' "$builder")" = "$ROUTING_TEST_BUDGET $ROUTING_TEST_BUDGET"
}
finish_build() {
  local code
  code=$(timeout 180 docker wait "$builder")
  docker logs "$builder"
  test "$code" = 0
  test "$(docker inspect -f '{{.State.OOMKilled}}' "$builder")" = false
  docker rm "$builder" >/dev/null
  sudo rm -f "$root/content/routing/.budget-test-start"
}
probe() {
  docker exec "$service_name" python3 -c '
import json,urllib.request
for mode in ("auto","pedestrian","bicycle"):
    body=json.dumps({"locations":[{"lon":9.5209,"lat":47.1394},{"lon":9.5238,"lat":47.1417}],"costing":mode,"units":"kilometers"}).encode()
    req=urllib.request.Request("http://127.0.0.1:8002/route",data=body,headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=10) as response:
        trip=json.load(response)["trip"]
    assert trip["summary"]["length"]>0 and trip["legs"][0]["maneuvers"]
'
}
build initial
sudo touch "$root/content/routing/.budget-test-start"
finish_build
# Start the normal service from the original Compose file, NOT the override.
"${base[@]}" up -d --pull never
test "$(docker inspect -f '{{.HostConfig.Memory}}' "$service_name")" = 0
for i in $(seq 1 60); do
  if probe; then break; fi
  test "$i" -lt 60
  sleep 1
done
before=$(sudo sha256sum "$root/content/routing/tiles/.aftergrid-source")
service_id=$(docker inspect -f '{{.Id}} {{.State.StartedAt}}' "$service_name")
# Inject a deterministic stall only at the native tile tool invocation, after
# build.sh has created its staging directory and hashed the real fixture.
mkdir "$root/modules/routing/test-bin"
cat > "$root/modules/routing/test-bin/valhalla_build_tiles" <<'SH'
#!/bin/sh
set -eu
touch /routing/.budget-test-interrupt-ready
exec sleep 60
SH
chmod +x "$root/modules/routing/test-bin/valhalla_build_tiles"
build candidate interrupt
sudo touch "$root/content/routing/.budget-test-start"
for i in $(seq 1 30); do
  if test -f "$root/content/routing/.budget-test-interrupt-ready"; then break; fi
  test "$i" -lt 30
  sleep 1
done
probe
# A second builder must refuse without deleting the paused builder's staging.
"${limited[@]}" run --rm --no-deps --pull never --entrypoint /bin/sh routing -ec '
  /bin/sh /builder/build.sh candidate
' > "$root/concurrent.log" 2>&1 && { echo "Concurrent build unexpectedly succeeded"; exit 1; }
grep -F "Another routing graph build is active" "$root/concurrent.log"
sudo test -d "$root/content/routing/.aftergrid-build-work/tiles"
docker kill "$builder" >/dev/null
test "$(timeout 30 docker wait "$builder")" = 137
docker rm "$builder" >/dev/null
sudo rm -f "$root/content/routing/.budget-test-start" "$root/content/routing/.budget-test-interrupt-ready"
sudo test ! -e "$root/content/routing/tiles-next"
test ! -e "$root/content/routing/active-slot"
test "$before" = "$(sudo sha256sum "$root/content/routing/tiles/.aftergrid-source")"
test "$service_id" = "$(docker inspect -f '{{.Id}} {{.State.StartedAt}}' "$service_name")"
probe
# Confirm the hard kill left only the known workspace staging; simulate
# unrelated historical data to prove retries do not sweep old directories.
sudo test -d "$root/content/routing/.aftergrid-build-work/tiles"
sudo touch "$root/content/routing/.aftergrid-build-work/tiles/abandoned-fixture"
sudo mkdir "$root/content/routing/.build-legacy"
sudo touch "$root/content/routing/.build-legacy/preserve"
echo "Interrupted candidate never published; active graph and service retained."
build candidate
probe
sudo touch "$root/content/routing/.budget-test-start"
# Probe while candidate runs; at least one probe before release and one after.
while [ "$(docker inspect -f '{{.State.Running}}' "$builder")" = true ]; do
  probe
  sleep 1
done
finish_build
probe
test "$before" = "$(sudo sha256sum "$root/content/routing/tiles/.aftergrid-source")"
test "$service_id" = "$(docker inspect -f '{{.Id}} {{.State.StartedAt}}' "$service_name")"
test ! -e "$root/content/routing/active-slot"
sudo test -f "$root/content/routing/tiles-next/.aftergrid-ready"
sudo test ! -e "$root/content/routing/.aftergrid-build-work/tiles"
sudo test ! -e "$root/content/routing/tiles-next/abandoned-fixture"
sudo test -f "$root/content/routing/.build-legacy/preserve"
test "$(docker inspect -f '{{.HostConfig.Memory}}' "$service_name")" = 0
echo "$budget_gib GiB build-only cap, interrupted candidate, successful native retry, retained active graph and unchanged serving container passed."
