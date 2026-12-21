#!/bin/sh
set -eu
. /aftergrid/slot.sh
target=$1
case "$target" in tiles) source=region.osm.pbf;; tiles-next) source=incoming.osm.pbf;; *) exit 1;; esac
marker="/routing/$target/.aftergrid-hosted.json"
if [ ! -e "$marker" ] && [ ! -L "$marker" ]; then
    exec /bin/sh /aftergrid/archive.sh "$target"
fi
active=$(selected_slot)
ready_slot "$active" && ready_slot "$target" && test "$active" != "$target" || exit 1
test -f "$marker" && test ! -L "$marker" || exit 1
test "$(sha256sum "$marker" | cut -d ' ' -f 1)" = "198bfa195caa3e35556c74a69dc9a78c75bb2b279e4da4b90f69bcb3a39c3a5b" || exit 1
test ! -e "/routing/$source" && test ! -L "/routing/$source" || exit 1
test ! -L /routing/archives || exit 1
mkdir -p /routing/archives
folder=$(mktemp -d "/routing/archives/$(date -u +%Y%m%dT%H%M%SZ)-$target-XXXXXX")
mv -T "/routing/$target" "$folder/$target"
echo "Retained prebuilt graph in $folder"
