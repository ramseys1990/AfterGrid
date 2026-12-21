#!/bin/sh
set -eu
. /aftergrid/slot.sh
# A shared advisory lock survives worker/CLI interruption while the actual
# builder is alive. Never reclaim staging owned by another running builder.
lock=/routing/.aftergrid-build.lock
test ! -L "$lock" && { test ! -e "$lock" || test -f "$lock"; } || { echo "Invalid graph build lock"; exit 1; }
exec 9>>"$lock"
flock -n 9 || { echo "Another routing graph build is active"; exit 1; }
case "${1:-initial}" in
  initial)
    active=$(selected_slot)
    if ready_slot "$active"; then echo "Existing selected graph retained"; exit 0; fi
    test "$active" = tiles || { echo "Selected alternate graph missing; inspect retained data"; exit 1; }
    source=/routing/region.osm.pbf
    target=tiles ;;
  candidate)
    active=$(selected_slot)
    ready_slot "$active" || { echo "Current graph must be prepared"; exit 1; }
    case "$active" in
      tiles) source=/routing/incoming.osm.pbf; target=tiles-next ;;
      tiles-next) source=/routing/region.osm.pbf; target=tiles ;;
    esac ;;
  *) exit 1 ;;
esac
test ! -e "/routing/$target" && test ! -L "/routing/$target" || { echo "Graph slot occupied; never overwrite a retained graph"; exit 1; }
test -f "$source" && test ! -L "$source" || { echo "Required local PBF missing"; exit 1; }
# Recheck the inspected byte count under the shared lock, before staging
# is touched. Legacy explicit script callers can omit the size argument.
bytes=$(stat -c %s "$source")
if [ "$#" -gt 1 ]; then
  test "$#" -eq 2 && test "$bytes" = "$2" ||
    { echo "Routing source changed after inspection; retry preparation"; exit 1; }
fi
# Only reclaim the dedicated, marked workspace of a previous build under
# the exclusive lock. Never remove legacy .build-* or retained graph slots.
work=/routing/.aftergrid-build-work
marker="$work/.aftergrid-owned"
tmp="$work/tiles"
if test -L "$work"; then echo "Invalid graph build workspace"; exit 1; fi
if test -e "$work"; then
  test -d "$work" && test ! -L "$marker" && test -f "$marker" &&
    test "$(cat "$marker")" = aftergrid-routing-build-v1 ||
    { echo "Unrecognized graph build workspace; inspect before retry"; exit 1; }
else
  mkdir -m 700 "$work"
  printf '%s\n' aftergrid-routing-build-v1 > "$marker"
fi
if test -L "$tmp"; then echo "Invalid graph build staging"; exit 1; fi
if test -e "$tmp"; then
  test -d "$tmp" || { echo "Invalid graph build staging"; exit 1; }
  rm -rf -- "$tmp"
  echo "Reclaimed interrupted graph build staging"
fi
# Conservative minimum only; native build size depends on the road network.
free_kb=$(df -Pk /routing | awk 'END {print $4}')
test "$bytes" -gt 0 && test "$free_kb" -gt "$((3 * bytes / 1024 + 524288))" || { echo "Insufficient graph build headroom (3x PBF plus 512 MiB minimum)"; exit 1; }
mkdir -m 700 "$tmp"
trap 'rm -rf -- "$tmp"' EXIT
/bin/sh /aftergrid/config.sh "$tmp"
# Bind the graph to the exact local input bytes, without changing the slot
# lifecycle. Hashes are computed only during explicit graph preparation.
source_sha=$(sha256sum "$source" | cut -d ' ' -f 1)
source_md5=$(md5sum "$source" | cut -d ' ' -f 1)
# Bound native build duration below the Compose worker timeout.
timeout --kill-after=10s 1500s valhalla_build_tiles -c /tmp/valhalla.json "$source"
find "$tmp" -name '*.gph' -print -quit | grep -q . || { echo "No graph tiles created"; exit 1; }
test "$source_sha" = "$(sha256sum "$source" | cut -d ' ' -f 1)" || { echo "Source changed during graph preparation"; exit 1; }
printf '%s %s %s\n' "$bytes" "$source_sha" "$source_md5" > "$tmp/.aftergrid-source"
touch "$tmp/.aftergrid-ready"
# Never replace a nonempty graph directory; only the worker builds graphs.
mv -T "$tmp" "/routing/$target"
trap - EXIT
echo "Local routing graph prepared in $target"
