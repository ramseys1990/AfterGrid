# AfterGrid UI follow-up after 2.0.0

Reviewed December 17, 2026 · Proposed work · No release assigned

Start with a household trying to get directions. On an empty appliance the map offers **Plan route** before it has road data. After an install fails, Activity offers **Retry this application** even when nothing has changed. Both paths should lead to the same useful next step.

Keep the approved Overwatch default, the four themes, the six overview cards, desktop sidebar, and mobile bottom navigation. Use the existing download manager and jobs. No new service or redesign is needed.

## What was reviewed

- Live 2.0.0 administrator portal in Overwatch Dark, comfortable density. Reviewed the overview, app catalog, marketplace, library, map downloads, routing, updates, activity, map viewer and PACE. Checked laptop width at 1366 × 768 and phone layouts at 390 × 844 and 360 × 800 using Chrome viewport emulation.
- Sampled [browser acceptance screenshots](https://github.com/ramseys1990/AfterGrid/actions/runs/49978626501) for setup, status failures, maps, notifications, updates and tablet layouts across all four themes. These are controlled examples. The simulated service failures do not establish a live outage.
- Physical phone interaction, screen reader behavior, every theme and density combination, and the final combined release still need verification. Keep the previous UI overhaul closed.

## 1. Make routing setup recoverable

**First change.** Connect the app catalog, setup wizard and failed-install retries to the region picker when data is missing. [PR #316](https://github.com/ramseys1990/AfterGrid/pull/316) covers those entries. [PR #315](https://github.com/ramseys1990/AfterGrid/pull/315) handles build limits. Verify both together before marking this journey complete.

**Next change.** Make Overview, the Route tab and Activity use the same readiness information. The test appliance had zero map archives and no routing graph. Maps and directions can be available independently, so a missing basemap must never disable working directions.

| Observed state | What the household sees | Administrator action |
| --- | --- | --- |
| No road data | Directions need a region | Choose region |
| Download underway | Downloading road data with measured progress | View progress |
| Data verified, preparation pending | Preparing directions or Ready to prepare, according to job state | View progress or Prepare directions |
| Insufficient memory | Road data saved. There is not enough free memory to prepare directions. | Review options, then retry from saved data |
| Active region with a failed replacement | Show the active region and explain that it still works | Review failed replacement |
| Graph present, service unavailable | Directions are temporarily unavailable | Check routing service |
| Ready | Show the verified region name when available | Plan route |

For a household viewer, hide admin-only actions and explain when the administrator must finish setup. Keep coordinate entry and map picking available where useful. Move PBF, graph slots, file names and the raw Compose output under **Technical details**. Preserve the existing storage confirmation and the choices **Maps**, **Routes**, **Maps and routes**. A download should start only after confirmation.

**Acceptance** — Start with an empty routing directory. Enter from setup, Apps, Activity and the map. All four paths reach the same picker without a failed job. Confirm one real region, disconnect the WAN after preparation and check driving, walking and cycling. Repeat with a retained graph, an interrupted download and a memory refusal. Verify the old graph stays usable and retries do not fetch the same verified file again. Record a successful automatic build separately from any manually seeded fixture.

## 2. Fix phone navigation and make apps easier to open

The seven administrator tabs occupied 417 CSS pixels. The bar had 375 pixels available at 390 wide and 345 at 360 wide. The last tab was partially or fully outside the visible bar. The household tablet screenshots use fewer tabs and do not show the same problem.

- Keep **Overview**, **Apps**, **Resources**, **Activity** and **More** on small administrator screens. Put Market, System and the existing All view in More. Keep direct links and search working. Leave household permissions unchanged.
- Keep the server name and status visible in a compact line outside Overview. On the phone Apps screen, the first View details action began at y=618. Collapse category and status filters behind one Filters control with an active count. Keep search visible.
- Put **Open** first for accessible running apps and **Set up** first for incomplete ones. Keep management and favorites secondary. A running private application may still require native setup. Never offer an inaccessible launch link.
- On desktop move Refresh applications beside the count, add space before the grid and align card actions. Keep the current desktop search width.

**Acceptance** — At 360 and 390 pixels, every primary tab and the unread badge fit without sideways scrolling. At 390 × 844 the first usable app action appears in the top half of the screen. No sticky bar obscures the last control or keyboard focus. Test long translated labels, 200% zoom and returning from a detail page with filters intact.

## 3. Reduce noise in Activity, System and the marketplace

- **Activity.** The live feed showed repeated routing failures and 16 unread items. Group repeated attempts by application and action, show the newest actionable result first and retain each timestamp and log. Distinguish unread notices from problems that still need attention. A successful retry should resolve the warning without deleting history.
- **Updates and backups.** The phone updates page was 3,008 pixels tall. Keep core updates separate from application updates. Lead with the installed version, available action, last check and failures. Collapse unchanged apps under a count. Bring the latest successful backup and verification date together. Keep the optional backup prompt, manual approval and full logs.
- **Marketplace.** On entry the page briefly showed “Catalog not loaded” and a disabled refresh button. The populated phone page reached 12,342 pixels. Distinguish loading, cached, empty and failed states. Keep cached results usable offline. Start with a short list and **Show more**, retaining filters and scroll position after a preview.
- **Library.** Lead with readable titles, size and availability. Keep archive filenames in details. Put removal in a secondary menu, preserving restoration and separate confirmation for permanent deletion.

**Acceptance** — Reproduce duplicate failures, a successful retry, a stale offline catalog, a missing catalog and an unavailable activity feed. Each condition gets one clear message and one useful action. Verify polling preserves focus, open logs, selections and unsaved form data.

## 4. Bring standalone tools into the same navigation pattern

PACE opened with a long blank form while the map opened directly into a dedicated tool. Keep the map canvas and current coverage shading. Give both pages a labeled return path, consistent page titles, focus styles and control spacing. Show saved PACE plans first. With none saved, offer **Create a plan** and keep the LAN privacy notice beside the form. Keep communication readiness distinct from verified radio contact.

**Acceptance** — Open both tools from Overview on a phone, return without losing context and confirm no duplicate navigation bars. Check empty and populated PACE states, household access, long device names, keyboard operation and offline use.

## Delivery and verification

Ship each section as a small independent change. Start with routing and the phone bar. Defer new themes, address search, POI indexing and home-screen installation to their existing workstreams.

| Check | Required evidence |
| --- | --- |
| Main journeys | Automated browser tests for setup, existing installs, retry, status transitions and household permissions |
| Responsive layout | Compare 360, 390, 768 and 1366 pixel widths. Verify portrait and landscape on a real phone before closing mobile work. |
| Appearance | Run the main flow in Overwatch Dark. Sample Overwatch, Outpost, Essential and Fortress in light and dark, compact density, system mode and forced colors. |
| Accessibility | Keyboard-only navigation, visible focus, readable status without color, labeled icon buttons and no repeated announcements from unchanged polling |
| Release decision | Keep browser fixtures, live appliance results and untested cases separate. Record remaining blockers before signing off. |
