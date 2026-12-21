#!/bin/sh
# Read-only inspection of the same fixed source and target selected by build.sh.
# No hashing, network access, temporary graph, or mutation of routing data.
set -eu
. /aftergrid/slot.sh
active=$(selected_slot)
case "${1:-}" in
  initial)
    if ready_slot "$active"; then
      printf 'retain\n'
      exit 0
    fi
    test "$active" = tiles || exit 1
    source=/routing/region.osm.pbf
    target=tiles ;;
  candidate)
    ready_slot "$active" || exit 1
    case "$active" in
      tiles) source=/routing/incoming.osm.pbf; target=tiles-next ;;
      tiles-next) source=/routing/region.osm.pbf; target=tiles ;;
    esac ;;
  *) exit 1 ;;
esac
test ! -e "/routing/$target" && test ! -L "/routing/$target" || exit 1
test -f "$source" && test ! -L "$source" || exit 1
bytes=$(stat -c %s "$source")
case "$bytes" in ""|*[!0-9]*) exit 1;; esac
test "$bytes" -gt 0
printf 'build %s\n' "$bytes"
