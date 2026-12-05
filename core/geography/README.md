# Bundled geographic discovery seed

This directory is reserved for a validated public Geofabrik full GeoJSON index (`index.json`) and its `snapshot.json` manifest. The full index includes catalog properties and extract polygons, so a second lightweight copy is unnecessary.

Source: https://download.geofabrik.de/index-v1.json
Data: Geofabrik GmbH and OpenStreetMap contributors, ODbL 1.0 (https://opendatacommons.org/licenses/odbl/1-0/).
Technical documentation: https://download.geofabrik.de/technical.html.

Capture with `python scripts/capture_geographic_seed.py` from repository root, then review and commit both files together. Capture does not download map packs or publish releases. Preserve the last validated pair if refresh is unavailable. Do not hand-author an index or fabricate a retrieval timestamp.

At this commit no actual seed is present. Fresh startup still uses the existing small built-in fallback until a verified snapshot is committed. Discovery does not guarantee availability, file size, integrity, map coverage or routing readiness.
