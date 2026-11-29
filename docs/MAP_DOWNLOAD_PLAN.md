# Offline map downloads

**Status:** Planned during UI refinement. [PR #39](https://github.com/ramseys1990/AfterGrid/pull/39) adds a manual build-date picker and clearer download controls. The named-region workflow below is the next implementation slice.

## First release

An administrator opens Maps, selects **Download maps**, chooses a named region, checks the size, and downloads it. The completion screen leads back to the map and explains any restart needed. Household members can open the active offline map and see which area it covers. On a core-only install, the empty state explains how an administrator can add coverage.

- [ ] **Choose a region.** Start with South Carolina, North Carolina, Georgia, and the existing Southeast preset. Use searchable rows with a short coverage description and a selected state. Label presets as approximate coverage where they use rectangular bounds. Keep the existing rectangle editor under Advanced.
- [ ] **Check size.** Resolve a published build from the official Protomaps source on the server. Reuse the same build, bounds, and detail level for the estimate and download. Show the estimated download, available space, and any additional storage needed. Keep the source date, exact zoom, and manual date override under Advanced.
- [ ] **Download and recover.** Reuse the existing extraction worker and its storage limits. Show queued, downloading, verifying, and failed states using real job data. Preserve the selection when the upstream estimate fails and offer Retry. Reloading the screen should show the existing job.
- [ ] **Open the map.** Show the active region and build where known. Preserve the current archive if an estimate or download fails. If there is already an active archive, explain the existing single-archive behavior before starting. Keep replacement or activation explicit and preserve the old archive until its successor is verified. Use a restart message only when the viewer requires one.
- [ ] **Show routing separately.** Display map coverage and offline routing readiness independently. Where routing is unavailable, show the next setup step for administrators.

## Design refinement

Use the shared AfterGrid header, status styles, control sizes, and focus treatment. Keep one primary action per step, with region choices that fit a phone screen. Give download status and the active map distinct areas. Reuse the same status and action patterns in the offline library where they fit.

## Verification before release

- [ ] Walk through the mobile and desktop flows for core-only, active map, and failed upstream estimate states. Check touch, keyboard, and focus behavior across all built-in themes.
- [ ] Verify a real regional estimate and download, storage refusal, failure recovery, and status after reload. Confirm existing coverage survives a failed or refused download.
- [ ] Open the downloaded map on desktop and a physical phone with WAN disabled. Verify tiles inside the region and a clear message outside coverage. Check routing readiness separately and record the result.

## Later slices

1. **Multiple downloads.** Add named archives with a deliberate active-map selector and rules for overlap, storage, backup, removal, and migration of existing `region.pmtiles`. Validate switching and opening retained maps offline before offering prebuilt packs.
2. **Curated packs and broader coverage.** Evaluate reviewed prebuilt PMTiles packs, a small world overview, and country or polygon selection once the multi-map model is proven. Record provenance, attribution, build date, size, and integrity metadata for any distributed pack.

Keep the first slice on the current AfterGrid stack. The region picker and size review should work with the existing map service and one active archive.
