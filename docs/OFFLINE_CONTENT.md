# Offline content: download, import and retain

AfterGrid's marketplace lists reviewed content metadata; the native Library, Maps and Routing tools handle files. You can prepare resources while online and carry trusted files on USB or another local drive. For a trusted standalone ZIM, use the Library's browser import. Maps and raw routing files still use the installation's content folders; an administrator with filesystem access may need to assist. No terminal is required for routine online marketplace acquisition.

## Download from the portal

1. Sign in as administrator. Install and start Kiwix before downloading knowledge/education content.
2. Open Market, refresh while online, review the listing and confirm a download. The official archive size and SHA-256 must match; follow progress under Resources > Downloads. Read through the native Kiwix reader after indexing.
3. For a map or routing preset, first request an estimate, review the actual size and region, then confirm in the relevant Resources tab. Restart Maps to load a newly downloaded archive. Routing data and a prepared/active routing graph are different: install Routing to build a first graph, or explicitly prepare and switch a replacement through the native workflow.
4. If a transfer fails, keep existing files. Retry the native Kiwix job with its retained partial and pinned metadata; map and routing jobs require a new estimate and confirmation (they do not promise partial-file resume). Do not remove a working graph or delete a working library just to retry.

## Import a ZIM from your computer

Sign in as administrator, start Kiwix, open Resources > Library, select a trusted `.zim` file and choose Import file. Keep the browser connected through upload and indexing. Existing files are not overwritten. The upload temporarily needs space on the core data disk as well as the final Library disk; on a shared disk allow room for both copies and the existing reserve. Once the Library reports the import complete, open Kiwix and read the expected content. Check the original publisher's checksum and license when available; local import does not confer Marketplace review or verify a publisher checksum. An interrupted transfer must be retried after checking the Library. Portable ZIP packages still use their existing import screen.

## Local or USB import (advanced administrator handoff)

Use trusted files from their official providers, with original license and attribution. Verify the published checksum when available before copying, check available capacity including temporary and backup storage, and ensure no download or backup/restore is running. Copy from removable storage into the existing AfterGrid installation root's content folders (normally `/opt/aftergrid/content` for a standard installation; confirm the actual root). Retain the USB original until the local copy is verified. Never overwrite an occupied slot or change an existing graph selector by hand. Use normal file ownership/permissions for the installed content; do not make private data publicly writable. Do not point native services at arbitrary removable media paths.

| Resource | Supported local placement | Portal next step |
| --- | --- | --- |
| Kiwix | `content/kiwix/<unique-name>.zim` | Resources > Library: index the local archive, then open it in Kiwix. Confirm the expected content is readable. |
| Maps | `content/maps/region.pmtiles` (or supported native `region.mbtiles`) | Resources > Map downloads: verify the local PMTiles archive; restart Maps and open the viewer. MBTiles support is native and does not imply verified PMTiles coverage. |
| Routing | `content/routing/region.osm.pbf`, on a new/empty routing installation | Install Routing to build the graph, then test a local route. Existing installations use the native replacement/archive workflow; do not overwrite their source or active graph. |

A verified local PMTiles header describes archive bounds, not every tile or full routing readiness. An imported PBF has no automatically asserted geographic identity merely from its filename. Verify provenance and actual graph/route before relying on it. Multiple map archives and arbitrary multi-region graph composition are not yet supported by this baseline. See [geographic discovery plan](GEOGRAPHIC_DISCOVERY.md) for the follow-on.

## Removal, recovery and backup

Use native Library remove to retain a recoverable copy; restore returns it to the reader. Purge is a separate irreversible choice. Map slot replacement is currently an advanced manual archive operation: stop the affected Maps app, retain and back up the previous archive, then install/verify the replacement and restart. Native Routing replacement uses separate source/graph slots; prepare and test the candidate, explicitly switch/rollback, and archive inactive slots. It is not a generic deletion workflow.

Use the existing managed Kopia backup policy for the core database, native content and application data. Check backup inventory covers Kiwix, maps and routing as applicable; the saved marketplace catalog is metadata, not a substitute for archive bytes or graph data. Follow [Recovery](RECOVERY.md) for native verified snapshots and isolated replacement restore. Do not assume a green backup status guarantees every archive can be restored. Verify the resulting reader, map and route locally with WAN unavailable. A copied imported PMTiles archive needs fresh local verification even if the previous file was verified.

## Current acceptance scope

The first two published ZIMs and first reviewed map preset passed actual native download/verification and disposable disconnected restore/read or map re-verification. Native Compose lifecycle and content snapshot/full read tests separately passed with pinned fixtures, including routing graph and costing modes. Actual official Geofabrik acquisition, matching publisher checksum, offline Osmium verification, native Valhalla graph build and driving/walking/cycling routes passed in [run 46294077511](https://github.com/ramseys1990/AfterGrid/actions/runs/46294077511). Provider connectivity remains intermittent; if a transfer fails, re-estimate later or use the supported local import. Routing is available through native Resources; no curated routing marketplace preset has been published. Actual published-pack native Kopia snapshot and read-only restore passed in [run 46284369226](https://github.com/ramseys1990/AfterGrid/actions/runs/46284369226), including byte identity, disconnected article/map verification and unchanged source repository. Full physical appliance replacement remains a separate evidence requirement. Do not confuse these with a release certification.

### Additional local regional maps (portal viewer)

Keep `region.pmtiles` as the default. A trusted named PMTiles archive can also be copied into the same maps directory as `region-<slug>.pmtiles` (lowercase letters, digits, hyphens or underscores). Open Offline Maps and select a retained archive when more than one is available. One archive is displayed at a time; switching reloads the viewer. The legacy native Maps application and online downloader continue using their original slot. Named imports are not automatically verified and do not imply a matching routing graph. Back up the maps content directory before moving or removing any archives.

When 2–12 verified compatible local PMTiles archives are present, the portal opens a world map with independent local sources and orange-hatched land beneath them. Individual archive selection remains available for imported or incompatible data. The combined viewer is an initial bounded implementation; overlapping labels, source compatibility, real distinct-region rendering and cross-border routing need separate acceptance. No internet tiles are requested.
