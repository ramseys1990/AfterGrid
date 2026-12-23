# Roadmap

## Current status

- [2.0.2](https://github.com/ramseys1990/AfterGrid/releases/tag/v2.0.2) and updater 1.3.1 are published. The live upgrade from 2.0.1 stopped while staging the updater. The existing installation stayed online. The nested process reported only an exit code, so the original cause remains unconfirmed. Phase 3 is complete.

## Next release priority — simplify core updates

Keep the browser flow, optional backup, independent on-demand updater and offline recovery. Move routine builds to GitHub Actions. Leave installed apps running.

1. Build the portal and worker on AMD64 and ARM64. Test each pair on a clean native runner without source or network access inside the containers. Keep rehearsal artifacts private to the workflow where possible and expire them after one day. Preserve safe failure reasons across updater staging.
2. Publish approved pairs to GHCR by immutable digest. Bind the two digests to one release and platform. Check anonymous pulls and keep the existing offline archive path. Reuse the installed updater when compatible.
3. Replace local builds in normal preparation. Keep the previous pair available offline. Verify both new services and retained data before declaring success. Restore the previous pair on a failed health check. Keep source and module migrations separate and explicit.
4. Before switching the default, test real upgrades from supported v2 installations, a failed download before replacement, offline rollback, and an interrupted restart. Confirm app containers stay up. Document recovery for existing failed preparations without resetting them automatically.

## Milestone history

The entries below record progress at each milestone. Later closeouts supersede earlier pending items.

| Milestone | Scope | State |
|---|---|---|
| 0.1 | Core bootstrap, browser setup, local administrator and shared landing page | Initial implementation; runtime validation pending |
| 0.2 | Generic Compose worker, catalog, live job progress and lifecycle | Four lifecycle and batch wizard CI passed; shared dependency handling pending |
| 0.3 | Kiwix, Homebox, Grocy, Kopia independently installable | Four module lifecycles passed hosted CI; native setup and backup restoration remain pending |
| 0.4 | Household organization, ownership/location mapping, inventory reporting, stable QR links | Shared household directory, native discovery and admin location reports implemented; native API acceptance, family reporting and QR validation pending |
| 0.5 | Regional maps, downloads, offline routing | Local archive serving CI passed; regional extract manager implemented, validation pending. Styled offline viewer implemented; local graphical region selection and presets implemented; browser acceptance and routing next |
| 0.6 | Meshtastic, MeshCore, TAK, hardware/client setup | Planned |
| 0.7 | Kolibri, media, notes, PACE, content packs | Planned |
| 0.8 | Controlled manual and opt-in automatic updates, backup/restore | Planned |
| 0.9 | Phase 4: UI overhaul, four built-in themes, local theme extensibility and usability/accessibility acceptance | Production UI and a follow-up bundle deployed on CT115. Phone and desktop offline LAN acceptance passed. See the checklist for remaining verification. [Master checklist](UI_OVERHAUL.md) |
| 1.0 | Real disconnected operation and clean-machine recovery, documentation | Rehearsal documented. Representative disconnected CI and earlier Proxmox recovery passed. Fresh CT115 package restored successfully in a clean WAN-isolated Proxmox guest. Desktop LAN access and a new verified backup passed. Replacement phone LAN access also passed. WAN isolation across reboot and bare-metal recovery were confirmed by the operator. [Recovery rehearsal](RECOVERY.md#10-clean-target-rehearsal) |
| 1.1 (proposed) | Marketplace foundation and curated community themes | 6/6 M1 development items complete (6/28 marketplace total); PR #60 merged after exact-head core, UI and real GitHub smoke including optional refresh and isolated-network upgrade/restore. Release exit remains open: physical disconnected LAN, bare-metal and external-submission protection/actual external submission unverified. [Marketplace plan](MARKETPLACE.md) |
| 1.2 (proposed) | Curated offline content and map packs | M2 development complete, 6/6 (12/28 overall). Two ZIM packs and first map preset published; actual native acquisition, offline reading/map verification, Kopia package recovery and official Geofabrik download/offline Valhalla driving/walking/cycling passed. Provider connectivity remains intermittent; separate physical/release gates open. G1–G6 geographic discovery follow-on planned. [Marketplace plan](MARKETPLACE.md) |
| 1.3 (proposed) | Reviewed community Compose modules | M3 infrastructure 6/6 complete (18/28 Marketplace total); final extraction #142 merged after Core/UI/policy/native passed. Candidate-specific security and physical LAN release gate separately tracked in [#141](https://github.com/ramseys1990/AfterGrid/issues/141). No production approval. [Marketplace plan](MARKETPLACE.md) |
| 1.4 (proposed) | Curated collections and shared dependency review | M4 development 3/3 complete; #147 merged after Core/UI/policy and actual published collection native acceptance passed. [Collection plan](CURATED_COLLECTIONS.md). |
| 1.5 (proposed) | Theme Studio and declarative community creation tools | M5 development complete 3/3; #150 and Marketplace #23 merged after checks. [Marketplace plan](MARKETPLACE.md) |
| 1.6 (proposed) | Verified portable packages and disconnected distribution | M6 3/4 formally complete (27/28 Marketplace total); #163 merged after full Core/UI and actual independent no-WAN portal transfer, verified Kiwix install, ZIM/theme import, article reading, restart and cleanup passed. Native Kopia and disconnected recovery of imported resources passed #165; only designated physical LAN/USB acceptance is deferred ([#166](https://github.com/ramseys1990/AfterGrid/issues/166)). [Marketplace plan](MARKETPLACE.md) |

Basic data preservation and security start now. Full offline recovery and AI must not block functional module development. Additional candidates: file sharing, documents, power monitoring, weather stations, offline translation, local AI and optional inter-household synchronization.

## Upcoming UI and community ecosystem milestones — 2026-11-27

Operator-approved direction: one shared responsive frontend with household and administrator experiences, Overwatch tactical design as the first reference, and four selectable built-in themes (Outpost, Essential, Fortress, Overwatch) in light/dark/system mode. Use one validated versioned theme format for built-ins and future community themes. Local import/export, offline assets, accessibility, safe fallback and theme recovery are planned before 1.0; no arbitrary CSS/JS or mandatory identity changes. [Phase 4 UI overhaul master checklist (historical planning baseline)](UI_OVERHAUL.md) carries forward existing live UI observations.

After 1.0, build the [curated GitHub-hosted marketplace](MARKETPLACE.md) in six stages: M1 catalog/trust/cache and themes; M2 content and shared full-world map-pack discovery; M3 reviewed modules with restricted worker admission; M4 curated collections; M5 creation tools; M6 portable offline packages. A dedicated responsive Marketplace destination shares existing lifecycle, download and theme-management paths. The detailed plan contains first implementation slices and acceptance gates. Separate public [marketplace repository](https://github.com/ramseys1990/AfterGrid-Marketplace) created; theme-only source foundation, static GitHub catalog revision 2 with Expedition, and development core refresh/storefront/native installation merged; real-world acceptance pending. TUF/signing deferred to separate executable-module security review. Catalog refresh is optional and offline use independent; no automatic installs or broad host permissions. Reuse existing Compose, content and Kopia paths. Future milestone numbers are provisional, not release dates.

These are planning additions only. Preserve existing Phase 3/4 and release acceptance records; do not make marketplace availability a v1.0 release gate. Marketplace development implementation and hosted checks are recorded in the marketplace plan; actual appliance acceptance remains pending.

## Geographic discovery and regional packs — M2 follow-on

Operator-requested 2026-11-29: [G1–G6 plan and checklist](GEOGRAPHIC_DISCOVERY.md). Official Geofabrik lightweight/full geographic indexes, global searchable region hierarchy with offline cache, accessible world picker, editable Southeast/Northeast/Midwest/PNW and other regional presets, official combined extracts where appropriate, bounded native multi-region estimates/downloads and verified map/graph readiness. Use current native limits until measured capacity and recovery checks justify changes. Track separately from the existing marketplace master 28 items, after baseline M2 and before broad regional catalog rollout; no new v1.0 gate or service. G1–G6 verified (6/6 bounded development follow-on). Integrated geographic workflow #115 merged, full core lifecycle and production UI passed, including exact isolated native Kopia restores of retained maps and routing graph/source fixtures. Controlled native cross-boundary routing #112 passed. Independent provider acquisition, distinct offline map rendering and bounded native routing merge passed and merged (#116). Shared picker/overlap admission #118 and alias search #119 merged; official scope review found no exact combined-extract match. Graph/source identity #120 merged after native actual graph build and six offline routes passed. One fresh-index maps job failed at Geofabrik refresh; known-scope maps passed. G4 resource guidance #127 and G6 actual native acquired-pack recovery/interruption #126 plus legacy upgrade/import #128 merged and verified. Fresh provider refresh remains intermittent; #122 validated Marketplace snapshot fallback is merged, but the separate Marketplace publisher (#19) was retired in favor of the shipped index and local refresh/cache (#237). No public snapshot was published. The 32 MiB multi-source routing pilot and existing single-source caps remain in place. See geographic checklist for precise evidence; marketplace master remains 12/28.

### Offline map download flow

[Issue #241](https://github.com/ramseys1990/AfterGrid/issues/241) and [PR #242](https://github.com/ramseys1990/AfterGrid/pull/242) cover the location-first download flow. Choose a region or pack, select Maps, Routes, or Maps and routes, then review the automatic storage estimate and select Download. My Maps opens named verified maps at their recorded extent. The server continues a confirmed request after the browser closes. Advanced options include an optional build date and custom bounds.

Validated on code commit `a923e89`: [Core](https://github.com/ramseys1990/AfterGrid/actions/runs/47617978394), [desktop and mobile browser checks](https://github.com/ramseys1990/AfterGrid/actions/runs/47617978377), and [both native map jobs](https://github.com/ramseys1990/AfterGrid/actions/runs/47617978437), including real provider downloads, disconnected map rendering, and native restore. On a disposable draft instance in CT 115, Chrome searched for Liechtenstein, estimated and downloaded the 2.7 MiB archive with automatic build selection, then opened it from My Maps. The live routing pack passed on [the preceding code commit](https://github.com/ramseys1990/AfterGrid/actions/runs/47617488999). Geofabrik was intermittently unreachable from later runners. The combined request and its failure paths were exercised with browser and scheduler fixtures. A live combined request on CT 115 and physical phone input remain unverified. Release and deployment track separately.

### Future: larger official provider extracts (after G1–G6)

- [ ] **Capacity-aware large regional routing datasets — [issue #124](https://github.com/ramseys1990/AfterGrid/issues/124).** Operator approved support for all five official Geofabrik combined US extracts (US Midwest, US Northeast, US Pacific, US South and US West), and other larger provider-defined extracts when measured hardware capacity permits. Present these alongside, not as silent replacements for, editable AfterGrid packs; the live polygon review (run 46346584548) found no exact match across 45 comparisons. Use fresh native metadata, explicit download confirmation, validated source checksums, disk/peak-memory/build-time measurements, retained graph rollback and isolated Kopia restore. Increase the existing 2 GiB single-source or 32 MiB multi-source pilot limits only following separate measured acceptance. Keep low-resource defaults and smaller-region alternatives; no new service, automatic large downloads or claim of universal continent/world graph support. This is a future enhancement, not an additional G1–G6 or M2 release gate.

## Near-term post-v1.0.2 priorities — operator-approved 2026-12-02

1. **Complete:** release housekeeping and single-source version automation ([#196](https://github.com/ramseys1990/AfterGrid/issues/196)). One explicit patch/minor/major bump, matching changelog and generated draft, exact-main validation and separate publication approval. Keep the existing release workflow and do not add a release service.
2. **Complete:** UI consistency and usability polish ([#199](https://github.com/ramseys1990/AfterGrid/issues/199)). Audit the actual current portal and correct inconsistencies before introducing dashboard customization and notifications. See the [polish checklist](UI_OVERHAUL.md#post-release-ui-consistency-and-usability-polish). This is a focused refinement, not another redesign.
3. Continue the separately tracked optional usability enhancements below: dashboard customization, notification center, offline help, native module appearance and installable web experience. Marketplace physical acceptance, intermittent refresh investigation, community application security review and larger regional datasets remain independently tracked; do not block unrelated development on deferred hardware.

Release version numbers are selected according to actual changes and compatibility, not assigned in advance. Operator approved the v1.1.0 minor release target for accepted usability changes; release tracking #217. This does not certify the remaining Marketplace physical transfer, external submissions or upstream appearance follow-ups. Separate publication approval remains required.

Release housekeeping #196: #197 (dynamic release badge and maintainer instructions) and #200 (explicit SemVer preview/apply helper, Unreleased notes and general draft gate) merged. Both exact-head Core 47032792957/47032800585 and Production UI 47032792977/47032800645 passed; integrated main Core 47037708785 and UI 47037709196 passed. Existing v1.0.2 public release and approval unchanged. No new release published just to exercise bookkeeping; the next intentional release will exercise the generalized draft trigger end to end. UI #201–#205 merged after exact-head Core/UI validation, including #205 native retry 47037933588 (job 144189403135) success. Post-release polish #199 complete for the bounded representative audit; see UI_OVERHAUL.md for actual evidence and deferred exhaustive matrix/physical checks.

v1.1.0 release closeout: [v1.1.0](https://github.com/ramseys1990/AfterGrid/releases/tag/v1.1.0) published December 3, 2026 at 19:28 UTC, exact tested commit `ee88463b3178ca4e030618d3d729aaa1bb03aad9`. Candidate #219 Core 47153515702/47153551484 and UI 47153515837/47153551540 passed; exact-main Core 47160489000 and UI 47160488979 passed. Automatic draft 47166663790 generated evidence artifact 15755807997; explicit operator approval #220 merged as `bf3a209e89078b81bb63ce7a4948207260bb3da1`. Publication workflow 47185311101 verified uploaded asset checksum, evidence JSON, exact tag and non-draft status. Tag independently resolved through GitHub to the tested commit and tagged VERSION=1.1.0. Archive SHA-256 `937d419def67a7858f9fe0ed5c2f48067f50ee0f47f384f190bc8206a38295e7`; source SHA-256 `f0f9eaae43101db2923b389477784686e26c7f5b00fd0b3c1d87611e93d3cd22`. Release checklist #217 closed for this scoped release; physical shortcut #212, Marketplace physical transfer #166, upstream appearance #218 and broader U5 acceptance remain open. No live appliance deployment implied. The existing version-to-draft automation was exercised end to end without new services or manual draft creation.

## Optional usability enhancements — post-1.0

Operator-approved additions to the roadmap. These are separately tracked future enhancements, not new 1.0 gates; basic accessible navigation, favorites, truthful status, job progress, documentation and four core themes remain in Phase 4. Sequence the following alongside the proposed 1.1–1.6 marketplace releases according to dependencies and maintainer capacity, without assigning mandatory release dates.

- [x] **U1 — Personal dashboard customization (early post-1.0).** Allow each browser to choose, reorder and hide installed resource cards; keep search, reset/default layout and accessible keyboard alternatives to drag/drop. Respect guest/admin boundaries, core-only empty state and missing/uninstalled resources. Store non-sensitive preferences locally; no new identity service. Implemented and merged #206 (`24493da4bcb8330fc897e49d639655a9cc5d45f5`). Exact-head Core push 47089162134 and Production UI push 47089162092 / PR 47089171720 passed, including local preference persistence, reset, keyboard reorder and guest/favorite boundaries. Rendered mobile artifact 15710910405 reviewed. Other Core attempts failed external registry pulls (Grocy rate limit and Docker Hub HTTP 429), not a dashboard assertion; later dependent exact heads #207/#208 passed native checks before integration. No new server identity or database. Integrated-main checks remain required for release.
- [x] **U2 — Persistent notification center (early post-1.0).** Build on existing core/worker job records, surface downloads, installs, updates, backup and restore verification, failure explanations and relevant action links. Maintain bounded local history, read/unread state, deduplication, stale/unknown distinctions and administrator-only sensitive events. Do not add an external notification service, treat snapshots as verified restores, or replace authoritative job state. Prototype work may precede 1.0; durable event integration is not a new release gate. Merged #207 (`737c513999ceaa383471990295aa9fdadd13ebdc`) and #208 (`4052ef9baa51b976f7cb3f3bbe639785b4a2a050`): bounded recent job/download results, latest recorded map/routing results and session-only notices from explicit release checks/current core status. No independent event database; read markers only in browser storage, no invented historical events. Both exact heads passed Core (47111157885/47111172576 and 47111530314/47111542784) and Production UI (47111157867/47111172269 and 47111530440/47111542705); #207 initial native DokuWiki timeout passed retry. Combined main Core 47122886987 and UI 47122887029 passed. Accepted for the bounded shared record-based path; core update notices reflect authoritative current status, not a separate durable timeline.
- [x] **U3 — Offline help center (early post-1.0).** Bundle searchable plain-language local guides for setup, apps, content, maps, networking, updates, backup, troubleshooting and recovery, with version/source information. Reuse existing documentation and local assets; make core-only help available without WAN. No separate wiki or internet-only support dependency. Essential installation/recovery documentation remains part of 1.0. Merged #209 (`6cb68094b2e53f3c76337ebcc7d760a1ea575779`) after the combined notification/help exact head passed Core 47123223330/47123235583 and Production UI 47123223323/47123235509. Nine local guides, core-only offline search, setup/guest navigation, status-unavailable fallback and native container route exercised. Integrated main at `a203925c10232a9f562684e3474b8b8d4f0440` passed Core 47132361626 and Production UI 47132219450. Another same-head Core attempt 47132219625 failed published collection refresh HTTP 502 (not a help assertion); passing exact-head run supersedes the failed attempt. Accepted.
- [ ] **U4 — Home-screen / installable web app feasibility (after responsive shell acceptance).** Evaluate browser home-screen shortcuts and PWA installability on representative Android/iOS/desktop LAN clients. Secure-context and local HTTPS/trust requirements must be explicit; do not add mandatory TLS proxies, certificate authorities, public DNS, cloud accounts, or service workers that cache credentials, private API responses, stale admin actions or obsolete assets. Never imply that a home-screen shortcut gives access outside LAN. Proceed with full installability only if simple and safe; otherwise document ordinary browser shortcuts. Documentation-only #210 merged (`183cbab0f7ac5129ad98a1b841f51d2e6cf659a0`); exact-head Core 47114042123/47114050008 and UI 47114041889/47114050078 passed. Default path is ordinary native browser shortcuts; no extra infrastructure. Physical Android/iOS/desktop shortcut acceptance remains outstanding in [LAN access](LAN_ACCESS.md#u4-feasibility-and-acceptance), tracked by #212; not a blocker for unrelated software development.
- [ ] **U5 — Native module appearance (incremental, after core themes).** Inventory pinned upstream apps' documented supported branding, theme, logo or CSS settings and license/attribution constraints. Prefer native configuration that survives updates and backups; retain native authentication, security and accessibility. Where supported, provide manual or reviewed opt-in theme matching and reset. No unsupported injection, forks, proxy rewriting, or promise of universal styling. Test each module/version independently. Merged #211 (`a203925c10232a9f562684e3474b8b4b8d4f0440`), #213 (`10ae812b81ce9bec41941e31673afd50f4f037c8`) and #214 (`0bc841a188b951839b60137bd45beaf728397f83`). Native Grocy preference persistence/reset, Homebox browser theme/account sync/restart/reset and MeshMonitor palette persistence/reset with unchanged map settings passed. See [native appearance acceptance](NATIVE_APPEARANCE.md). Post-v1.1.0 Jellyfin native menu navigation, theme selection, same-browser restart persistence and reset passed exact-head Core push 47193941214 / PR 47193955511 and UI push 47193941213 / PR 47193955480; #215 merged as `e1abde7e364a29414b52f8889ae7dad69401e039`. The narrow picker issue #218 is resolved; browser-local preferences are not server backup data. DokuWiki retains upstream defaults. Broader visual, physical offline, accessibility and isolated preference restore remain outstanding. U5 native-setting software checks complete; broader physical/visual/accessibility/appearance-specific restore acceptance remains partial. No production theme integration or automatic synchronization.

Acceptance: each enhancement needs a focused PR, explicit scope, accessibility and offline checks, existing permission/lifecycle regression where relevant, and recorded actual evidence. No marketplace account, additional daemon or mandatory service is introduced. Prototype demonstrations do not mark these items accepted. Keep the Phase 3 and Phase 4 master checklists unchanged.

## Original installation test (completed in Phase 3)
Install the core in a clean Debian/Ubuntu guest. Open setup, create admin, log out/in, restart core, confirm account persists and only core is installed. Check multi-module selection, job progress and independent retries. Next: guided native setup and stable local URLs, then offline content and maps.

## Content manager
Initial admin catalog search and local storage inventory implemented. Native downloader, checksum checks, disk checks and indexing implemented. Next: validate real upstream metadata and transfer, verify native indexing and offline reader reload; then add safe removal and USB imports.

Local import/index, recoverable removal, restore and purge implemented; CI fixture test added. Next: live official catalog/Metalink transfer, offline reading validation, then households and regional maps.

Valhalla graph preparation and local route planner implemented; native smoke tests pending. Next: regional PBF acquisition and updates, saved waypoints/routes and GPX/KML.

Shared waypoints, saved geometry and GPX/KML exports implemented; CI pending. Next: regional PBF acquisition, GPX/KML import, address search and browser validation.

Bounded GPX/KML import implemented; address search, regional routing data acquisition and full disconnected browser acceptance remain pending.

Regional PBF acquisition implemented with initial region presets and safe replacement staging. Next: graph preparation/activation/rollback for staged data, place search, alternatives and disconnected browser acceptance.

Replacement graph preparation, activation and rollback implemented with two retained slots; CI pending. Repeated update slot retirement, offline address/place search, alternative routes and disconnected browser validation remain outstanding.

Offline point/address-node search and native route alternatives implemented. Full address geocoding, repeated slot retirement and browser offline acceptance remain outstanding; latest CI pending.

Repeatable routing updates implemented through inactive-slot archiving and alternating source/graph slots. Browser-level offline validation remains next.

Chromium browser acceptance test added with off-server HTTP(S) requests blocked. Physical disconnected LAN and server egress isolation plus styled vector labels remain separate acceptance gates.

Communications: optional MeshMonitor module for Meshtastic and MeshCore implemented using one native application; radio connection, native offline acceptance, serial/BLE bridge support and TAK remain outstanding.

Optional MicroTAK backend implemented with locked enrollment and native TLS. Native client acceptance, consolidated communications status and PACE planning remain outstanding.

Core communications dashboard, shared PACE plans and manual device checks implemented. Navigation browser acceptance passed with off-server browser requests blocked; native communications CI and physical device acceptance remain pending.

0.7: Kolibri education integration implemented; native provisioning and lifecycle CI pending. Mesh/TAK bridge evaluation documented, no automatic bridge enabled. Next: media and shared documents, then consolidated inventory, updates and offline recovery.

Offline media: Jellyfin module implemented with read-only original media and native account/library management. Previous communications and Kolibri lifecycle CI passed. Media CI pending; next shared notes/documents, consolidated reporting and recovery.

Shared notes and emergency documents: DokuWiki implemented as a native file-based wiki with local accounts, explicit LAN sharing and persistent storage. Jellyfin CI passed. Notes CI pending; next consolidated inventory reporting, controlled updates and offline recovery.

Consolidated inventory: administrator live overview across mapped Homebox and Grocy locations with independent ownership/storage filters, bounded pagination and explicit partial failures implemented. Unit and API tests added; CI and native authenticated acceptance pending. Next: preparedness content organization and controlled application updates.

Preparedness: shared LAN landing-page indicators for indexed knowledge, local map archives, prepared graph marker, saved plans, manual device checks and mapped locations; links to native apps with their existing permissions. Suggested content packs are explicit catalog search presets, not verified bundles or automatic downloads. Unit and browser tests added; CI pending. Next: controlled application updates and backup/recovery.

0.8: local Docker version visibility and administrator backup acknowledgment for manual updates implemented. Routing updates blocked until graph migration validation. CI pending. Next: registry checks against reviewed targets, backup verification, update policy and core/recovery workflow.

0.8.1: explicit administrator registry metadata check for reviewed image references, comparing remote image config digests with installed IDs; no layers pulled, no tag discovery or automatic updates. CI pending. Next: application backup coverage, native Kopia setup and verified pre-update snapshots.

0.8.2: core and module backup coverage plans, normalized Compose mount classification, consistency guidance and explicit missing worker state/image coverage implemented. No snapshots scheduled or verified. CI pending. Next: native Kopia repository and application-consistent snapshot workflow.

0.8.3: native Kopia authenticated connection status and explicit empty-local-repository creation via the serialized worker queue. CI pending, including disposable native initialization. Next: consistent snapshot execution and restore verification.

0.8.4: initial managed Grocy snapshot with clean shutdown check, bounded native Kopia CLI, completeness checks and prior-state restoration on ordinary failures. CI pending; actual restore verification and expansion to other apps remain next. Prior repository setup CI unit/build checks passed but browser dependency installation failed before smoke; rerun requested.

0.8.5: isolated Grocy restore verification and SQLite integrity/schema checks implemented; CI pending. Registry checks and backup source plans passed CI. Repository initialization reached connected status in CI but obsolete host marker assertion failed; replace with restart/reconnection and subsequent native snapshot/restore. Next: resolve any native lifecycle failures before expanding backup coverage.

0.8.5.1: correct native snapshot JSON compatibility (verbose statistics) and fail-closed diagnostics. CI 45481862223 passed unit/build checks, repository restart/reconnect and Grocy stop/restart, but failed snapshot confirmation. New CI pending. Do not expand coverage or enable unattended updates until the full Grocy workflow passes.

0.8.6: Grocy managed snapshot and isolated restore validated by CI 45482855682. Expand managed snapshots to Homebox and DokuWiki, with isolated SQLite or configuration/page checks and native disposable smoke coverage. Expanded CI pending. Worker secrets and core consistency remain next.

0.8.7: implement private online core SQLite export and native Kopia snapshot; clear active sessions in copy, check integrity, remove owned staging. CI pending. Core database restore verification and worker-state recovery next. Homebox/DokuWiki expanded CI still running at start of this slice.

0.8.8: previous expanded application backups and online core export passed CI 45485912415 / 45486710318. Add isolated core snapshot restoration with exact job marker, schema, administrator and absent session checks. CI pending. Next: worker-state consistent recovery export and verification, including generated secrets.

0.8.9: worker state and generated secret consistent export and encrypted Kopia snapshot implemented, no pending job replay, no new mounts, private staging cleanup; CI pending. Core isolated restoration workflow still running at start. Next verify worker export restoration and then expand remaining app coverage.

0.8.10: isolated worker-state restore, exact envelope SHA-256, job marker, database integrity and no pending replay checks; CI verifies original generated secret values without logging them. CI pending. Previous core restore and worker snapshot unit/build checks passed; native smoke still running at start of this slice. Next expand managed application coverage and plan clean-machine recovery.

0.8.11: standalone offline recovery preparation from validated core and worker exports; private reconstructed files, no live Docker writes, no overwrite. Unit tests pending. Remaining: application coverage, exact release/image capture, coordinated backup set and actual clean-machine startup.

0.8.12: expand managed maintenance-stop snapshots/isolated verification to MeshMonitor, MicroTAK, Kolibri and Jellyfin configuration. CI pending; avoid redundant Kopia registry pull in disposable integration. Core restore passed; worker export smoke milestone passed, full workflow blocked by Docker Hub rate limit. Worker restore and recovery preparation still require validation. Remaining content datasets and clean-machine recovery.

0.8.13: 0.8.11 CI passed (core/worker isolated recovery and offline preparation). Add managed snapshots for Kiwix, maps, routing and Jellyfin media, guarded portal content admission and exact native full-file read verification without duplicate restore staging. Expanded CI pending. Full content restore, download metadata and coordinated recovery set next.

0.8.14: native recovery inventory of exact snapshot IDs, job and verification evidence, worker envelope digest and manifest presence. Admin-only JSON download. Expanded application CI passed 45494302655; offline content CI running. Inventory is not atomic or a complete package. Next preserve download state and host/release metadata, then exact images and replacement installation.

0.8.15: extend core recovery export to stable download and regional metadata, validate on isolated restore, reconstruct during offline preparation, expose inclusion in inventory. Legacy snapshots remain supported and labeled. CI pending. Next host configuration, exact release/images and coordinated recovery sets.

0.8.16: host-only offline asset export of reviewed installed release and raw environment, exact existing container image IDs via docker image save, checksum manifest and verification. Native Docker fixture and unit tests pending. No data repository or recovery apply included. 0.8.14 inventory CI passed. Next no-pull image import/Compose recovery and coordinated recovery package.

0.8.17: explicit empty replacement-daemon image import, exact ID validation, recovery tags, no-pull overrides; pending CI. Correct routing verification dedup count mismatch; MicroTAK clean shutdown remains blocked. Prior 0.8.12/0.8.13/0.8.14/0.8.15 Core checks failed, even where other GitHub workflows passed. Next native clean-stop or application-native consistent export for TAK, replacement state application and offline startup.

0.8.18: core/worker replacement staging and explicit loopback-only core startup with exact local image overrides, ownership and no-pull/no-build. Unit fixtures pending; full replacement startup not yet validated. Routing read verification passed 45496581667. MicroTAK strict shutdown blocked; add exit diagnostics rather than accept unclean termination. Next application data placement, offline module image mappings and native disposable recovered-core startup.

0.8.19: independent native recovered-core startup acceptance before full application smoke; core-only portal/worker write guards and compatible image labels. Core checks 45496581667 passed archive fixture and routing milestone, failed MicroTAK. Next validate replacement acceptance, add optional data placement and offline module startup; TAK consistency remains blocked.

0.8.20: native application/content restore to new staged root, exact verified inventory/source mapping, read-only offline Kopia helper, restricted replacement placement and receipts. 0.8.19 disposable recovered-core startup acceptance passed 45500462447; full integration running. Next native data restoration fixture and no-pull module start. MicroTAK still blocked.

0.8.21: explicit no-pull optional module startup from a verified restoration receipt, exact image and guarded core, loopback/mount checks, readiness receipt; native Kiwix restoration fixture. Continue smoke after only the known TAK refusal/restart and require missing snapshot in inventory. Next worker offline lifecycle mapping, Kopia reconnection, recovery completion and full acceptance. CI pending.

0.8.22: stage selected started module offline image mappings and implement opt-in worker offline lifecycle admission and exact image override enforcement. Core-only protection stays active; no activation command yet. Next Kopia reconnect, controlled completion, native module recovery acceptance and full disconnected test. CI pending.

0.8.23: guided replacement command directly restores exact core/worker exports and selected app snapshots, prepares independent read-only Kopia working copy, guarded startup and offline policy; explicit restricted lifecycle activation after operator native checks. Native Kiwix fixture corrected: prior smoke purged archive before capture, so retain pinned fixture separately. 0.8.22 unit/core startup passed; latest native integration pending. TAK exit 143 still blocked. Remaining writable backup reconnection, coordinated capture, disconnected end-to-end acceptance and scheduling.

0.8.24: independent guided native recovery fixture for core/worker/Kiwix through real Kopia snapshots, exact local image startup, read-only reconnect, offline activation and lifecycle, unchanged source repository hashes. Prior 0.8.23 unit and recovered-core startup passed; full smoke running. No new runtime architecture; closeout acceptance pending.

0.8.25: guided native recovery step passed in Core checks 45503443558 (core/worker/Kiwix). Add explicit native writable working-copy reconnection before activation and reviewed offline backup admission with native status check. Extend fixture to prove new managed core snapshot/restore and original repo unchanged. CI pending. TAK and full disconnected acceptance remain open.

0.8.26: coordinated portable package assembly/verification/restore from quiescent source containers and selected verified snapshots, deterministic source/copy repository digest, native exact manifest presence, recorded omissions. Guided acceptance now packages the original stopped installation. 0.8.23 full Core checks passed 45502154482 except explicitly blocked TAK; 0.8.24 guided acceptance passed 45503443558. Latest package and writable-copy validation pending. Simultaneous system capture and disconnected acceptance remain outstanding.

Recovery closeout (0.8.26 development): add administrator-confirmed fresh capture coordinator using existing authenticated native snapshot/verification jobs, both media sources, exact snapshot and verification job IDs, concurrent-worker activity refusal and explicit MicroTAK exclusion. It publishes a new verified inventory; operator retains exclusive maintenance and explicitly stops source services before portable pack. No atomic capture or global write lock. Guided native fixture now exercises the coordinator. CI pending; next maintenance admission/handoff, MicroTAK disposition and disconnected acceptance.

Recovery closeout: persistent source portal maintenance serializes mutation admission in the supported single-process deployment, refuses active work on entry, permits only capture-owner backup jobs, seals exact inventory digest/selection, and requires explicit release. Host pack validates sealed handoff; stop/restart and native writer quiescence remain operator-controlled. Regression and guided native fixture updated; CI pending. Next MicroTAK consistency and disconnected replacement acceptance.


Recovery scope closeout: pinned MicroTAK 0.18.1 source review confirms lack of graceful signal handling and an incremental native mirror rather than an accepted consistent export. Formalize the exclusion in supported capture/package/restore paths, require explicit acknowledgment if its image is captured, report the blocker in inventory, and retain strict diagnostic shutdown checks. Module remains usable; all-application recovery remains open. CI pending. Continue host handoff and disconnected acceptance for supported modules independently.

Recovery closeout: MicroTAK data recovery is explicitly deferred with administrator agreement. Add exact-container source shutdown/restart journal, sealed package verification and combined create-package command; leave maintenance sealed until native readiness inspection. Prior maintenance milestone Core checks passed (45509589268). Latest host-handoff unit tests passed in run 45513229695; native end-to-end results pending. Add separate hosted network-none replacement daemon acceptance using actual archive import, recovered Kiwix and writable native backup verification. Physical clean-host/LAN acceptance and broader selected-module coverage remain separate.

Recovery acceptance evidence (0.8.26): Core checks run [45513492158](https://github.com/ramseys1990/AfterGrid/actions/runs/45513492158), commit d5d2572, passed Python regression, native image archive, recovered-core startup, guided native recovery, actual network-isolated empty-daemon replacement restore, private fixture cleanup and module Compose validation. The final general lifecycle smoke was still running at evidence capture. Representative automated recovery gate is passed; broader per-module and physical clean-host/LAN production acceptance remain separate. MicroTAK data recovery remains explicitly excluded. No additional recovery architecture changes are needed absent a confirmed failure; next development milestone is native Kopia scheduling and retention after reviewing the final lifecycle result.

Backup scheduling/retention first slice: read-only native Kopia effective policy inspection through reviewed source IDs and the administrator portal. Do not send arbitrary paths, action commands or raw policy objects. Native schedule settings do not prove managed execution; keep scheduling and retention writes disabled until application-consistent admission and recovery-point retention are validated. MicroTAK remains excluded. Regression and native guided assertions added; CI pending. Previous recovery general lifecycle still running, disconnected representative gate already passed.

Managed scheduling first execution slice: opt-in daily/weekly reviewed source schedules, existing portal mutation lock and worker jobs, native effective schedule conflict check, one due snapshot at a time, no missed-slot replay, durable dispatch claim and pause on failed/interrupted/uncertain job. No schedule restoration or auto-execution in recovery mode; reconfigure after acceptance. Core data schedule file is not included in recovery exports. Manual verification remains required; retention writes still disabled. CI pending. Earlier full lifecycle run 45513229695 passed; disconnected gate 45513492158 passed, final general lifecycle pending at review.

Scheduled verification slice: every successful newly scheduled snapshot gets a separate exact-source verification job, prioritized over new due captures. Persist source and verification job identities, pause on failure/unknown outcomes, do not retroactively mark older snapshot-only records verified. Existing isolated restore and full content-read checks are reused; successful scheduled private restore directories are removed, failed ones retained for inspection. Disposable native fixture exercises a due core schedule and verification. No automatic verification in recovery mode, no retention mutation yet. CI pending.

Full recovery workflow 45513492158 passed, including final lifecycle smoke. Native protected-capture slice: Kopia 0.23.1 pin-at-creation (post-capture pin edits rewrite manifest IDs); explicit per-source protected snapshot, native exact-ID pin readback, inventory pin status independent of verification, no scheduled pin accumulation or automatic unpin. Existing records not mutated. Native fixture and regressions pending CI; retention writes remain disabled.

Source-specific retention slice: bounded native count edits, confirmed administrator selection, idle queue, stale-policy guard, latest verified protected capture with exact native pin before/after, effective readback and no explicit expiration or global policy mutation. Protected history is not a substitute for independent recovery packages. Regression and disposable native core policy roundtrip added; CI pending. Next backup health and consolidated acceptance.

Backup health slice: consolidated administrator read-only view of native connectivity, exact recorded verification, latest failed/active attempts, latest protected capture, matching historical inventory/pin observations, managed schedule due/deferred/paused status and last retention attempt. No raw logs/secrets or new verification on refresh. Regression and guided fixture assertions added; native acceptance pending. Protected capture guided run 45516059881 passed; retention regression run 45516413300 passed. Next consolidated CI review and fixes before automatic updates.

### Backup management acceptance review — 2026-11-24

All eleven implementation components are present. Core checks
[45515542489](https://github.com/ramseys1990/AfterGrid/actions/runs/45515542489)
(scheduling), [45515829974](https://github.com/ramseys1990/AfterGrid/actions/runs/45515829974)
(exact verification), [45516059881](https://github.com/ramseys1990/AfterGrid/actions/runs/45516059881)
(protection), and [45516413300](https://github.com/ramseys1990/AfterGrid/actions/runs/45516413300)
(retention) each passed regression, guided native and disconnected acceptance
steps. General lifecycle completion was still pending at review.
The consolidated health commit 35a33b4 run
[45516790640](https://github.com/ramseys1990/AfterGrid/actions/runs/45516790640)
passed regression, syntax, Compose build and recovered-core startup; guided
native, disconnected and general lifecycle results were still pending.
Do not mark consolidated acceptance complete until its observed result is
available. No confirmed failure required a code change during this review.

The next development plan is recorded in [UPDATES.md](UPDATES.md):
begin with read-only eligibility and a guarded Kiwix pilot on reviewed
digest-pinned targets, fresh verified protected pre-update snapshots,
exact image identity and real readiness, then opt-in scheduling.
No automatic update implementation or enablement in this documentation slice.

Update pilot first slice: repository-owned Kiwix candidate is deliberately null; narrow digest-pinned reviewed transition and platform image identities, local and explicit online advisory eligibility reports, administrator interface, no auto-execution. Missing candidate, uncertain registry, recovery mode, unapproved starting point and busy or unhealthy service cannot authorize an update. Regression and guided fixture added. Consolidated backup run 45516790640 passed guided native acceptance; disconnected and general lifecycle still pending at review. Native policy full run 45515045817 passed.

Pre-update preparation slice: explicit reviewed Kiwix transition, recheck registry/local identity and prior image availability, hold content guard through pinned capture and exact full native read, record successful preparation evidence separately. No pull, update, image preservation tag or reusable authorization. Candidate remains null; positive native acceptance pending. Consolidated backup run 45516790640 passed guided and disconnected steps; general lifecycle still pending. Eligibility regression run 45517498810 passed.

Previous image preservation: private exact-ID Docker save archive, atomic publication, checksum and config identity checks, deduplication, free-space and size/time bounds. Preparation rechecks identity after save and records metadata. Native disposable Kiwix save/load fixture and regression added; CI pending. No automatic update, archive deletion or production restore endpoint. Preparation regressions passed in run 45517718162; full consolidated backup lifecycle still pending. Next guarded Compose execution and explicit recovery handling.

Guarded update execution: explicit admin-only Kiwix job with fresh verified pinned content and prior image archive, continuous guard, durable pre-recreation evidence, reviewed digest-pinned pull/config-ID check, Compose up without pull/build, actual readiness, exact resulting image and bounded native catalog sample comparison. Failure retains evidence and blocks subsequent guarded execution; rollback and positive native transition acceptance pending. Candidate remains null, no unattended execution. Previous archive regression run 45517996676 passed; scheduling/verification full runs 45515542489 and 45515829974 passed.

Reader update failure recovery: image-only rollback after failed recreation, unchanged Compose fingerprint, verified archive and native pin, exact local load/tag, persistent private no-pull Compose hold, installed image and catalog readback. Update remains failed and blocks further guarded updates. No hold-clear endpoint or database rollback. Disposable native helper fixture and regressions added, CI pending. Guarded update regression 45518465357 and previous archive guided native 45517996676 passed; protection full run 45516059881 passed. Next positive transition/rollback acceptance and explicit per-module preferences.

Update preference slice: private administrator-only Kiwix opt-in preference and recurring UTC admission window with explicit confirmation, no dispatch and separate activation required after acceptance. Regression and API tests added. Rollback regression 45518793704 passed; retention 45516413300 fully passed. Next consolidated update status and positive native transition acceptance, then gated scheduling.

Update health dashboard: read-only local reader/image status, candidate, rollback hold, separate guarded/manual/preparation history, sanitized recorded recovery evidence, preferences and UTC window. No registry or archive re-verification, no execution. Preference regression run 45519004578 passed; guarded update guided run 45518465357 passed (null-candidate rejection, not positive transition). Positive native transition, hold resolution and gated scheduler dispatch remain outstanding.


Acceptance follow-up: consolidated backup management run [45516790640](https://github.com/ramseys1990/AfterGrid/actions/runs/45516790640) fully passed, including disconnected replacement and general Compose lifecycle. Physical clean-host acceptance remains separate. Rollback and preference runs [45518793704](https://github.com/ramseys1990/AfterGrid/actions/runs/45518793704) and [45519004578](https://github.com/ramseys1990/AfterGrid/actions/runs/45519004578) failed during later guided Kiwix content snapshot (job 15), after the rollback helper assertions; root cause not confirmed. Bounded CI diagnostics added in bec6c3d, regression passed in [45519497041](https://github.com/ramseys1990/AfterGrid/actions/runs/45519497041), native result pending at review. Update health now explicitly reports unavailable local image evidence even when readiness is running; regression added. No automatic dispatch or approved candidate. Resolve guided snapshot failure before native positive transition and scheduler activation.


Snapshot regression follow-up: diagnostic [45519497041](https://github.com/ramseys1990/AfterGrid/actions/runs/45519497041) failed at guided content snapshot job 15, progress 1/3, category=snapshot file count. Kopia v0.23.1 generation statistics omit cached files from fileCount (snapshot/upload/upload.go); native snapshot verify calculates expected totals from the root directory summary (cli/command_snapshot_verify.go). Use the mandatory native directory summary for logical file count and bytes, retaining strict generation error/exclusion checks and rejecting incomplete, empty, malformed or error-bearing summaries. This does not bypass exact manifest readback or native 100% content verification. Regression tests added; existing guided rollback fixture repeats a protected snapshot then fresh capture. Native CI acceptance remains pending. No automatic dispatch enabled.


Update closeout: corrected snapshot run 45520288017 passed regression and guided native recovery; positive version transition run 45520349270 passed regression and guided native acceptance (Kiwix 3.8.1 to 3.8.2), disconnected acceptance pending at review. Explicit rollback-resolution job implemented c0c9739; native fixture now exercises it using synthetic failed-job evidence from a real restored reader. Existing scheduler gains disabled-by-release-gate dispatch, separate activation and durable one-attempt-per-window claim. Regression and native acceptance pending; production candidate remains null. Physical installation and actual injected native failed transition remain separate acceptance items.


### Installation readiness (next milestone)

Installer audit: add read-only preflight and reject conflicting local TCP listeners, Docker published portal ports, remote Docker contexts and existing AfterGrid containers/networks/volumes before source deployment. Preserve unrelated Docker projects. Explicitly export fixed installation root. Next: interrupted-install resume, first-run and port conflict handling for selected apps, clean Debian/Ubuntu and suitable Proxmox guest acceptance. Physical host checks remain unverified.


Installer CI repair: reconstruct from the previously passing baseline rather than editing a malformed duplicate shell block. Fresh installation now uses a nonblocking host lock and stages the complete source, token, data directories and configuration under /opt before publishing the root by same-filesystem rename. This addresses partial source publication, not failed Docker startup; explicit safe resume remains pending. Full recovery/update CI at f3b614e passed (45521056086).

Installer resume: preserve staged configuration and original token, require a root-owned pending marker and matching configuration hashes, verify the local Docker context and existing core project labels, and reuse the same core-only Compose startup. No fresh install over existing data; no resume of completed or unmarked installations. Regression tests added, live startup acceptance pending. Fixed preflight test mock for single-argument Docker commands under nounset.

First-run wizard: persist submitted selection before worker admission; an ambiguous response survives refresh/restart and permits only the same selection replay. Worker checks existing batch token before catalog validation; definitive rejection allows correction. Initial selection remains optional and credentials are not returned. Failed latest install jobs offer individual retry using the existing Compose path. Tests added; browser acceptance pending.

Installation progress: persistent latest install outcome for each reviewed application (independent of 30-job activity limit); administrator-only summary, actual stage counters and individual retry controls. No synthetic byte-progress percentage or readiness claim. Tests added. Near the end of this phase, audit each module’s native authentication and first-time account workflow: ordinary LAN users should not need SSH or port forwarding. Prefer supported anonymous read-only access for appropriate shared content, native authenticated access for sensitive/admin data, and supported secure browser onboarding from the portal. Keep native security intact; no mandatory external identity service or blanket authentication bypass. Include phone/desktop LAN acceptance and explicitly document any exceptional hardware or native setup requirement.

Application port preflight: before an install pulls images, derive all published host ports/protocols from normalized reviewed Compose configuration and compare against running Docker container publications. Ignore same-module containers so independent retries work; conservatively treat matching port/protocol across bind addresses as conflicts. Show bounded conflict details in the persistent installation summary. No unrelated workloads stopped or removed. Docker remains the final authority for non-Docker listeners, host-network services and races; no host namespace access added. Unit tests added; native acceptance pending. Prior persistent-install-summary run 45535479965 passed Python, guided recovery and disconnected recovery at review.

Core updating: host-only candidate preparation added. Exact reviewed commit and archive checksum, unchanged Compose/module scope, isolated builds and prior image identity report. Activation deliberately unavailable until verified consistent state backups, maintenance and rollback tests are implemented.

Core update backup evidence: reuse the existing sealed core-only recovery maintenance flow, native Kopia protected snapshots and isolated verification. Host read-only evidence check validates freshness, inventory identity, exact job records and current native pins; activation remains unavailable. Candidate preparation regression passed in run 45536543583; this new integration awaits CI.

Core update prior image retention: exact prior image tags and Docker save archive, image configuration digest verification and full archive checksum; generate fixed no-pull candidate/prior image overrides without running Compose. Unit fixture added. CI run 45536730899 passed Python and recovered-core startup but was blocked by GHCR rate limit before guided native test. Bounded retries added for reviewed CI pulls. Activation and state rollback are still gated.

Core update durable maintenance claim and read-only activation gate: bind candidate plan to sealed inventory; persist updating phase across restart, prevent portal mutations and release, verify prior archive and fixed overrides plus live Kopia evidence. Host cancellation permitted only before any activation journal with original healthy containers. Local stopped-service checkpoint and actual activation/rollback still pending. Prior image-retention regression passed (45537261548); native acceptance underway.

Core updating scope clarification: only portal and worker may stop; independent application projects and shared network stay running. Added internal stopped-state checkpoint archive validation and disposable guided CI coverage checking Kiwix accessibility and unchanged Kopia/Kiwix container identities through the core outage. Production activation and restoration remain disabled pending verification and transaction work. Prior maintenance regression passed in run 45537919688.

Core updating: journaled disposable core replacement trial on private checkpoint copies, fixed no-pull Compose scope, exact prior-state return on success or probe failure. Native fixture uses local image IDs under candidate tags; regression covers injected probe failure. No production activation or promotion. Prior stopped-checkpoint Python tests passed (45538588061); native acceptance still pending at review.

Core updating: stopped-state native guided acceptance passed in run 45538588061 (independent Kiwix/Kopia availability). Prior candidate replacement Python regression passed (45539031965). Added distinct local candidate image IDs, successful and intentionally failed native trial probes, candidate source digest binding, and read-only journal inspection. Production promotion/crash recovery remains pending; new native tests await CI.

Core update validation: run 45539031965 passed guided native same-image replacement and return; run 45539341662 passed Python and outage checkpoint but distinct fixture failed startup. Removed fixture entrypoint override and explicitly compare runtime configuration. Added interrupted disposable trial reconciliation, abrupt-process-exit native scenario and foreign-container rejection regression. New validation pending. Production activation remains gated.

Core updating: added digest-checked, restart-reconcilable same-filesystem source transition, retaining old and new trees. Disposable successful-trial promotion now tests canonical data mounts and default Compose image tags, source identity, and recreation persistence while optional applications remain online. Failed canonical promotion remains held for manual inspection; production data restoration and browser handoff remain gated. Corrected distinct-image CI still underway (45539975376).

Core updating: added disposable canonical startup/probe failure rollback of both state locations, source and exact prior images; retain failed core and worker state for inspection. Native fixture simulates schema changes in both databases and checks their removal after rollback, plus Kiwix/Kopia uptime. Corrected reused trial directory for promotion. Latest promotion Python regressions passed (45540158265); broader native acceptance and new rollback tests pending. Production activation and interrupted canonical rollback reconciliation remain disabled.

Core update closeout evidence: guided native distinct-image success/failure/interruption passed (45539975376). Permanent-promotion run 45540158265 passed Python but hit the duplicate fixture directory fixed in 856a9f1; latest canonical rollback Python regression passed (45540553164), native still running. Added admin-only read-only update status, safe terminal disposable promotion/rollback hold finalization and tests. Release remains gated on native canonical rollback/promotion and interrupted restoration plus production execution/handoff. Do not mark one-click updating shipped.

Core update closeout: dashboard Python regression passed (45541062798), canonical rollback Python regression passed (45540553164), native runs still underway at review. Added resumable core rename and worker quarantine phases plus scoped disposable canonical restore resume and unit fixture. Mid-worker restore and prior-startup reconciliation still need native acceptance. Do not mark production updating shipped.


## Phase 3 closeout baseline — appliance-first

Full CI passed on commits 856a9f1 (45540553164), 0070483 (45541062798), and b010d7c (45541686525): Python regression, guided native recovery including canonical promotion and schema rollback, disconnected replacement archive acceptance, and Compose lifecycle. Kiwix and Kopia remained available during scoped core operations in guided CI. These are disposable tests with local fixture images, not a released production updater or real-machine acceptance.

The next deliverable is a manually approved, single-action core update for a reviewed release, using the existing Compose/Kopia workflow. Do not expand the automatic update system, add a new permanent service, or implement speculative recovery frameworks. Verify the existing restore resume behavior, authorize a fixed host-side execution/handoff and test an actual release build before exposing the update action. The current status UI is read-only. Rare ambiguous failures may remain safely held with a clear documented recovery procedure rather than requiring automatic repair of every possible state. Then move to non-destructive uninstall/reinstall, LAN first-run and module authentication, followed by clean-host acceptance. Treat an SSH-only setup workflow as a usability gap, not a successful end-user design.


## Phase 3 master checklist — installation and deployment

Current: **13 of 13 checklist items complete**. Phase 3 closed after the approved-release browser update pilot on 2026-11-28. Phase 4 UI implementation is next. Bare-metal verification remains explicitly deferred by the operator.

| # | Checklist item | Implementation status | Real-machine acceptance |
|---|---|---|---|
| 1 | Installer audit | Complete | Fresh Ubuntu 24.04 guest install passed through healthy core/worker and LAN setup page |
| 2 | Read-only installation preflight | Complete | Passed on fresh Ubuntu 24.04 unprivileged Proxmox guest |
| 3 | Existing Docker workload protection | Complete | Worker and four app IDs/start times unchanged during scoped test core rebuild; deliberate conflicting fixture preserved; existing shared-host coverage remains partial |
| 4 | Interrupted installation recovery | Complete | CT116: real failed startup, interrupted resume and successful resume passed after Docker inspection fix; browser setup and guest reboot persistence also passed |
| 5 | First-run setup improvements | Complete | CT115 and CT116 administrator setup/logout/login passed; CT116 core-only choice, account and session survived guest reboot |
| 6 | Application selection validation | Complete | Four-app wizard batch passed; independent Kiwix retry completed as job #12 after resolved port conflict |
| 7 | Installation progress reporting | Complete | Real per-app Compose activity and completed-stage summaries observed; failed summary persisted after refresh |
| 8 | Application port conflict handling | Complete | Real occupied-port rejection passed before image pull; error and retry survived refresh; Retry job #12 completed; native retained article reopened |
| 9 | AfterGrid core updating | Complete — approved-release browser pilot | CT115 prepared exact release 5c3af2915bb92627be21824690c41d28021b8e53, protected and verified both recovery sources, completed detached trial and canonical promotion, reconnected with the existing administrator session and released maintenance. Exact source digest and account/session/first-run state passed. Independent application image/start/state identities matched and the retained Kiwix article reloaded during execution. Native rollback/interruption evidence remains as recorded below. |
| 10 | Safe uninstall and reinstall | Complete | Selected optional-app dashboard uninstall/reinstall and documented exact-image core/worker removal/reinstall passed; data and independent apps preserved. Exceptional recovery retains its own overrides |
| 11 | LAN deployment validation | Complete — fixed-address baseline | Original and recovered portal/article passed desktop and user-observed physical phone; recovered guest WAN-loss and reboot passed. Homebox/Grocy browser setup, authenticated native LAN journeys and populated backups passed; user-observed physical-phone Homebox QR opening passed; stable hostname configuration regression passed; optional IP-change continuity not verified |
| 12 | Module authentication and simplified onboarding | Complete | Homebox/Grocy setup, LAN journeys, phone QR and populated native restored startup passed; PR #3 merged. Jellyfin private browser setup, native LAN login, consistent backup and isolated restored startup passed on CT115; PR #9 validation recorded below. Kolibri private browser account/policy/cleanup, consistent snapshot and isolated restore checks passed; native LAN guest access and administrator login also passed after explicit sharing approval. DokuWiki private account/policy setup, consistent snapshot and isolated restore checks passed; approved LAN access refuses anonymous reading. Native authenticated LAN editing and populated restored startup also passed; MeshMonitor shared-origin first login, anonymous refusal, administrator access, logout and lifecycle passed in the disposable pinned-image test; physical radio hardware remains outside this gate |
| 13 | System requirements and clean-host acceptance | Complete — selected-module guest baseline; bare metal deferred | CT116 empty-daemon offline package restore, six exact images, selected native state, new backup/restore, LAN and reboot passed on 2 cores/1 GiB; Populated native restored startup passed on CT115; 60-request and 45-second/1,030-request exercises passed across CT115/116. Larger datasets/peak sizing and bare-metal verification deferred from the closeout baseline |

The test guest is disposable, but acceptance must preserve installed application data unless a distinct test explicitly calls for deletion. Keep all infrastructure changes confined to the designated guest. Retain native application permissions, use Compose and Kopia, and defer the major UI overhaul until the approach to 1.0.


### Phase 3 closeout acceptance — scope freeze

The operator requested a rapid closeout and UI overhaul next. Reuse existing acceptance evidence, do not repeat whole-system tests for unaffected components, and do not introduce additional services or features.

| Row | Minimum remaining acceptance |
|---|---|
| 9 | Closed on 2026-11-28. Approved CT115 browser preparation, protected backups and isolated restoration, sealed inventory, confirmed detached update, authenticated reconnection and maintenance completion passed. Release-specific approval remains required for future targets. The installed target offers no further approved release. |
| 11 | Existing LAN, physical-phone Homebox QR, WAN-loss and reboot evidence supports the normal fixed-address deployment. PR #17 covers stable hostname configuration. A router-reserved IP is the simple baseline; optional hostname continuity after an address change is deferred rather than described as verified. |
| 12 | Closed. Corrected PR #16 head `85f3ffd` passed [Core checks 46105198095](https://github.com/ramseys1990/AfterGrid/actions/runs/46105198095), including the native shared-origin login, anonymous user-administration refusal and logout assertions, and merged as `f4ca0a7`. The focused check did not use a physical radio. |
| 13 | Existing two-core/1 GiB selected recovered deployment, 60-request and 1,030-request exercises, reboot and backup/restore evidence support a limited baseline. PR #18 supplies a bounded resource probe. Defer larger content, routing build, media and bare-metal sizing; do not describe that baseline as a universal minimum. |

Scope reduction does not certify an untested production update, hostname-change continuity or universal sizing. Rows 11 and 13 are accepted at the existing evidenced baseline by the operator's Phase 3 scope decision. Optional IP-change continuity, larger workloads and bare-metal acceptance remain explicitly deferred. The reviewed core update pilot passed as recorded below. Preserve its recovery evidence and require exact approval for future releases. Phase 4 UI implementation may now proceed.

### Approved browser update and Phase 3 completion — 2026-11-28

The operator approved the single-release CT115 pilot. A preserved standard baseline replaced the retained development overrides for core/worker. Original source, configuration and exact prior image references remain retained under `/root/aftergrid-browser-pilot/`. Independent container image/start/state identities matched before and after baseline provisioning.

The exact target `5c3af2915bb92627be21824690c41d28021b8e53` passed browser preparation after two observed compatibility corrections, merged in PRs #25 and #26. Private Docker/Buildx metadata now uses the existing writable temporary filesystem. OCI rollback archive verification accepts the exact expected descriptor only after verifying its metadata chain to the archived configuration. The corrected OCI check passed against the actual retained worker archive. The revised regression suite passed **297 tests, 1 skipped** on Linux. The skipped production-staging test requires root ownership.

The administrator browser completed protected core snapshot 82, isolated verification 83, protected worker snapshot 84, isolated verification 85 and recovery inventory 86. The browser sealed the inventory and explicitly confirmed installation. The detached executor completed the isolated trial, canonical promotion and terminal reconciliation with durable outcome `promoted`. The prepared candidate digest was `4025144995b4a42e190a6bea4432b2f3cc026069f354ad113a5b74a1b8d544ed`.

Post-update checks confirmed both core services healthy, exact installed source digest `641e7a5ae8dca71258067d3bc0f7adc4ce4ff9fd522d196c9bc01d73cbb1e581`, matching administrator/session/first-run table digests, and matching pre-existing independent container image/start/state identities. The retained Medicine LibreTexts article reloaded in its native Kiwix viewer during the transaction. The browser reconnected with the existing administrator session, displayed the installed result, completed Finish maintenance, then reloaded with Sign out available. The durable maintenance marker was absent afterward.

Native browser confirmations required operator clicks because automated acceptance stalled in Edge. The initial failed preparation container and candidate remain retained for inspection. The private final receipt is `/root/aftergrid-browser-pilot/live-update-acceptance.json`. The installed target has the default disabled release policy and offers no subsequent approved release. This completes the manually approved single-release journey. Future targets need exact release approval. Existing native failure/rollback/interrupted-restore evidence is retained without repeating unrelated whole-system tests.

**Phase 3 is complete at 13/13.** Bare-metal, larger workloads, optional address-change continuity and physical radio acceptance retain their existing deferrals. Proceed with the already planned Phase 4 UI overhaul.

### Exact browser-update pilot preparation — 2026-11-27

The selected target remains merge `5c3af2915bb92627be21824690c41d28021b8e53`. Its GitHub archive independently downloaded in the development workspace and CT115 has SHA-256 `4c823acf93393ade0e91364c9df2f8c21260e1142ccd289b426904dc872abdc3`; the updater's extracted reviewed-source digest is `641e7a5ae8dca71258067d3bc0f7adc4ce4ff9fd522d196c9bc01d73cbb1e581`. CT115's Compose and all module Compose files match the target. Ten module README/metadata files differ from its older installed sources; these and the retained core/worker development overrides must be reconciled in a preserved standard baseline before preparation admission. CT116 still holds the accepted restricted recovery installation and was inspected only.

Both exact target images built on CT115. The opt-in isolated startup fixture initially failed its stale two-module native-setup assertion after healthy startup. Correcting that fixture to expect Homebox, Grocy, Jellyfin, Kolibri and DokuWiki passed source/image identity, health, first-run and anonymous administration refusal, with network none, no published ports or Docker socket. Its receipt records `source_built_boot: true` and `installed_unchanged: true`; all pre-existing container image/start/state identities were preserved. Test-only fixture correction does not alter the target's extracted source or digests.

A focused check of real candidate builds inside the preparation container then reproduced `mkdir /root/.docker: read-only file system`. This browser-specific boundary was not exercised by the prior host builds. `build_candidate` now supplies private temporary Docker/Buildx client state under the existing writable temporary filesystem and removes it after success or failure. The root filesystem and installation remain read-only; no credential mount, permanent service or expanded write permission is added. The exact corrected helper bytes (SHA-256 `54bcbba7fd56e420c6336b05dca6f03b34fffda67c996b928f92a8fe02462f4f`) built both target images successfully inside the original restricted preparation boundary. The helper was mounted read-only for this focused check; it was not deployed to the installed worker.

The revised tree passed **295 tests, 1 skipped** locally on Linux; the skip requires root-owned production staging. Added API checks cover administrator/origin/confirmation requirements, changed or unfinished candidate refusal, a durable claim before dispatch, retained maintenance after a rejected dispatch, and authenticated reconnection without permitting release of an unresolved hold. Focused updater tests passed **56 tests, 1 skipped**. The broader hosted native suite was not repeated for this focused correction.

Private source, image and native test receipts are retained under `/root/aftergrid-browser-pilot/` on CT115. A separate staged pilot worker compiles only the exact target and both digests; it is not installed or running. Repository policy remains disabled with an empty approval list. The next action requires approval to deploy that fixed single-release pilot baseline on CT115, preserve the current source/images/data, then use browser preparation, protected verified backups, explicit update confirmation, reconnection and terminal maintenance completion. Only core/worker may restart; independent apps and CT116 must remain unchanged. This preparation does not close row 9: Phase 3 remains **12/13 complete** until the approved live browser journey passes.

### Real Proxmox installation evidence — 2026-11-24

Tested source: `ebbb27c0566bb085bbcff16f005b9553385a83bb`.
Fresh Ubuntu 24.04 amd64 unprivileged guest, nesting enabled, 4 cores,
4 GiB RAM, 512 MiB swap and 100 GiB root disk. The initial guest had
blank static IPv4 settings; selecting DHCP provided its private LAN address
and default route. No unrelated guests or workloads were modified.

- Installed missing curl/CA prerequisites from Ubuntu packages.
- The pinned installer `--check` passed without Docker installed and
  automatically selected the guest's private address and port 8080.
- Installed the pinned source using `AFTERGRID_REF`; Docker Engine
  29.10.1 and Compose 5.8.0 came from Docker's official Ubuntu repository.
- Both locally built core and worker started healthy. `docker ps -a`
  showed only those two containers; no optional modules were installed.
- The private LAN `/health` endpoint returned `{"status":"ok"}`.
  The initial-install pending marker was absent after success.
- The connected desktop browser rendered the first-run setup form at
  the printed LAN URL. No SSH tunnel, custom DNS or proxy was needed.
- One idle `docker stats --no-stream` sample reported core 38.73 MiB and
  worker 52.25 MiB. This is a point-in-time core-only observation, not a
  system requirement or full appliance resource certification.

At the initial evidence capture, administrator creation and subsequent journeys
were still pending. The follow-up evidence below supersedes that pending status
where an observed result is recorded. Production core update activation remains
gated; the implementation checklist stays at **8/13**. No new architecture or
authentication service was added.


### Live acceptance follow-up — 2026-11-25

The initial installation used `ebbb27c`. Two observed downloader failures were
fixed and tested on the same designated disposable guest:

- `04213f8`: official Metalink metadata requests now use Kiwix's canonical
  `lb.download.kiwix.org` endpoint directly. Arbitrary metadata redirects remain
  blocked. The previous origin returned HTTP 301.
- `c71095a`: native curl retries an unavailable selected mirror once using
  `mirror.download.kiwix.org`, with the same resume, HTTPS, size and SHA-256
  checks. The selected mirror's TLS connection timed out; the official primary
  was reachable from the same container.

The downloader suite passed **7 tests on Linux** in a disposable container.
A Windows run could not execute the hard-link filesystem tests under its
sandbox; it is not evidence of a complete Windows pass. Only the portal was
rebuilt for the test patches using normal Compose. Exact worker and four
application container IDs and native start times were unchanged during the
second rebuild. This development patch exercise does not release production
core update activation.

| Journey | Observed result | Remaining limit |
|---|---|---|
| Administrator setup | Operator created the account; logout/login passed | Other native application accounts are separate |
| Guest access | Signed-out portal remained accessible and administrative controls were hidden | Broader authorization/CSRF testing remains separate |
| Core restart | Administrator session and unsubmitted first-run wizard survived a portal-only restart; worker stayed up | Interrupted initial installation/resume not yet exercised on this guest |
| Optional selection | Selected Kiwix, Homebox, Grocy and Kopia in the browser; four separate install jobs completed | Other optional modules were not installed |
| Install feedback | Actual Compose stages/output and persistent per-app summaries observed | No synthetic transfer progress or configuration-readiness claim |
| Live content | Official catalog search found a 2.5 MiB JavaScript Docs archive; normal queue downloaded, verified and indexed it after the fixes | Technical sample content, not an accepted preparedness collection |
| Native reader | Kiwix reloaded the library and served the archive and a local article without a login | Other native applications still require their supported setup |
| Kopia initialization | New encrypted repository initialized at the configured local test destination | This same-disk test repository is not independent disaster protection |
| Core recovery | Consistent core export/snapshot and isolated restore/application-data check succeeded | No live database replacement or full clean-machine recovery performed |
| Worker recovery | Worker-state snapshot and isolated export/database/generated-secret verification succeeded | No claim that every application dataset has been restored |
| Scoped WAN loss | Temporary unreachable IPv4 routes blocked default/public-DNS egress; no IPv6 default existed. External hostname and public-IP requests from core failed; LAN health, signed-out portal and a newly opened/reloaded Kiwix article worked | Browser device itself retained WAN; no physical whole-LAN disconnection or off-server browser-request block was tested |
| Network cleanup | Removed both temporary routes; private guest routing and an official HTTPS metadata request worked again | No unrelated host or guest networking changed |
| Kiwix removal | Browser uninstall completed; native Docker listing showed the reader removed; the retained ZIM matched its pre-removal SHA-256 | Reinstallation and post-reinstall reader opening remain unverified |
| Port conflict | A labeled disposable fixture occupied the reader port. Install job #11 failed at application-port preflight with the exact 8081/tcp conflict; error and individual retry persisted after browser refresh | No unrelated workload was stopped to resolve the conflict |
| Conflict cleanup/retry | Verified the fixture label and stopped only that auto-removing test fixture; accepted “Retry Kiwix using existing data?” | Retry completion was not observed before local browser controls became unavailable |

No new native account was provisioned for Homebox or Grocy, no authentication
was bypassed, and no SSH tunnel was introduced. Their current loopback-only
first-run instructions are a confirmed appliance-usability gap. Kopia's native
UI also remained local-only; the browser portal drove its tested repository
and managed snapshot actions.

#### Resume the live run

1. Inspect the submitted Kiwix retry; do not submit a duplicate blindly. Confirm
   successful installation, unchanged retained archive hash/library and
   anonymous article reopening. Keep core and other application data intact.
2. Exercise the selected application's backup/restore and data-preserving
   lifecycle, then address Homebox/Grocy native browser onboarding using
   supported upstream setup and permissions. Record any credential-entry
   handoff separately from product usability.
3. Continue interrupted-install/resume, full appliance preservation,
   phone/desktop LAN, remaining selected-module and clean-machine acceptance.
   Keep production core activation gated and defer the major UI overhaul.


### Live browser continuation — 2026-11-25

- Kiwix's previously submitted retry completed as job #12; the installation summary shows four completed selected applications. Reloading the retained JavaScript Docs globalThis article rendered its content from the native LAN reader without a login. This does not repeat the archive checksum comparison or prove physical disconnection.
- Kiwix managed content snapshot succeeded. The subsequent content-verify job succeeded with “Native content read verification passed; restore not tested”. File restoration and recovered native startup remain separate gates.
- Homebox consistent snapshot was accepted and observed running at “Check repository and application”. Completion, return to prior state and isolated restore verification are pending; inspect the existing job before retrying.
- Production core activation remains gated. Implementation baseline remains 8/13.

#### UI overhaul observations — deferred

| Observed issue | Proposed later improvement |
|---|---|
| Browser-native confirmation dialogs repeatedly coincide with Windows browser-control URL-confidence stops. The address remains visible in the browser inventory/accessibility tree; root cause is not confirmed. | Replace JavaScript confirm/alert dialogs with accessible in-page modals that retain the action, application, consequences and explicit confirm/cancel buttons. Preserve all existing server-side authorization and operation guards. Include keyboard focus, Escape/cancel and focus return. |
| Status refreshes collapse expanded application backup details and hide controls being used. | Preserve expanded sections, focus and scroll position across status updates. |
| Administration is one long page; narrow cards wrap setup text and push actions far below headings. | Group administration by task and give native setup/progress a clear dedicated view. |
| A generic “Failed to fetch” alert appeared without identifying the failed operation or recovery action. | Associate errors with their operation and provide a concrete next step. |
| Homebox/Grocy are running but their initial setup instructions require SSH forwarding. | Resolve supported secure browser onboarding as functional Phase 3 work; do not count an installed container as completed onboarding. |
| Snapshot creation continues to display its historical “verification pending” message after a separate verification succeeds. | Show linked current snapshot and verification evidence while preserving accurate historical job outcomes. |

These observations do not authorize bypassing native application security or the browser tool's policy checks. Live verification takes priority over visual redesign.


### Selected-module backup acceptance — 2026-11-25

| Live journey | Observed result | Remaining limit |
|---|---|---|
| Homebox consistent snapshot | Managed snapshot succeeded; portal subsequently showed running | Native account and representative user inventory have not been created |
| Homebox isolated restore | verify-snapshot succeeded: isolated restore and application data check passed | Not a live data replacement or native recovered-startup test |
| Grocy consistent snapshot | Managed snapshot succeeded; portal subsequently showed running | Native onboarding and representative stock/recipe data remain untested |
| Grocy isolated restore | verify-snapshot succeeded: isolated restore and application data check passed | Not a live data replacement or native recovered-startup test |
| Recovery inventory | Job #19 succeeded; output reported 5 of 13 reviewed sources present | Not atomic or a complete recovery package; no off-server copy claimed |
| Backup health | Connected filesystem repository; five latest captures have recorded verification: core, worker, Homebox, Grocy and Kiwix content; zero need review, zero schedules due | Repository remains the local same-disk test destination; optional absent sources are not verified |
| Kiwix restart | Independent restart job succeeded; a fresh reader tab rendered the retained globalThis article from the native LAN URL | No new archive-hash comparison or physical disconnection test in this slice |

The user confirmed Homebox's restore dialog. A dedicated browser tab subsequently
allowed Grocy confirmation handling through the browser's dialog API; intermittent
focus/click timeouts still occurred, but the exact existing jobs were inspected
before any further submission. Do not infer a failed operation from a browser
timeout or blindly duplicate it.

Additional deferred UI issue: inventory output counts 13 reviewed sources while
backup health counts 12 and separately lists TAK as excluded. Make the denominator
and exclusion rules explicit, and distinguish uninstalled optional sources from
missing protection for installed applications.

Phase 3 remains 8/13 implemented. Native Homebox/Grocy onboarding is blocked by
loopback-only initial setup instructions; browser onboarding must be resolved
without SSH tunnels before LAN usability can pass. Physical phone/LAN,
interrupted installer/resume, full-appliance preserving uninstall/reinstall,
representative native application data, bare-metal/clean-machine recovery and
reviewed production core update/handoff remain open. Production core activation
is still gated.


### Lifecycle and recoverable content acceptance — 2026-11-25

- Homebox stop and start jobs both succeeded; the application returned to running.
- Grocy stop and start jobs both succeeded. The native effective Kopia policy read succeeded for application/grocy (latest 10, hourly 48, daily 7, weekly 4, monthly 24, annual 3). No retention policy was changed.
- Browser removal of the JavaScript Docs ZIM moved it into Removed archives and left no active local ZIM entry. Restore returned the same named 2.5 MiB archive to indexed status. A fresh native reader tab rendered the globalThis article afterward. Permanent deletion was not used. This is recoverable local removal/restore, not Kopia file restoration or a new full-file hash comparison.
- A temporary 390-by-844 desktop viewport rendered stacked portal application cards; measured page width was 375 CSS pixels and viewport width 390, with no horizontal page overflow at that observation. The viewport override was reset. Physical phone/LAN access and all responsive states remain unverified.
- Resource inspection could not proceed because the existing Proxmox tab displayed an expired login session. No hypervisor or guest configuration was changed.

UI follow-up: the stopped Homebox/Grocy cards expose both Start and Install, plus Stop, leaving the distinction unclear for an ordinary user. Prefer actions appropriate to current installed/running state and clear explanations where reinstall is needed. Native browser confirmation handling worked through the dedicated browser dialog API, though click/focus timeout reports still required inspecting actual job admission.

Native setup remains a functional blocker: both current module READMEs still require SSH forwarding before initial LAN sharing. Do not mark module onboarding complete based on snapshot/lifecycle checks. Phase 3 remains 8/13; production core activation remains gated.


### Real guest resource and native reinstall acceptance — 2026-11-25

Proxmox sign-in was restored. All following shell checks ran in the embedded
console of guest 115, hostname aftergrid, under /opt/aftergrid.

- Point-in-time guest sample: 4096 MiB memory total, 268 MiB used, 3827 MiB available; 85 MiB swap allocated out of 512 MiB. Memory PSI some/full averages were 0.00 for 10/60/300 seconds. This does not measure current swap-in/out or certify minimum requirements. Filesystem used 3.6 GiB with approximately 90 GiB available.
- Six selected containers were up. Docker memory samples: core 47.68 MiB, worker 96.84 MiB, Kiwix 9.188 MiB, Kopia 48.03 MiB, Grocy 28.54 MiB, Homebox 17.64 MiB. These are samples after the preceding tests, not load/peak measurements.
- Homebox was cleanly stopped through the portal, then its native database SHA-256 recorded. Browser uninstall succeeded and removed its container. The retained database passed sha256sum -c. Browser reinstall succeeded as job #27, native container health returned healthy, loopback HTTP returned 200, and the database still matched the original stopped-state hash.
- Grocy underwent the same stopped-baseline/uninstall/reinstall journey. Its retained native database passed the original SHA-256 check after removal and after reinstall. Native HTTP returned 302 and following the native redirect returned 200.
- For each application's uninstall and reinstall, exact IDs and StartedAt values for the other five AfterGrid containers matched their respective pre-test baseline. No unrelated container was changed.
- Both native databases remain initial/pre-onboarding databases. No representative inventory, user-account continuity, QR scan or browser-native account creation is claimed.

Additional UI follow-up: application status can briefly show the prior state or
“starting or unhealthy” after a completed lifecycle job. Installation summaries
correctly describe historical attempts but need clearer separation from current
operational state. Use job completion together with refreshed native readiness;
do not infer current readiness from the historical installation summary alone.

Core/full-appliance preservation, interrupted initial installation, phone/native
onboarding and clean-machine recovery remain open. Phase 3 stays 8/13 and
production core activation remains gated.


### Scoped core recreation and installed-host guards — 2026-11-25

- Captured optional application container IDs/StartedAt values and exact core/worker image IDs.
- Removed only the core and worker containers using the existing core Compose project, without removing volumes or networks. All four optional applications remained running. A fresh native Kiwix browser tab rendered the retained article during the core outage.
- Recreated only core/worker with --no-build --pull never and waited for native health. Both returned healthy. Exact core/worker image IDs matched the pre-test baseline; optional app IDs and start times were unchanged.
- Reloaded the portal: existing administrator session survived, installation records included Homebox job #27 and Grocy job #30, restored content metadata remained present, and backup health reconnected to the filesystem repository with all five prior verification records.
- The installed script's --check refused the existing /opt/aftergrid root with exit 1; --resume refused the completed installation because no unfinished marker existed, also exit 1. Configuration checksum checks passed and all six container identities/start times were unchanged afterward.
- These are current-image container removal/recreation and safe refusal tests, not a new release activation, an interrupted fresh install, deletion/recovery of persistent data or full clean-machine installation. Production activation remains gated.

UI follow-up: lifecycle and recovery status messages can remain “queued” after
the activity job succeeds; correlate messages with their jobs and replace them
with terminal results. Recovery health evidence must remain explicit about
historical verification versus live protection.

Physical-phone LAN acceptance has been requested separately. No result is
assumed. Native account onboarding remains blocked by SSH-only setup; genuine
fresh-install failure/resume and clean-machine recovery still need isolated
acceptance. Phase 3 implementation baseline remains 8/13.


### Kopia reinstall and physical-phone confirmation — 2026-11-25

- Stopped Kopia through the portal with no active backup job, then recorded SHA-256 for all 29 existing files under its repository and configuration directories.
- Browser uninstall completed and removed the Kopia container. All 29 retained files passed the original checksum list.
- Browser reinstall completed and the existing filesystem repository reconnected. All 29 prior files still passed their checksum list. Exact IDs and start times for the other five containers were unchanged.
- A new Kiwix content-verify job then succeeded against the prior managed encrypted snapshot: native content read verification passed. This confirms post-reinstall access to retained encrypted backup content, not a full restore or independent disaster backup.
- The user explicitly reported that a physical phone on the same LAN opened both the portal and a Kiwix article successfully. This is user-observed evidence, distinct from the earlier desktop viewport simulation.

Remaining live gates: secure Homebox/Grocy browser onboarding and populated
native user journeys; genuine failed fresh-install/resume on a separate empty
environment; full clean-host recovery and resource/load/bare-metal acceptance;
reviewed production core activation/handoff. Current-image core recreation and
all four selected optional application removal/reinstall have now been exercised
individually with data-preservation evidence. No persistent volumes, application
data or unrelated workloads were deleted.


### Additional acceptance guest authorized and created — 2026-11-25

The user explicitly authorized one additional disposable LXC for interrupted
installation and clean-host testing. ID 116 was absent from the live inventory
and selected by Proxmox's creation wizard. Created aftergrid-acceptance from the
existing Ubuntu 24.04 amd64 template: 2 cores, 1024 MiB RAM, 512 MiB swap,
20 GiB local-lvm root disk, unprivileged mode, nesting, vmbr0 and IPv4 DHCP.
Creation and start tasks both returned OK. Guest hostname and DHCP address
192.168.4.73 were verified in its console. No Docker executable or existing
/opt/aftergrid root was present.

Initial package preparation stalled because inherited host DNS pointed to
Tailscale resolvers inaccessible from the fresh guest. Set explicit DNS only
for CT116 (8.8.8.8 and 1.1.1.1), preserved the guest's prior resolv.conf, and
applied matching nameservers inside that guest. Resolution and official Ubuntu
package metadata downloads then worked. Host DNS, CT115 and unrelated workloads
were not modified. Package preparation is not installer acceptance.

Next test: run pinned unmodified installer preflight, inject a temporary
port-8080 listener only after the installer publishes its pending installation,
observe real Compose startup failure, remove only that fixture and resume.
Compare preserved configuration and setup-token hashes without recording token
values. Genuine failed-start/resume and clean-host recovery remain pending.


### Failed fresh install and interrupted resume — 2026-11-25

On the explicitly authorized disposable CT116 (Ubuntu 24.04, 2 cores, 1 GiB RAM), the pinned cfb0f3e installer passed read-only preflight before Docker or /opt/aftergrid existed. A temporary host listener admitted only after pending installation publication forced a real Compose portal-port binding failure. The installer returned 1 and retained the pending marker, configuration and original setup token. The fixture was removed without modifying unrelated workloads.

The first resume exposed a real defect: Docker 29.10.1 rejects the installer's negative label filter with invalid filter 'label!'. The correction reads supported project/port fields and excludes only the already validated core project. Regression coverage checks own-core exclusion, labeled and unlabeled foreign conflicts, native listeners, unexpected project/root/service/configuration labels and inspection failure. The regression fails against the original script; bash syntax validation and all 8 installer tests pass on native Linux. Windows Bash was unavailable and is not passing test evidence.

With the patched installer from caa13a1b209944e3018df85a374007f4dfb5100c:

- A disposable foreign Docker fixture publishing 8080 was refused with the expected conflict message and exit 1. The installer did not stop it. After checking its acceptance label, only that fixture was removed. Configuration/token hashes stayed unchanged.
- A real resume interrupted by SIGINT timeout returned 124 after entering the Docker build/start phase. The pending marker and all three original hashes remained intact.
- Normal --resume returned 0, cleared the pending marker, and left only core and worker containers, both healthy. The original .env, compose.yaml and one-time setup-token hashes all passed. Native LAN health returned {"status":"ok"}.

This closes the failed-start/interrupted-resume runtime gate for the corrected installer on this guest. Source core/worker remain the pinned cfb0f3e release with the focused installer correction applied; this is not a production updater activation or full clean-host recovery. Native logs and exit receipts remain under /root/aftergrid-* in CT116; token values are not recorded here.

The browser client blocked navigation to http://192.168.4.73:8080/ with ERR_BLOCKED_BY_CLIENT, so fresh administrator setup, browser wizard and guest reboot persistence are still pending. Server health alone does not close these browser journeys. CT115 and unrelated workloads were not modified by this slice. Phase 3 implementation baseline remains 8/13; production core activation stays gated. Existing deferred UI observations, including replacing browser-native confirmations with accessible in-page modals, remain on the later overhaul list.


### Fresh browser setup and guest reboot — 2026-11-25

The browser setup page at CT116's normal LAN URL became readable despite the earlier navigation error. No browser restriction was changed or bypassed. The original preserved token created a disposable administrator and named the server AfterGrid acceptance. Logout returned to the signed-out portal with administrative controls hidden; normal administrator login succeeded. Selected Skip for now with no optional applications installed.

Rebooted only CT116 using its native OS. The changed boot ID confirmed an actual reboot. Core and worker automatically returned healthy, native LAN health returned OK, and the browser reloaded the named portal with its administrator session intact. Administration was visible and the dismissed first-run wizard remained absent. Only core and worker containers existed after reboot. This passes core-only first-run and guest reboot persistence on this Ubuntu/Proxmox configuration, not full clean-machine recovery or minimum-resource certification.

Installer fix and regression/evidence changes were merged through PR #1, squash commit 49ce77898c84b95a35ed2a86f4a9253f911b248d. Eight installer regression tests passed on native Linux before merge; hosted checks were still running at merge and are not claimed passed. Phase 3 remains 8/13 implemented, with open items 9–13 as summarized above.

UI observation: a successful sign-out briefly displayed Administrator login required on the shared portal. Make intentional sign-out a neutral confirmation and prevent background administrative requests from producing a misleading authentication error. This joins the deferred modal/status/layout improvements; major redesign remains deferred.


### Real empty-daemon recovery and recovered LAN acceptance — 2026-11-25

Source CT115 was captured using existing guarded native jobs for Grocy, Homebox, Kiwix content, core and worker, with fresh verification and sealed inventory (source jobs #35–45). All selected app databases were still initial/pre-onboarding data; no populated stock, QR or native account continuity is claimed. The first combined create-package attempt refused a mistyped repository password and restored the original containers. After inspecting the seal, source state and installed release, the same sealed inventory was packaged successfully through pack_and_resume with the saved credential. All six source container IDs were unchanged, native health returned OK, a fresh browser article rendered, and maintenance was explicitly released.

- Preserved CT116's previous /opt/aftergrid, Docker and containerd state under /root/acceptance-before-recovery. The active replacement daemon had zero images, containers and volumes before restoration; only built-in Docker networks existed. No pruning or data deletion was needed.
- Copied the private package with native Proxmox transfer. The source, host transfer and CT116 archive SHA-256 values matched. All package checks passed before restore.
- Running utilities from inside the copied package initially created Python __pycache__ files, and asset verification correctly refused that modified file set before image import. Preserved the rejected copy, re-extracted the original archive and used matching external recovery utilities with python3 -B. No manifest/hash checks were relaxed. Document this prerequisite clearly.
- CT116 had an unreachable IPv4 default route plus an explicit public DNS-route block, with no IPv6 default. External public-IP connectivity failed before restore. Actual Docker archive import loaded all six exact captured images; there was no image-reuse shortcut, pull or build.
- restore-package returned 0. Core/worker, Kopia, Grocy, Homebox and Kiwix started from the recovered state. Native Homebox and Grocy HTTP returned 200. The restored ZIM matched the source full-file SHA-256, and native HTTP returned the expected globalThis article.
- Raw secret-file hashes differed because reconstruction rewrites JSON formatting. Canonical comparisons proved the original Homebox pepper and both Kopia credential values were unchanged; no secret values are recorded here.
- Original AfterGrid administrator login succeeded on the guarded replacement. The initial read-only independent repository connected. Lifecycle was correctly refused before activation. Opted into writes only on the independent working copy, then enabled restricted offline mode.
- On CT116, Kiwix stop/start jobs #44/#45 and a new managed core snapshot plus isolated restore verification #46/#47 all succeeded. Update, new install and download submissions were refused with HTTP 409. The original package still verified unchanged.
- Host public-IP curl failed with exit 7 and a socket connection from the recovered core returned errno 113 while the isolation routes were active. This is guest-scoped WAN isolation; the hypervisor, LAN and browser device were not physically disconnected.
- Manually restored the assigned private LAN address in the recovered .env and recreated only core/worker through the fixed recovery Compose overrides with no pulls/builds. Browser login using the original administrator passed. Browser Kiwix stop/start reapplied its LAN binding; a fresh native browser tab rendered the restored article at CT116's LAN URL. Homebox/Grocy/Kopia stayed loopback-only.
- Removed only the two temporary isolation routes, then rebooted CT116. Changed boot ID, all six exact running image IDs, package checksums, portal health, browser administrator-session persistence and reader reload passed after reboot. No claim of WAN-isolated boot is made after route cleanup.
- The user explicitly reported that a physical phone on the same LAN opened both the recovered portal and a Kiwix article successfully.

Point-in-time post-recovery sample on CT116: 1024 MiB RAM total, 291 used, 732 available; 84 MiB swap allocated of 512. Memory PSI some 10/60/300 averages 0.00/0.09/0.13 and full 0.00/0.09/0.10. Root disk used 5.6 GiB with 13 GiB available, including preserved baseline, duplicate test archives and rejected package copy. These are observations, not minimum/peak/load certification.

Private recovery inputs and receipts remain in CT115/CT116 and the native transfer location on the host. Source CT115 is online and unsealed. CT116 now runs the recovered restricted-offline installation at its own LAN address, with temporary isolation routes removed and the original acceptance installation preserved. No unrelated workload was changed. MicroTAK was not installed or selected. This passes the real selected-module empty-daemon recovery drill on this Proxmox guest; populated native-account/inventory journeys, bare-metal acceptance and a released normal-mode recovery handoff remain separate. Phase 3 implementation stays 8/13; production core activation remains gated.

Additional UI/workflow findings: recovery errors hide the failing phase/cause; the CLI needs clear credential/input versus Docker/repository failure guidance without leaking secrets. Recovery utilities must stay outside the immutable package, or suppress bytecode writes. Recovery's safe loopback-first start still requires an advanced manual LAN handoff. Restricted recovery shows uninstalled/unmapped modules as unavailable and still offers some actions that admission later refuses; explain the recovery mode and show usable controls. These join the deferred modal/status/layout list. Secure Homebox/Grocy browser onboarding is the next functional blocker, before visual redesign.


### Edge continuation and recovered worker backup — 2026-11-26

Continued against the recovered restricted-offline CT116 portal at its existing LAN address. Normal administrator login passed in Edge. Kiwix's library, JavaScript reference index and retained globalThis article rendered in a fresh tab without native-reader login. No guest routing, application sharing, credentials or container lifecycle was changed in this slice.

- Live backup health reported a connected filesystem repository and one worker review item: the restored interrupted snapshot job #43. The prior successful worker snapshot/verification remained historical evidence.
- A new managed worker-state snapshot, job #50, succeeded on the recovered working repository. Isolated worker restoration and application-data verification, job #51, succeeded against the latest successful capture.
- Fresh recovery inventory job #52 succeeded. Refreshed backup health showed five of twelve reviewed sources with recorded verification and zero needing review. Worker evidence linked capture #50 to verification #51 and inventory #52, with matching inventory present and no pin present. Managed schedules remain disabled/deferred in recovery mode. This is current working-repository evidence, not independent disaster protection or a new portable package.
- The portal still reports Homebox and Grocy running but unavailable from the browser, with SSH-forwarding setup instructions. Their native account and populated inventory journeys remain blocked. Share On LAN was not used before native security setup.
- Core update status still explicitly states activation is not released. No updater was activated. No unrelated guest or workload was modified.

Phase 3 remains **8/13 implemented**; this checkpoint adds recovered-worker runtime evidence without closing items 9–13. Next functional work is supported secure Homebox/Grocy onboarding through the browser, followed by representative inventory/recipe/QR journeys and backup verification of that populated state. The restricted recovered installation must not be mistaken for a normal-mode onboarding environment.


### Browser onboarding development handoff — 2026-11-26

Draft [PR #3](https://github.com/ramseys1990/AfterGrid/pull/3) implements private Homebox/Grocy browser account setup through fixed native APIs while keeping their ports local-only. The candidate is installed only as a scoped development portal overlay on CT115; runtime source is `0d0c4e7a9c218cfe80b65fd3d877352c7fd4e185`. All 51 native-setup/core tests passed in isolated Linux testing, and a real native Grocy administrator login probe passed without changing its password. Core-only Compose recreation returned healthy; the worker and all four optional applications retained exact container IDs and start times. Edge preserved the portal administrator session and rendered both setup forms.

The operator must now enter/save native passwords and submit the Homebox creation and Grocy default-password replacement forms. No native account-change success is claimed yet. Then verify account results before explicit LAN sharing, populated inventory/recipe/QR journeys and fresh backup/restore checks. Keep the draft open pending those results. CT116 and production updater activation remain unchanged; Phase 3 is still **8/13 implemented**. Detailed candidate evidence and preserved development baseline/override locations are recorded in the PR's roadmap changes.


### Native account setup and configured-state backups — 2026-11-26

The operator completed both native account forms on CT115. Edge showed Native account login verified for Homebox and Grocy. Homebox used the local account identifier prefilled by the setup page; Grocy's successful setup flow includes verified new native admin login and explicit rejection of the former default password. No account passwords are recorded here. This passes the candidate's native browser setup submissions, not the separate native application LAN-login or populated inventory journeys.

- Homebox managed snapshot #46 succeeded after account creation; isolated restore verification #48 succeeded against that latest successful snapshot.
- Grocy managed snapshot #47 succeeded after password replacement; isolated restore verification #49 succeeded against that latest successful snapshot.
- Refreshed source-guest backup health showed a connected filesystem repository, five of twelve reviewed sources with latest-capture verification and zero needing review. The application verification details linked #46/#48 and #47/#49 respectively. This is same-disk working-repository evidence, not independent disaster protection or a replacement of live application files.
- Native JavaScript confirmation dialogs caused browser-control timeouts. Existing job state was inspected before retrying. Edge's native controls allowed the intended confirmation and job completion; no duplicate snapshot success is assumed from a timeout.

Explicit LAN-sharing approval was requested for Homebox port 8082 and Grocy port 8083 and is still pending at this checkpoint. Neither sharing action was submitted. The operator supplied disposable credentials for subsequent native login, but their values are omitted from repository evidence. Next: obtain the pending access-change confirmation, share the two apps through the existing worker, verify native login and closed Homebox registration, then populate representative equipment/stock/recipes and verify fresh backups. CT116 and production updater activation are unchanged. Phase 3 remains **8/13 implemented**; [PR #3](https://github.com/ramseys1990/AfterGrid/pull/3) remains draft for continuing live acceptance.


### Populated native LAN journeys and restore inspection — 2026-11-26

The operator explicitly approved both application LAN bindings and completed the portal sharing actions after browser-control confirmation failures. Both share jobs succeeded. Native Homebox login on port 8082 and Grocy login on port 8083 passed. Homebox visibly reported Registration Disabled. Existing application authentication remains enabled.

- Homebox: created Acceptance storage and its Acceptance lantern equipment record, quantity 1, asset ID 000-010. Reload retained the parent, item and quantity. The rendered Page URL QR encodes the correct native LAN item URL. Physical-phone scanning and hostname-stable printed labels remain unverified; the current QR uses the guest IP.
- Grocy: created Acceptance pantry, Acceptance rice and a three-pack purchase due 2027-11-26; consumed one pack and verified two remaining. Created Acceptance rice meal with a one-pack ingredient, and the recipe correctly reported enough stock. Reload retained the recipe and two-pack availability. Early automation submissions failed because native quantity conversion had not received keyboard events; no successful duplicate purchases occurred. Triggering the native quantity control resolved the test input issue without a product change.
- New source captures succeeded: Homebox #52, Grocy #53 and worker #54. Exact-source isolated verification jobs #55/#56/#57 succeeded. Successful exact-source checks intentionally remove their private verification directories, so separate latest-snapshot verification #58/#59 retained inspectable copies. Logs confirmed the same Homebox and Grocy snapshot IDs as #55/#56.
- Read-only SQL inspection of those private restored copies confirmed Homebox storage and lantern records (quantity 1), Grocy pantry and rice records, stock amount 2 with the expected due date, recipe name and ingredient tuple (recipe 1, product 1, amount 1). Live data was not replaced. Native application startup from these populated restored copies has not been tested.
- Both native applications remained authenticated after backup stop/start and browser reload. This is application-consistent backup and populated isolated-restore evidence on the same-disk working repository, not an independent disaster backup or a new portable recovery drill.

Next acceptance: scan the open Homebox item QR with a physical phone on the same LAN, confirm native login/item access, and review stable hostname provisioning before printed-label acceptance. Review/integrate PR #3 and address its review feedback before treating the development overlay as a released workflow. CT116 remains unchanged and restricted; production core activation stays gated. Phase 3 remains **8/13 implemented** with the broader open criteria preserved.


### Physical-phone Homebox QR confirmation — 2026-11-26

After requesting the Homebox account email, the operator explicitly confirmed that scanning the open item QR on a physical phone opened Acceptance lantern. This closes the user-observed phone QR-opening gate for the current LAN item URL. The QR uses the guest IP; stable hostname provisioning and printed-label continuity across address changes remain unverified. No broader phase completion or populated replacement-app startup is implied. Phase 3 remains **8/13 implemented**; production core activation stays gated. Next: review PR #3 feedback and integration, then stable label addressing and the remaining recovery/resource acceptance criteria.


### Native inventory browser setup candidate — 2026-11-26

Implemented a focused browser onboarding candidate on branch `feat/native-inventory-browser-setup` (runtime code `0d0c4e7a9c218cfe80b65fd3d877352c7fd4e185`). AfterGrid administrators can create/verify a Homebox native account and replace Grocy's default password or verify an existing native admin. Requests use fixed native endpoints, bounded transient credentials, native login checks and session cleanup. Passwords do not enter worker jobs or portal storage. Sharing remains a separate explicit action; no new proxy, daemon, identity service or database was added. Recovery restrictions, administrator authentication, same-origin checks and maintenance admission stay active.

- Ten native HTTP client tests passed on Windows; the full portal suite could not import Linux-only `fcntl` there and is not claimed passed on Windows.
- On CT115, an isolated container running the existing core image plus candidate source passed all **51 native-setup/core tests** on Linux, with three read-only pytest cache warnings. Two earlier recovery test fixtures incorrectly enrolled an administrator after enabling recovery restrictions; they were corrected to enroll before enabling the guards.
- A real Grocy login probe exposed absolute same-origin redirects. The candidate accepts only the exact native success/invalid-login locations without following redirects. The corrected client verified the installed native admin login and logged out; the default password was not changed by that probe.
- Preserved the original core source files and image, captured worker/optional-app IDs and start times, and built a development overlay from the exact installed core image without pulls or network access during build. Recreated only core via Compose with no dependencies, no build and no pull. Native health returned OK; exact worker, Homebox, Grocy, Kopia and Kiwix identities/start times were unchanged.
- Edge retained its AfterGrid administrator session after the portal recreation. Both native setup pages rendered through the existing LAN portal origin; the cards expose Set up native account instead of SSH-forwarding instructions for these two apps.

Follow-up results recorded above supersede the original pending status: both operator account submissions, explicit LAN sharing, native login, populated journeys, isolated restore inspection and physical-phone QR opening passed. CT116 remains unchanged in restricted recovery mode. This scoped development patch is not a released production updater activation; Phase 3 stays **8/13 implemented** until its acceptance conditions are met.

The source guest's baseline and receipts are retained under `/root/aftergrid-native-setup-original` and `/root/aftergrid-native-setup-*`. Its development Compose image override is `/root/aftergrid-native-setup-override.json`; the original image is retained as `aftergrid-native-baseline:20261126`. Preserve these when continuing or rolling back this candidate.



### Onboarding review follow-up — 2026-11-26

The native HTTP test server now derives its absolute redirect from its loopback listener rather than an incoming Host header, resolving the response-splitting review finding without changing production code. All ten native HTTP-client tests passed on Windows after this correction. The earlier 51-test Linux run remains evidence for the unchanged production implementation; Linux portal tests were not rerun for this fixture-only correction. Native onboarding is ready for integration review; Phase 3 production updater, whole-appliance reinstall, stable addressing and resource/platform gates remain open.


### Phase 3 continuation: integrated onboarding and appliance runtime — 2026-11-26

Merged PR #3 as `ba7a6639ffd403fe0c94991c34a515c80774f12b` after the native fixture header correction and ten passing HTTP-client tests. This integrates the reviewed browser onboarding code into main; the live CT115 image remains the previously tested development overlay, not a production core-updater deployment. Hosted results for the final merge are not assumed.

**Populated native restored startup.** Copied the retained Homebox #58 and Grocy #59 restored data to new private directories on CT115. Started temporary containers from each exact installed native image with network none, no published ports and only the copied data mounts. Homebox returned native HTTP 200 and retained Acceptance storage/lantern quantities. Grocy returned its normal redirect at root; after correcting the probe to follow that local redirect, the native login page returned 200, and the copied stock amount 2, recipe and one-pack ingredient remained correct after startup. No login to the restored copies or portable cross-host recovery of this newly populated state is claimed. Both temporary containers are stopped; private copies remain under /root/aftergrid-populated-native-20261126. Source Homebox/Grocy remained running at their earlier start times.

**Core removal and reinstall.** With no pending worker jobs or recovery hold, captured exact installed core/worker image IDs in a private Compose override. Used scoped Compose stop and rm for only core and worker; no volume removal, network removal, image pull, source build or global down. Persistent-file hashes across the core bind and worker-state volume matched after removal. Recreated both services from their exact local images with no dependencies/build/pull and waited for native health. Both container IDs changed as expected and both were healthy. All four optional application IDs and start times were identical, with applications running. The browser portal retained its administrator session and activity/install history; native Homebox/Grocy records remained visible. Receipts are retained under /root/aftergrid-core-reinstall-20261126 and its adjacent log. Early fixture syntax/mount-admission failures occurred before stopping services; they are not product failures. This passes the underlying removal/recreation/data-preservation operation, not a released one-command appliance uninstall/reinstall workflow.

**Bounded concurrency/resource evidence.** Six concurrent workers made 60 total LAN requests, ten each to source portal health, Kiwix root, Homebox root, Grocy login, recovered portal health and recovered Kiwix root. All returned 200; elapsed 0.8 seconds, p95 0.456 seconds and maximum 0.66 seconds. This is a short small-page exercise, not sustained capacity, authenticated write load or map/large-content sizing. Source CT115 afterward reported 4096 MiB total, 278 used, 3817 available and 85 MiB allocated swap; memory PSI averages were 0.00. Each of its six installed services reported no OOM kill and restart count zero at inspection.

The recovered CT116 was only inspected, with no policy, routing or lifecycle change. It reported 1024 MiB total, 162 used, 861 available, 137 MiB allocated swap, memory PSI averages 0.00, and 5.6 GiB root usage with 13 GiB available. All six recovered services reported no OOM kill and restart count zero. Swap allocation and point-in-time figures do not establish peak/minimum requirements.

**Authentication review of the current catalog.** Keep native authentication for editable/private applications; no account bypass is introduced. Kiwix is the already-tested account-free reader. Homebox/Grocy now have tested portal account forms and explicit sharing. Kopia keeps generated native credentials and administrator-only controls; normal managed backup actions are available in the portal. MeshMonitor has generated native credentials but radio setup is unverified. Kolibri, Jellyfin and DokuWiki still require native private first-run setup; their supported browser-only onboarding is not solved by the Homebox/Grocy change. Maps/routing have no separate user login in their reviewed module definitions but still require content/native acceptance. MicroTAK remains excluded from this live test as requested, with certificate enrollment unvalidated. Do not mark the broader authentication row complete merely because the two inventory apps passed.

The operator explicitly reports no reserved/static test IP or local DNS name and no available bare-metal test machine. Physical-phone QR opening works at the current DHCP address; address-change/printed-label continuity and bare-metal acceptance remain unverified. These are unavailable prerequisites, not waived or passing tests.

Remaining Phase 3 closure gates:

| Item | Remaining concrete condition |
|---|---|
| 9 — core update | Reviewed actual release build, narrow manually approved production execution/browser handoff, and native activation/rollback acceptance; current production activation remains deliberately disabled |
| 10 — appliance reinstall | Turn the verified scoped operation into a documented ordinary-operator workflow with preserved settings, data and supported recovery variants |
| 11 — stable LAN deployment | Establish and verify reserved addressing/local naming for durable labels; current IP-based LAN and phone access already passed |
| 12 — simplified native onboarding | Resolve private first-run access for the remaining offered editable catalog apps, retaining supported native permissions |
| 13 — requirements/platform | Sustained/peak representative use and generic bare-metal acceptance; no suitable bare-metal machine is available |

Phase 3 remains **8/13 implemented**. The new runtime subchecks are passed evidence, not justification for silently removing these acceptance conditions. No unrelated workload was modified and no production updater was enabled.


### Bare-metal deferral and supported reinstall procedure — 2026-11-26

The operator explicitly deferred bare-metal verification for now. Preserve that test as **deferred/unverified**, not a passing test or an available-machine blocker for continuing repository and Proxmox work. Sustained guest-based acceptance and the remaining software gates continue.

[Appliance maintenance](APPLIANCE_MAINTENANCE.md) documents the verified distinction between ordinary browser optional-app removal/reinstall and exceptional host-level portal/worker removal/reinstall. The latter uses scoped native Compose, exact retained image identities, preserved data and an explicit repeatable startup command. Normal-mode instructions refuse recovery mode and maintenance; recovered/update installations must retain their own reviewed overrides. The exact published normal-mode instruction block passed Bash syntax validation and returned 0 on CT115. Both core services returned healthy; optional app IDs/start times matched before/after, and portal health, administrator session, install history and native reader remained available. The published startup-only retry also returned 0. On recovered CT116 the same block refused recovery mode with exit 1 before any container mutation. This completes row 10, including the documented exceptional host workflow; no browser action can reinstall an absent portal.


Current Phase 3 checklist: **9/13 complete** (rows 1–8 and 10). Rows 9, 11, 12 and 13 remain open. Bare-metal verification is explicitly deferred by the operator; it is not claimed passed. The production updater remains gated. Retain /opt/aftergrid/.core-reinstall-images.json on CT115 and its installed source/settings for any future repeat of the tested startup command.


### Published reinstall closeout and longer LAN exercise — 2026-11-26

PR #4 merged as `9e129bc4438a8611b2b4dc8ad165e67857dfdd77`. Safe uninstall/reinstall row 10 is complete on the tested selected-module deployment: the exact published normal-mode command block and startup-only retry returned 0 on CT115, all four independent app identities/start times matched, and the portal session/history and native reader remained available. The same normal-mode block refused recovered CT116 before mutation. Preserve the image-identity receipt with its unchanged source and settings. This is host maintenance for an unavailable/removed portal; ordinary optional-app removal remains in the dashboard.

A longer bounded read exercise used six concurrent workers for 45.19 seconds against source portal HTML, the native globalThis article, Homebox landing page and Grocy login, plus recovered portal HTML and the same recovered article. All **1,030/1,030** requests passed HTTP/body checks, totaling 12,523,103 bytes. P95 latency was 0.038 seconds; maximum was 0.060 seconds. Per-target request counts were 173, 177, 177, 154, 172 and 177. The request report completed at epoch 1795698442.

CT116's independent 40-sample, one-second memory observation ran from epoch 1795698428.275 to 1795698468.402, overlapping approximately the last 14 seconds of that request exercise and then observing idle recovery. Minimum available memory across its full observation was 862,460 KiB on 1,048,576 KiB total; maximum allocated swap was 141,096 KiB. Ending memory-PSI averages were 0.00. All six services on each guest were running with no recorded OOM kill and restart count zero when inspected afterward. Both temporary measurement processes completed; no background service was installed. Private reports remain under /root/aftergrid-sustained-lan-20261126* on CT115 and /root/aftergrid-lan-memory-20261126* on CT116.

This establishes a bounded small-dataset portal/reader read workload on the selected deployment, not authenticated concurrent writes, multi-minute endurance, download/backup contention, large libraries, map/routing builds or universal minimum hardware requirements. Resource/platform row 13 retains those limits, with bare-metal verification explicitly deferred at the operator's request. Phase 3 remains **9/13 complete**; core production updates, durable addressing, broader catalog onboarding and remaining resource acceptance are not silently waived.


### Source-built updater defect and fix — 2026-11-26

Built core and worker using the native build_candidate function from exact reviewed source commit `58f2c69e1902cd34e43b8d0b8edf8568ad2b0e1c`. Archive SHA-256 was `121210fdfee7c11462ce84252829194de747efb45321dd43a58a6c3b81163c8f6`; the source-tree digest and six installed container identities/start times were unchanged across build. This was an actual source build, not a docker commit/fixture-label shortcut.

The first isolated native startup failed: the extracted app.py and native_setup.py were mode 0600, root-owned, and Docker COPY preserved them. The image's UID 10001 core raised PermissionError importing app.py. Installed services were untouched. Corrected only reviewed build-input modes: regular files 0644, executable files 0755, inner directories 0755; the enclosing source root remains 0700. Runtime data remains excluded and special bits are stripped.

- The new Linux regression under umask 077 failed against the original extractor with the expected 0600-versus-0644 assertion; all **20 core-update tests passed** after the correction.
- Re-extracted and rebuilt from the same pinned archive using the patched helper in a private acceptance directory. Source bytes/digest stayed the same; corrected images have new identities.
- Native isolated Compose startup passed for both rebuilt images. The runner verified network none, no published ports or Docker socket, exact image IDs and embedded app.py/worker.py hashes, native health, first-run status and rejection of anonymous administrative access. Importing the native inventory setup module also passed.
- The two test services were stopped after verification. All pre-existing container image/start/status identities were unchanged. Fresh test state, failed and successful fixtures, original archive, before/after regression logs and build receipts remain privately on CT115 under /root/aftergrid-reviewed-build-58f2c69 and /root/aftergrid-update-permission-fix.

PR #5 merged as `2a6c81d648659239b03e127612d47090af2867e9`, including the permission fix, regression and repeatable opt-in native runner. This passes source-built candidate boot and authentication-guard acceptance. It does not establish production promotion/rollback of that build, a published release, or the ordinary-user production execution/handoff. The runner also passed with the prepared-candidate field layout using an explicitly acceptance-only local plan fixture. This checks input compatibility, not production preparation admission. Phase 3 stays **9/13 complete**; production activation remains disabled and bare-metal verification remains deferred.


### Source-built canonical promotion and rollback — 2026-11-26

PR #6 replaces the native fixture's Docker-commit/relabel shortcut with a source-only archive, the actual candidate extractor and native Docker builds. Builds record the requested revision, project source and component as image labels and verify those labels from the exact resulting image before recording the plan. These labels are metadata, not signatures or proof of reproducible builds. The workflow passes its checked-out commit into the fixture.

The full Linux regression suite, native image/archive build and recovered-core startup steps passed in [Core checks run 45834025471](https://github.com/ramseys1990/AfterGrid/actions/runs/45834025471), commit `2a91abae3207939c966e1d2b20ee9a3f698c0e93`. Guided native recovery then passed using the separately source-built candidate images: successful trial, intentionally failed probe, abrupt trial interruption/reconciliation, failed canonical promotion after changes to both databases, resumed worker restoration, successful canonical promotion and recreation from base Compose. Existing assertions verify Kiwix/Kopia identities and reader availability throughout. Seven focused build-identity tests also passed on Windows. Overall workflow completion is not assumed from the passed native step; later browser/lifecycle checks were still running when recorded.

This closes the gap between source-built boot acceptance and the existing disposable promotion/rollback tests. It remains a disposable fixture using checked-out source, not a published production release or a released ordinary-user activation action. Next is packaging a fixed independent executor and validating its handoff before production authorization. Phase 3 stays **9/13 complete**; production activation stays disabled and bare-metal verification stays deferred. No live guest was changed in this slice.


### Worker-bundled update tools verified — 2026-11-26

PR #7 packages the existing update and asset tools in the existing worker image. Top-level core_update.py and recovery_assets.py remain compatible CLI/import entry points; imports and monkeypatches resolve to the implementation modules. No new service, host mount, privilege, API action or production activation is introduced.

[Core checks run 45836655015](https://github.com/ramseys1990/AfterGrid/actions/runs/45836655015) passed in full at code commit `7cf1da1b5c3f484a1862358846b0c2a3793a7432`; its pull-request run 45836664135 also succeeded. Verified steps include the full Linux regression suite, existing host CLIs, both bundled tool CLIs in a networkless/read-only/capability-dropped image without Docker socket or host binds, native recovered-core startup, guided source-built promotion/rollback/recovery, module definitions and browser lifecycle smoke. The separate disconnected replacement step is deliberately skipped on these feature-branch runs; it is not a new disconnected-pass claim for this packaging layout.

This validates tool packaging and compatibility. A detached executor surviving worker replacement, constrained production authorization and ordinary-user handoff still require implementation/acceptance. Phase 3 remains **9/13 complete**. No live guest was modified; bare-metal verification remains deferred.


### Detached checkpoint executor acceptance — 2026-11-26

[Core checks run 45910805475](https://github.com/ramseys1990/AfterGrid/actions/runs/45910805475), code commit `286e486385f2a81aef88e0e575995fcc46fa1de5`, passed the full Linux regression, bundled tool entry points, recovered-core startup and guided native recovery steps. The new fixture launches the exact installed worker image as a detached executor, mounts the installation read-only and writes its private checkpoint outside the installation. Both normal completion and an intentional post-checkpoint failure recreated core/worker from their original image IDs, validated both checkpoint databases, retained the authenticated session and capturing maintenance hold, and left Kiwix/Kopia IDs/start times unchanged while the reader remained accessible. Maintenance was released explicitly afterward. Existing source-built trial, promotion, rollback and recovery checks also passed. Browser lifecycle completion was still pending at evidence capture.

The merged packaging code separately passed actual disconnected empty-daemon replacement archive acceptance in [main run 45910198974](https://github.com/ramseys1990/AfterGrid/actions/runs/45910198974); later browser lifecycle completion was still pending. This supersedes the earlier feature-branch disconnected-skip limitation only for that merged packaging revision.

The live portal read showed Kopia connected, latest verification recorded for five installed backup sources, four completed installations and no installation failures. A requested fresh inventory check was not confirmed because Edge stopped responding at its confirmation prompt; no new inventory result is claimed.

This is detached checkpoint/recreation acceptance, not detached candidate promotion or released production dispatch. Narrow production authorization, the ordinary-user update journey, stable LAN label addressing and remaining native-app onboarding are still open. Phase 3 stays **9/13 complete**; bare-metal verification remains deferred.


### Jellyfin private browser onboarding and native restore — 2026-11-26

PR #9 adds Jellyfin to the existing authenticated native-account setup form. The application port stays local-only during first-run setup. Native startup/authentication endpoints create a fresh administrator or finish interrupted setup with known existing credentials; they do not reset an unknown password. The native initial administrator is hidden from the public user list, and its password-display flags do not reliably describe the initial empty credential. Creation therefore verifies the native initial account using its empty first-run credential before submitting a new password. Completed setup verifies a fresh administrator login, independently refuses empty-password authentication, disables/read-checks remote access and logs out temporary native sessions. Existing completed accounts can be verified without changing configuration.

On CT115, Jellyfin install job **61** passed native readiness. The operator completed the private AfterGrid browser form; its administrator/login, completed-wizard, disabled-remote-access and empty-password-refusal checks passed. The operator explicitly approved LAN access; share job **62** succeeded and the native LAN login page opened. Consistent snapshot **63** and isolated restore verification **64** succeeded. A separate native Jellyfin container then booted from a private copy of that verified restore using the exact installed image, no network and no published ports. SQLite integrity, completed setup and the exact account identity/password-state digest were preserved. The temporary test container was removed and every pre-existing live container ID/image/start/state remained unchanged during that restored-startup test. The operator subsequently signed in through the native LAN page after the snapshot stop/restart.

The development portal patch used verified pinned source blobs and a retained prior image; only core was recreated. Worker and all five optional-app identities/start times were unchanged during the patch. The renewed administrator session survived the corrected patch recreation; Homebox and Grocy records reloaded. Private receipts remain under `/root/aftergrid-jellyfin-browser-*` and `/root/aftergrid-media-restored-boot-*`. The development core override `.jellyfin-browser-test.json` remains explicit; this was not a production updater activation or a standard release deployment.

Fourteen focused transport/credential tests passed on Windows. Portal tests require Linux filesystem support; the full Linux regression, recovered-core startup and guided native recovery passed in [run 45913617686](https://github.com/ramseys1990/AfterGrid/actions/runs/45913617686), code `9567dd3efdc522cbac43446aac8fd5f157376539`. Its final general browser/native lifecycle step was still running when recorded. Existing workflow runs [45910198974](https://github.com/ramseys1990/AfterGrid/actions/runs/45910198974), [45910805475](https://github.com/ramseys1990/AfterGrid/actions/runs/45910805475) and [45911825047](https://github.com/ramseys1990/AfterGrid/actions/runs/45911825047) completed successfully, including the main-branch disconnected acceptance where applicable. Fresh recovery inventory job **60** earlier confirmed the five then-installed backup sources; it predates the new Jellyfin snapshot and is not claimed as a refreshed six-source recovery set.

Library scanning, media playback/transcoding and physical disconnected media use remain unverified. Kolibri/DokuWiki browser onboarding, production core update handoff, stable label addressing and larger resource acceptance remain open. Phase 3 stays **9/13 complete**; bare-metal verification remains deferred.


### Kolibri private browser setup candidate — 2026-11-27

The merged Jellyfin revision now passed the entire [main Core checks run 45915862349](https://github.com/ramseys1990/AfterGrid/actions/runs/45915862349), including Linux regression, guided native recovery, disconnected replacement archive acceptance and the full browser/native lifecycle smoke test. This replaces the pending final-step limitation recorded above.

The next focused candidate adds Kolibri to the existing private browser account form. It uses the pinned native provisioning/session APIs and CSRF cookies, verifies device-administrator login, checks guest reading and password-required/no-self-registration learner policy, and clears only the completed native provisioning queue matching that administrator/facility. Unknown, active or mismatched tasks fail closed. An interrupted completed setup can be verified and cleaned without resetting or recreating its account. AfterGrid does not persist submitted credentials in its own state or worker jobs; the native temporary provisioning task is explicitly checked and cleared before success. These internal native endpoints are version-specific and require acceptance for future image upgrades.

Twelve focused Kolibri HTTP/session/cleanup tests and fourteen existing native-account tests passed on Windows, along with Python and JavaScript syntax checks. The disposable native lifecycle test now uses the actual portal setup path instead of the Kolibri provisioning CLI. Full Linux/native acceptance of this candidate remains pending. Live CT115 install job **65** was observed downloading the image; completion and browser setup have not yet been verified. The Proxmox session expired, and operator sign-in is pending. No Kolibri account was created or LAN access enabled in this slice.

Phase 3 remains **9/13 complete**. Production core update execution/handoff, stable label addressing, remaining module onboarding and larger resource acceptance remain open. Bare-metal verification remains explicitly deferred.


### Kolibri native browser setup and live backup acceptance — 2026-11-27

The corrected code revision `72b9ee02b645a1c0bf0f1a32ff10849baf56cc91` passed all **240 Linux tests** and the full [Core checks run 46033138094](https://github.com/ramseys1990/AfterGrid/actions/runs/46033138094). This includes bundled tool entry points, recovered-core startup, guided native recovery and the complete browser/native lifecycle smoke. The Kolibri portion uses the actual private portal account endpoint against the pinned official image, then verifies duplicate-creation refusal, existing-account verification, both LAN bindings, stop/start, retained node identity, managed snapshot/isolated restore and uninstall data preservation. The disconnected replacement step is deliberately skipped on this feature-branch run; no new disconnected acceptance claim is made for this revision.

Live CT115 install job **65** succeeded with ports 8086 and 8087 bound only to loopback. Native read-only preflight confirmed empty facility/provisioning state. The pinned image's session bootstrap issues `kolibri_csrftoken`, rather than Django's default cookie name; both transport and HTTP regression fixture were corrected before live account creation. The operator submitted the private browser form. The portal then reported verified device-administrator login, completed native setup-task cleanup, enabled guest reading, disabled learner self-registration and password-required learner accounts. No native password reset or account bypass was used.

Five pinned source blobs were verified and layered into the retained test core image. Only core was recreated; the worker and all six optional applications retained exact container/image/start/state identities during this patch. Private receipt: `/root/aftergrid-kolibri-browser-mu2mvau7/receipt.json`. The existing `.jellyfin-browser-test.json` development override now selects the Kolibri-capable test image. The administrator session survived recreation and the new setup page opened. Module metadata on the live worker still comes from its existing installed source; this overlay is not a standard release deployment or production updater activation.

A live consistent Kolibri snapshot was subsequently created through the portal, and Verify latest managed snapshot reported **Isolated restore and application data check passed**. Kolibri returned to running after its maintenance stop. The earlier interrupted browser confirmation did not start a snapshot; a fresh confirmed portal action was observed running and completing before restore verification. Job numbers for these two new actions have not yet been independently collected, and no separate restored native server boot is claimed.

The operator approved trusted-LAN access on ports 8086 and 8087. The portal sharing action succeeded. Edge opened native Kolibri 0.19.5, Explore without account reached the empty learning library, and the operator-provided existing administrator credentials reached the native device manager. Its settings page confirmed guest reading and disabled unlisted-channel sharing. No channels were installed. A transient guest storage notice appeared during initial navigation and disappeared; no storage-capacity acceptance is inferred from the empty library. No educational channels, learner progress, interactive archive activities or physical disconnected learning acceptance are claimed. DokuWiki onboarding, broader authentication review, production core update handoff, stable addressing and larger-resource acceptance remain open. Phase 3 remains **9/13 complete**, with bare-metal verification explicitly deferred.


### Explicit Kolibri download defaults correction — 2026-11-27

The live native device settings page exposed upstream defaults that the original onboarding checks did not cover: automatic downloads and learner-requested downloads were enabled. The operator's offline-first requirements call for explicit content acquisition. Automatic downloads were disabled in the native UI, which also disabled learner-requested downloads; saving succeeded and a page reload confirmed both persisted off. No channels or learner accounts had been imported/created, and no content-download test is claimed.

Fresh browser onboarding now reads native extra settings, preserves unrelated values, disables automatic/learner/metered-connection downloads using the fixed native settings endpoint, and reads the result back before success. Verify existing account checks those flags without changing existing settings. Thirteen focused Kolibri HTTP/session/cleanup/policy tests passed, including refused settings persistence and preservation of unrelated native settings. The earlier 240-test/full-lifecycle pass belongs to code `72b9ee02b645a1c0bf0f1a32ff10849baf56cc91`; a new full Linux/native run is required for this correction. The live portal still uses that earlier development core image; the native UI setting change itself is persisted. A fresh live snapshot/restore is needed to capture the changed download policy. Phase 3 remains **9/13 complete**.


### Kolibri onboarding slice accepted — 2026-11-27

The explicit-download correction `ffc6d28a4f024f5cc9b030c85391347853e73ca4` passed **241 Linux tests** and the complete [Core checks run 46057337482](https://github.com/ramseys1990/AfterGrid/actions/runs/46057337482), including native Kolibri provisioning through the portal, settings read-back, dual-port sharing, lifecycle, retained identity and managed restore. Guided recovery and recovered-core startup also passed. Feature-branch disconnected replacement remains intentionally skipped; earlier main-branch evidence is not reattributed to this new revision.

Read-only inspection of CT115's worker database confirmed successful Kolibri install **65**, original snapshot **66**, isolated restore **67**, approved LAN sharing **68**, corrected-policy snapshot **69** and isolated restore **71**. DokuWiki's intervening private install **70** also succeeded. Edge verified native guest Explore access, administrator login and persisted disabled automatic/learner-requested download controls after the snapshot stop/restart. The corrected policy is therefore captured in a successful new snapshot and isolated validation, not only in the earlier pre-correction backup.

This accepts the Kolibri browser onboarding/authentication/lifecycle slice. Educational content, interactive activity playback, learner progress and physical disconnected learning remain unverified. The live portal still uses its earlier explicitly retained development overlay, with the native settings corrected in the application itself; this is not a standard release or production core-updater activation. DokuWiki browser onboarding and the other open Phase 3 rows remain outstanding. Phase 3 remains **9/13 complete**; bare-metal acceptance is deferred.


### DokuWiki private browser onboarding candidate — 2026-11-27

Kolibri PR #10 merged as `226edf6cbd81296288237902bb78355476132d75` after its 241-test/full native lifecycle pass and live account, LAN and corrected-policy backup/restore acceptance. The operator authorized an existing Proxmox sign-in; access was restored without changing credentials or unrelated workloads. Read-only worker inspection independently confirmed Kolibri jobs 65–69 and 71, and private DokuWiki install **70**. The native DokuWiki installer returned HTTP 200 with the expected initial account, ACL, policy, license and optional reporting fields; no account was created in that inspection.

The next candidate adds DokuWiki to the existing private browser account form using its own fixed installer/login/ACL/configuration forms. It requires a fresh installer for creation, selects closed native ACLs, disables registration/reporting, assigns no publishing license and uses a local placeholder email without configuring mail. Native administrator configuration access is verified. The native configuration form is preserved while disabling online update checks, then policy is read back and a separate anonymous request must receive the native login form. Existing-account verification does not reconfigure or reset native credentials. Native HTML is bounded and parsed only as form controls; no assets/scripts are fetched/executed, no native pages are forwarded and no proxy/service/browser dependency is added. Temporary native sessions are logged out and passwords do not enter AfterGrid jobs or storage.

Eleven focused Notes HTTP/form/session/policy tests passed on Windows; the existing Kolibri/native-account transport tests also passed before the final added guest-denial regression. Full Linux, pinned-image native lifecycle and live account submission remain pending. The disposable lifecycle now provisions through the actual portal endpoint before its existing native edit/anonymous-denial/backup/restore/persistence checks. Live DokuWiki remains unconfigured and loopback-only. The live core still uses its earlier explicit development overlay; this candidate has not been deployed. Phase 3 remains **9/13 complete**; bare metal remains deferred and production core activation remains gated.


### Native DokuWiki pre-login token correction — 2026-11-27

The operator deferred live account submission while away. DokuWiki remains private and unconfigured; no live password was entered by the agent. The disposable native run [46062752328](https://github.com/ramseys1990/AfterGrid/actions/runs/46062752328) failed at the new account endpoint with HTTP 409 despite passing Linux regression, builds, recovered-core startup and guided recovery. This is a candidate acceptance failure, not a completed native pass.

The upstream native form supplies an empty security token for anonymous login and requires a full session-bound token after authentication. The client now preserves either supported anonymous token form, requires the token field itself, and separately requires the full authenticated token before submitting configuration. Regressions cover empty and nonempty pre-login tokens and refusal to submit configuration with an empty authenticated token. The native Notes provisioning check was moved earlier within the existing disposable lifecycle script so contract failures surface before long unrelated module lifecycles; its fixed endpoint error detail is reported without echoing the submitted password. No new workflow service or test framework was added. Full native rerun is pending.

Independent live Kolibri restore acceptance also passed: a private copy of restore job 71 (snapshot 69) booted with the exact native image, network none and no published ports. Account/password-state digest, node identity, facility identity, SQLite integrity and disabled download flags matched before/after. All nine pre-existing live containers retained their identities/start/state; only the temporary replica was stopped and removed. Its private receipt remains under `/root/aftergrid-kolibri-restored-boot-*`. An initial fixture path typo failed before mutation; the successful attempt derives the path from the authoritative restore job record. Phase 3 stays **9/13 complete**.


### DokuWiki private setup and approved LAN acceptance — 2026-11-27

Code `c0acce27a5ce49f2b84e4f3372805c7e90510f74` passed all **258 Linux tests**, guided native recovery and the full Compose lifecycle in [run 46080883319](https://github.com/ramseys1990/AfterGrid/actions/runs/46080883319), job 140779325628. The pinned DokuWiki image enables pretty URLs; fixed native form submissions now acknowledge same-origin `/start` redirects without following them, alongside `/doku.php`. Unreviewed targets are refused and fixed administrator-page reads verify the session. Disposable native acceptance passed private portal account creation/existing-account verification, private page editing, anonymous-access refusal, consistent managed snapshot, isolated restored-fixture comparison, LAN sharing and data preservation. The feature-branch disconnected replacement step was skipped; this does not reattribute earlier disconnected evidence to the new revision.

On CT115 the exact native-setup source blob `11d638a8734eda5c8a42a0d35e5c2c7da99199d9` was verified before an offline development-image build. Import, Compose health, LAN health HTTP 200 and setup-page reload passed. Only core was recreated; the worker and seven optional apps, plus eight retained stopped fixtures, preserved exact container/image/start/state identities. The prior image and override remain retained, with the successful private receipt under `/root/aftergrid-notes-token-fix-*/receipt.json`. A truncated console paste was rejected before execution; a preflight correctly found retained stopped fixtures; an incorrect loopback health probe triggered a successful rollback before the corrected LAN probe passed. This remains an explicit development overlay, not a released core updater.

The operator manually created the native administrator. The visible portal success result verified administrator login, closed ACLs, anonymous-access refusal, disabled registration and disabled online update checks. A live consistent Notes snapshot and managed isolated restore/application-data check both succeeded. After explicit operator approval, trusted-LAN sharing on port **8097** succeeded. Edge opened the native wiki and displayed **Permission Denied** plus its native login form for an anonymous visitor. Native authenticated LAN editing, a populated live restore boot, and physical disconnected document use are still unverified. No live password is recorded here.

The host-side updater fixture is independently merged in PR #12; production activation remains gated. Phase 3 stays **9/13 complete**; stable label addressing, broader module authentication, production updating and larger-resource acceptance remain open, with bare-metal verification explicitly deferred.


### DokuWiki authenticated editing and populated restored startup — 2026-11-27

After the operator signed in through the native LAN login, Edge showed the administrator session. The native editor created `aftergrid:live-verification` containing the non-secret test marker `AFTERGRID-NOTES-LIVE-20261127`. Save rendered the expected heading and marker. The signed-in page and edit action still worked after the managed snapshot's stop/restart. No native credential was reset or captured.

Read-only worker-database inspection confirmed successful initial snapshot **72**, isolated restore **73**, approved LAN sharing **74**, populated snapshot **75** and populated isolated restore **76**. The exact restore directory was derived from job 76's recorded output rather than a guessed suffix. Its account file, ACL, native local configuration and test-page bytes matched live storage before the boot check.

A separate private copy of restore 76 booted with the exact installed DokuWiki image, UID/GID 10001, dropped capabilities, no new privileges, network **none**, and no published ports or Docker socket. The native image's reviewed core-plugin/template/config symlinks were copied as links; they were not followed into the host. A first strict no-symlink preflight stopped before mutation, then the fixture accepted only the inspected native image paths. A read-only helper in the replica's network namespace confirmed native HTTP readiness, refusal of anonymous page access and refusal to rerun the installer. The page/account/ACL/config digests still matched after startup, and live storage remained unchanged. Only the fixture's exact container was removed; all pre-existing container image/ID/start/state identities matched their baseline. Private receipt: `/root/aftergrid-notes-restored-boot-wmac68nr/receipt.json`.

This accepts the live authenticated LAN editor, populated managed restore and native restored-startup slice. It does not claim an authenticated HTTP page read from the replica or physical disconnected document use. Phase 3 remains **9/13 complete**; broader module authentication, stable labels, production core activation and larger-resource acceptance remain open, with bare-metal testing deferred by the operator.


## Core updater release workflow refinement

Operator priority (2026-12-01): users choose X.Y.Z releases, not commit hashes. Existing GitHub v1.0.0 is historical and its portal reports 0.8.26-dev; do not retag or rewrite it. Keep the fixed core/worker-only lifecycle. Ask before each update whether to back up using Kopia; skipping must not require Kopia or skip the internal local rollback checkpoints.

- [x] U1 — Semantic release selection, runtime version source and exact version-to-commit/digest binding (#167 merged).
- [x] U2 — Repeatable GitHub stable release preparation with notes and exact source evidence; draft only, explicit publication (#168 merged). Actual stable draft/publication remains U7.
- [x] U3 — Explicit fixed GitHub stable release discovery, numeric installed comparison and readable notes; unknown network status is not "up to date" (#169 merged).
- [x] U4 — Future-release approval resolution, exact archive preparation and browser selection using the existing reviewed GitHub publisher, version, commit and archive/source integrity (#175–177 merged; automated regression coverage). No arbitrary tags, URLs or Compose; production remains disabled.
- [x] U5 — One guided administrator action, optional Kopia backup, existing exact candidate admission, local checkpoints, trial and promotion/rollback (#171 and #178 merged; browser regression checks passed). No unattended execution, silent backup bypass or blind retry.
- [x] U6 — Disposable successive stable upgrades, no-op/downgrade refusal, offline check failure and rollback; preserve optional applications and data. #182 and #184 merged; Core run 46940177190 (job 143672293457) passed actual administrator HTTP, installed worker dispatch, detached executors and cleanup twice: 0.8.26-dev → 0.8.27 with verified Kopia, then 0.8.28 without a new backup. Kiwix/Kopia and household data retained; synthetic publisher transport and fixture versions, not real GitHub publication or DOM clicks. Combined main Core 46951480015 passed 677 tests, including actual worker dispatch with both backup choices.
- [x] U7 — Publish and approve v1.0.1. Historical one-time host bootstrap #188 merged; native Core 46984665024 passed 698 tests, including rollback with explicit skip and promotion with protected Kopia backup. Release candidate #189 merged as `812fcff668280c988ee9ad17ef1ecadf7f9710f4`; exact main Core 47002274482 and Production UI 47001981031 passed. Earlier Core 47001981059 passed native updater journeys and failed independently on Marketplace collection refresh HTTP 502; that external check was skipped in the successful retry. Release workflow 47002267798 retry generated verified source/archive evidence and uploaded the draft. Approval-only #191 merged as `834135a3a6c13855cce741e32a701afc97a367ea`; publication workflow 47008584992 passed, and the published v1.0.1 tag resolves to the reviewed release commit. v1.0.0 unchanged. Physical appliance activation of this published release remains unverified and is separate from this publication closeout.

### Native application update refinement

- [x] MU1 — Fixed upstream version discovery, official changelogs, central System > Updates list and cumulative intervening notes (#172 includes #173 and #174; merged as 1944697b after exact head 08a9dfb passed Core, Production UI and Community module policy, runs 46899926343, 46899926559, 46899926597). Latest release and configured image identity are advisory, not compatibility approval.
- [x] MU2 — Native module compatibility (first reviewed candidate). Registry evidence and runtime reporting #185; Grocy amd64 ls352 → ls353 on copied native data #187, run 46960042956: authenticated account, location, SQLite integrity, exact prior image and untouched original config recovery. Other image transitions and arm64 remain advisory and need their own compatibility review; no blanket approval.
- [x] MU3 — First guided native module update (Grocy amd64) merged in #190 as `0758cf2dc7400ebdcd27157da6a2d21aa36157a9`. Exact head `96e441ee6c4ac68da9afca772c8587afda35325c` passed Core runs 47005407912 and 47005401017 (706 Python tests passed, 1 skipped in each), Production UI 47005407827 and Community module policy 47005407798. Both native HTTP/worker journeys passed real protected Kopia capture and isolated verification, exact target image, stop/start persistence and unchanged independent applications. Superseded run 47005360775 failed pulling the pinned image before stopping Grocy; both later native runs passed. Required backup for this database-backed transition; optional core backup unchanged. No automatic downgrade, general migration engine, scheduling expansion, live appliance activation or inclusion in the already-published v1.0.1.

This refinement is independent of the deferred physical Marketplace gate. Checkmarks denote merged implementation with the stated evidence. U1–U7 complete for the core updater implementation and release publication; physical appliance activation remains unverified. MU1–MU3 complete for the scoped first guided module update; future candidates require separate review and release. Physical deployment remains unverified. Main approval-merge Core run 47008584872 failed on the separate published Marketplace collection refresh HTTP 502; that external acceptance issue remains open, not waived by updater closeout.

## Shared native module updater — simplification (operator direction 2026-12-02)

Supersedes the bespoke per-application update design, not the recorded MU1–MU3 historical test evidence. The obsolete v1.0.2 candidate (#193) is superseded by a new release candidate based on merged PR #194. Upstream publishers own their application code, data/schema migration and documented upgrade path; AfterGrid is a Compose appliance manager, not a compatibility certification service.

- [x] S1 — Replace special-case application update execution with the existing worker queue and one shared native Compose lifecycle. Reuse fixed publisher/version conventions and latest stable release metadata, persist only the selected image reference using existing state/configuration, pull before recreation, recreate only the chosen module, wait for native readiness. Retain explicit offline/recovery/busy restrictions and fixed project boundaries. No per-version digest allowlist or new service. Unknown image conventions and unsupported upgrade paths must not be guessed.
- [x] S2 — One System > Updates action for all supported native modules. Official release notes, explicit update confirmation, optional Kopia backup using existing managed backup actions where supported, clear warning on skip; requested backup failure must stop the update. No app-specific migration/rollback logic; previous image and matching backup may be restored under upstream guidance. Keep core updater and local checkpoints unchanged.
- [x] S3 — Retire obsolete Grocy-specific guided code and unused Kiwix update-pilot machinery after checking dependencies. Preserve unrelated content import, reader selection/rollback holds, recovery, schedules and routing graph operations. Do not erase durable state or downgrade previously selected images. Exercise a representative real update plus common admission, backup choices, failed pull/readiness, restart persistence and independent containers. Do not repeat migration certification for every upstream release.
- [x] S4 — Verify focused native and browser acceptance, revise v1.0.2 release notes and publish through the existing exact core release process. No physical deployment implied.

Stop expanding scope once this shared workflow works. Module-specific differences belong in the existing publisher metadata and native Compose definitions, not separate updater implementations. Leave unsupported multi-service/build/graph changes on documented upstream upgrade paths until a concrete need justifies support.

Merged implementation (#194): shared queue action and publisher-tag selection, optional existing Kopia snapshot, Compose pull/up/readiness and durable selected image. Removed Grocy-specific execution and tests, Kiwix candidate approvals, guarded-update/prepare/resolve execution, dedicated scheduling and update-health UI. Historical job/backup records and exact reader rollback hold remain readable; inspect unresolved holds using host recovery guidance. The unused shipped Kiwix candidate JSON remains inert because the existing core updater requires the module source tree to remain unchanged. No new automatic update policies.

Removed the standalone per-version Grocy compatibility workflow and fixture; their prior results remain recorded. The existing shared native acceptance now exercises the same actual update with backup on the PR runner and without backup on the branch-push runner. Both choices passed native acceptance on exact head `86b88d40993d4228407884f366b6beae4e6b6ac4` in Core runs 47018173909 (backup) and 47018167401 (skip), each with 693 Python tests passed, 3 skipped, and full native recovery/lifecycle success. Logs confirmed actual Compose pull/recreation, installed image persistence after stop/start and unchanged Notes/Kopia container identities and start times. Production UI 47018173793/47018167381 and Community policy 47018173795 passed. Merged as `cbb02c714ef03bb1f5ef2ff835acb5496e890634`. S1–S4 complete for the supported shared path. v1.0.2 is published. This is representative Grocy acceptance, not certification of every upstream migration or physical deployment. Marketplace issue #192 and deferred physical acceptance remain separate.

Release closeout: [v1.0.2](https://github.com/ramseys1990/AfterGrid/releases/tag/v1.0.2) published 2026-12-03 03:59:38 UTC (December 2 Eastern) at exact commit `4b2a3cb46eb34f30ac05f9f8d9a790da10d47ea2`. Main Core run 47023290859 retry (job 143981662564) and UI 47023290892 passed; draft workflow 47030829478 and publication 47031826930 succeeded. Approval PR #198 merged as `ec3f57fae234ca6556f4433f124508caec04566d`; archive SHA-256 `37e8c315897815e95f5953fbab7ede778ade5d643a4346065c703f64c30425aa`, source SHA-256 `5a9b4ce2bdebb777d91d96d969c737e637b002916bc6988fd2de6912120f8a15`. Public release and lightweight tag independently confirmed. README/AGENTS.md housekeeping #197 merged after publication; next-release version-bump automation is tracked in #196. Prior candidate failures were registry rate limits; first exact-main attempt failed on native DokuWiki setup timeout. Exact-main retry passed without bypass or source changes. No live deployment or blanket upstream migration certification; automatic module updates remain a separate future opt-in feature. No further shared-updater development required for this milestone.


## Post-v1.1.0 — opt-in native automatic application updates

- [x] Shared updater scheduling, administrator controls, backup choice, failure handling and managed recovery export protection (#222). Default off, per-running-app opt-in, fixed weekly check, same native updater and existing Activity records. No additional service or core auto-updates. PR #223 merged as `929e98d536860d9f2ef6a41e110f1d9f0dcd21bb`. Exact-head Core PR run 47243983779 (job 144742216890) passed the full suite, including scheduled Grocy update with real Kopia backup, Compose pull/recreate, restart and unchanged unrelated containers. Core push retry 47243980666 (job 144755274275) passed the same scheduled native journey with explicit backup skip, then failed a later unrelated Jellyfin login selector timing assertion; earlier attempt stopped in existing recovery rollback protection. Both Production UI runs 47243980715 and 47243983702 passed; both Core runs reported 730 tests passed and 3 skipped. Scheduled native tests use deterministic official-release metadata fixtures and actual registry/image checks, worker jobs and application operations; unattended live publisher discovery and physical deployment are not claimed. Integrated-main validation remains separate. See [Updates](UPDATES.md#opt-in-automatic-application-updates).


### v1.2.0 release preparation

- [x] Integrated automatic-update baseline `e0336b54499b87e97180791d795ea4f5d4bcac22`: Core 47252332545 and UI 47252332525 passed (730 regressions, 3 skipped).
- [x] Stabilization #224, #225 and #227 merged; consolidated main `0daa636cfecac83ad7b1bd26bcbc1f4019a3ebd0` Core 47260289635 (job 144797777974) and UI 47260289697 passed (732 regressions, 3 skipped; published Marketplace collection, guided recovery and native Jellyfin theme acceptance). Recovery guard #226 and collection transport #192 remain open for intermittent cause investigation; no relaxation of checks.
- [x] Offline help #228 merged as `a128b70098f28d760ca482ce24ed7abe4b16c5a5`; exact-head push Core 47257032992 and UI push/PR 47257032662/47257039967 passed; duplicate PR Core was in progress at merge. Integrated release validation is still required.
- [x] Prepare matching version and changelog for the backward-compatible v1.2.0 feature release.
- [x] Merge reviewed candidate #229, Jellyfin test correction #230 and Marketplace reference correction #231. Exact release main `4d39ea02e139f96e33b2898433b75b21ca0b0f67`: Core 47459519837 (job 145481324984) and UI 47459519797 passed (746 regression tests, 3 skipped; native recovery, published collection, full application lifecycle and Jellyfin preference persistence/reset). Draft workflow 47462639943 (prepare job 145491655724, draft job 145491790281) verified version, archive, source and generated notes.
- [x] Publication approval #232 merged as `7cd5447fd664709640dc135d79a2542eb6f2c2b6`. Publish workflow 47467673964 (job 145508409256) succeeded on 2026-12-05 02:28:08 UTC (December 4 Eastern), verified the uploaded archive digest, matching release metadata, exact tag target and non-draft stable release. Tag readback confirms `core/VERSION` 1.2.0 and matching changelog. The generated notes were used for the draft; independent public-page retrieval was unavailable. No live appliance deployment implied.

Deferred: physical shortcuts #212, physical Marketplace transfer #166, large routing graph capacity #124, community application security #141. Do not treat the representative Grocy scheduled acceptance as certification of every upstream migration or unattended live discovery.

- [x] Marketplace compatibility preflight: initial v1.2.0 candidate Core runs 47286333934 and 47286342189 rejected four install fixtures because their exclusive upper bound was 1.2.0 (728 passed, 3 skipped). Marketplace PR #24 stages six immutable 1.0.1 revisions, upper bound 1.3.0, preserving old sources/history and exact resource bytes/identities (theme payload version only). Historical Expedition fixture remains tested at its supported core; new exact revision fixture tests 1.2.0. Marketplace #24 merged as `a8fdf00426e8cb3dbf3819bb96734e768e3542d0`; publisher PR 47327272465 (75 tests) and main 47334229181 passed. Actual published catalog native acceptance passed on final core main 47459519837 and UI 47459519797 passed.

- [x] Resolve repeated v1.2.0 Marketplace HTTP 403 at the public REST branch reference (issue #192): replace only reference discovery with bounded read-only Git HTTPS advertisement, retain exact commit-pinned catalog and all integrity, compatibility, cache and offline guards. PR #231 exact head `48874fecc1040b50e17f9d1cd1bdda83b21a0c05`: 746 regression tests, actual published native acceptance on PR 47424360067 (later unrelated DokuWiki timeout), full lifecycle on push 47424338837, both UI checks passed. Final main native published acceptance and full lifecycle both passed. No new dependency or credentials. Original reason for REST HTTP 403 is unconfirmed; retain #192 for any broader transport recurrence.

Release closeout: [v1.2.0](https://github.com/ramseys1990/AfterGrid/releases/tag/v1.2.0), exact commit `4d39ea02e139f96e33b2898433b75b21ca0b0f67`, archive SHA-256 `9452d6d50d9763c48f5f46d3767c5d021509941f4c043ed055da0a3f86d9e76c`, source SHA-256 `f694bc90578562d4e7c43fb9c505d15f5d92ff16d9d61e6b72bd19c22b0d942e`. Release checklist complete. Remaining physical acceptance, upstream security reviews, large routing capacity, intermittent worker guard #226 and transport monitoring are independent follow-ups, not completed tests. No source retagging or live deployment.

Bundled geographic index (#237): the December 5 snapshot includes 554 regions and boundaries. The core regression suite passed 763 tests (3 skipped) on `73e1cb0`, and both browser workflows and the full PR Core workflow passed. The push lifecycle test failed restoring a Kiwix fixture (HTTP 409); the PR run passed that same operation. The separate live Geofabrik check remains blocked by network reachability. Both disconnected core-image startup checks passed on `5123927` (554 regions and boundaries), as did the full push Core run and both UI runs. The [live provider check](https://github.com/ramseys1990/AfterGrid/actions/runs/48064139344) also passed; intermittent reachability is still unresolved. The PR Core run failed later in the native Jellyfin preferences test, unrelated to the geographic startup check. Run the live geographic index workflow on demand; routine CI retains offline regression and packaged startup checks. No change to map download limits or the current map UI. Live appliance acceptance and merging remain pending.


## Post-v1.2.0 — optional Tailscale remote access (2026-12-04)

Operator-approved first priority: [#233](https://github.com/ramseys1990/AfterGrid/issues/233). Use an optional core-reviewed native Compose module and the existing data-only Marketplace admission boundary. Prefer userspace networking and a single appliance address, not a whole household subnet. No public Funnel, exit node, SSH, automatic enrollment, host network or broad privileges. Preserve core-only installation, LAN operation, app authentication and existing sharing controls. The source-only disposable fixture at `tests/fixtures/tailscale/compose.yaml` is intentionally outside the discoverable modules directory: exact official stable v1.104.7 image digest, no route, ports, auth key or host mounts, isolated state, no stored Docker logs. It is an experiment, not an installable module. Verify upstream security and actual capabilities, browser enrollment, readiness, persistent identity, bounded route and explicit tailnet port grants, remote access and denials, disconnected local operation, lifecycle and backup/recovery before admitting a core definition or catalog listing. No live validation or publication is implied. Remaining post-release work continues independently after this slice using the existing open issues; preserve physical acceptance deferrals.

Pilot evidence: exact head `3ba85c176ab62445616f4b1f207471a561dc3adc` passed hosted native disconnected startup, no enrollment, restricted container, stop/recreate and volume reuse (push 47469069914, PR 47469074567); both Production UI checks passed. This establishes daemon/volume lifecycle, not enrolled identity recovery or remote connectivity. The next draft slice adds a pure allowlisted native status projection with opt-in transient `login.tailscale.com` link; default output contains only fixed state labels. It is not wired to any portal or worker endpoint yet. Before exposure, prove the exact image's online login URL behavior with a disposable, unenrolled node, then enforce admin authorization, CSRF on mutations, no-store responses and no retained credential/peer data. A /32 route does not itself restrict destination ports; keep route disabled until restrictive tailnet grants and actual negative access tests pass. Consider native private Serve if the route cannot meet the appliance boundaries. No production credentials or live deployment.

Exact-head `4e975c064ab9a76b1665af8dd8efd76d9f00af9b`: Core push 47469561391 and PR 47469566301, Production UI push 47469561277 and PR 47469566349 passed. Native status projection, disconnected lifecycle and actual pending browser authentication URL without completed enrollment passed jobs 145514575000 and 145514591376. Exact image review jobs 145514574767 and 145514591718 both completed scans and refused release: 10 HIGH occurrences across 4 unique CVEs (BusyBox CVE-2026-140044, OpenSSL CVE-2026-107494 and CVE-2026-124709, Go x/net CVE-2026-78661), 14 MEDIUM, 10 LOW, 3 UNKNOWN, no CRITICAL reported. Artifacts 15910812939 and 15910837810 retain full evidence. No applicability waiver. Candidate replaced only in the disposable fixture with official v1.106.4, published Dec 3 per upstream changelog, OCI index `sha256:f35eb2bb8142b452a8f3bd04b163406200c3a28cb11437b539efdec9bad23a9c` per GitHub Packages; upstream lists linux/386, amd64, arm/v7 and arm64. Re-run all candidate checks; a newer tag is not proof of remediation or architecture-specific acceptance. No custom image rebuild or production listing. If the replacement still fails security review, retain the gate and proceed with independent roadmap work rather than maintain upstream dependencies ourselves.

### Risk-based continuation — 2026-12-04
Operator approved resuming Tailscale on v1.106.4 rather than requiring a zero-finding image. Repository-wide policy merged in #236 at faf6ab35260cf19bf599f3194280d0aacc36594f. Exact v1.106.4 PR run 47474196885: native lifecycle, status projection and pending login passed (job 145529653815). Image review job 145529653603 found 7 HIGH occurrences across 3 unique BusyBox/OpenSSL CVEs, 11 MEDIUM, 10 LOW, no CRITICAL; artifact 15912704513. No Go x/net high findings reported. Supersedes the earlier decision to wait for a clean image. Scanner success now means a valid report, not approval; full findings retained and high/critical flagged for review.

Preliminary applicability: CVE-2026-140044 concerns the Alpine OpenRC BusyBox httpd startup configuration (https://security-tracker.debian.org/tracker/CVE-2026-140044). CVE-2026-107494 concerns OpenSSL QUIC peer-triggered resource exhaustion (https://security-tracker.debian.org/tracker/CVE-2026-107494); CVE-2026-124709 concerns OpenSSL QUIC server stream-state retention (https://security-tracker.debian.org/tracker/CVE-2026-124709). The official tagged build script uses mkctr and three Go binaries with containerboot as entrypoint (https://github.com/tailscale/tailscale/blob/v1.106.4/build_docker.sh); the tagged Dockerfile explicitly says it is not the official release build mechanism. These facts suggest reduced applicability, not proof. Added a bounded runtime observation of the affected OpenRC package, httpd/OpenRC processes and native process OpenSSL mappings during disconnected and pending-login startup. Reassess any loaded or statically linked affected code and enrolled traffic paths before release; absence of a mapping during startup alone is insufficient. Continue integration without requiring a patched base image; no custom build or blanket waiver. Preserve explicit enrollment, restrictive grants, access denial testing, local access, independent lifecycle, state recovery and separate release approval. Pilot remains non-discoverable and no production exposure is enabled.

Pilot run 47476184586 on v1.106.4 passed: observed affected OpenRC HTTP package absent, zero httpd/OpenRC processes and zero OpenSSL mappings in two native processes during both offline and pending-login startup. These observations support continued development, not a blanket vulnerability waiver or proof of enrolled-path safety. Backend status reader passed native smoke on a3329b79 (push 47477257123). Draft now includes optional administrator-only `modules/tailscale` Compose project, no browser application port, no route or ingress configuration, native status readiness, browser login-link control using existing private worker socket and same-origin administrator API, and explicit offline activation refusal. The actual candidate Compose file replaces fixture use in the native smoke and scan. New exact-head tests, full worker/portal integration, tailnet access restrictions, independent lifecycle, update and recovery still require verification. Named state volume is not yet covered by managed snapshot; do not claim backup or duplicate-identity safety. Draft must not be merged or released as a working remote-access module yet.

Continuation: fixed private IPv4 /32 route arguments and allowlisted native preference projection now have targeted unit tests. Draft Compose explicitly refuses imported routes, DNS changes and Tailscale SSH. The disconnected native smoke now exercises setting and withdrawing a host route with network_mode none, so success would prove CLI preference behavior only, not traffic or tailnet ACL enforcement. Added Tailscale's official GitHub release source and v-prefixed stable image convention to the shared module updater (no bespoke updater or automatic update opt-in). New tag validation tests cover downgrade, prerelease and publisher refusal; real independent update remains unverified. No managed backup support for named identity volume yet. No remote activation endpoint or production access enabled. A controlled enrolled test with separate tailnet route approval, least-privilege grants and negative tests remains necessary before enabling remote access or publication.

Recovery design continuation: keep the Tailscale private device identity in its native project named volume across ordinary stop/start/recreate/removal. Do not copy it into a portable replacement-host recovery package; re-enroll the replacement as a new node and revoke the retired node from the native admin console. This intentionally changes the earlier proposed exact identity restore to a simpler re-enrollment policy and requires acceptance before release. Recognize only the fixed Tailscale Compose project/state volume (including the shared updater's fixed override) in existing source recovery inventory, report the omitted module explicitly, and require acknowledgment before bundling other modules. No new snapshot engine or clone of enrolled identity. Added regression cases for rejected identity recovery, missing acknowledgment, wrong volume and unrelated configuration/mounts. Full recovery handoff with the candidate installed and fresh enrollment remain unverified. At the previous check, route and updater validation runners were still queued; no route activation endpoint or actual tailnet exposure enabled.

2026-12-05 exact-head `6731471879f5e657551a599b1d1efb6f8b5839cc` passed Core push 47479369565 and PR 47479373371, Production UI push 47479369527 and PR 47479373337, Community module policy 47479373365, Tailscale pilot 47479373300 (8 status/route unit tests, actual isolated native /32 preference and withdrawal, stop/recreate volume, pending native login, same preliminary applicability observations and full scanner evidence). Earlier PR Core failures involved reader catalog reload and native browser visibility, not a confirmed Tailscale failure. Continued draft integrates fixed native route changes into the existing worker queue and explicit administrator-only same-origin browser confirmation. No automatic route approval or tailnet policy mutation; route preferences are not a reachability claim. Added rendered sign-in link privacy tests, API confirmation tests and native mutation unit tests. See `docs/TAILSCALE.md` for the controlled enrolled acceptance required before publication. Actual remote access, denied ports/clients, stale-address restart protection, physical host and replacement acceptance remain unverified; do not merge or publish until resolved. No production access enabled.

Follow-up to route UI integration: exact-head bc918b9 native pilot passed (47523088364), but Core and Community policy failed importing worker.py because the new constant accidentally replaced COMMUNITY_ACTIONS; UI failed at Tailscale View details due to the accessible name being `View details for Tailscale`. Restored independent action constants (e711724) and corrected rendered locator (183b35d); rerun required, no weakening of community admission. Use upstream native TS_ROUTES empty to reset advertisements at containerboot startup (f814f70). Tagged upstream containerboot main.go documents reset after authentication; daemon may initially load old preferences, so do not claim fail-closed restart or enable production until the whole restart window and stable-address negative tests pass. See docs/TAILSCALE.md. No custom route persistence system introduced.

2026-12-07 continuation: confirmed upstream v1.106.4 remains latest stable with unchanged reviewed index digest. Exact head 4dbe66c4789bfb392b4ed400849ba4cc16f82639 passed the Tailscale native smoke and scan jobs 145687120831 / 145687121196; the scan retained 7 HIGH occurrences across 3 unique CVEs, 11 MEDIUM, 10 LOW and no CRITICAL. Both pre-enrollment runtime probes again found no affected OpenRC HTTP service package/process and no OpenSSL mappings in the two native processes. Recorded per-CVE exposure evidence and limitations in `docs/TAILSCALE.md` (c3f8da13). Continue risk-based review without a custom image or blanket waiver. Enrolled access/denial, full restart window, offline LAN, physical host and replacement acceptance remain pending; no merge or publication. This is a documentation update, not a new runtime test.

Combined main and Tailscale checks passed on `d4bc363` ([native pilot](https://github.com/ramseys1990/AfterGrid/actions/runs/47851350831)); all six workflows succeeded after bringing in the new map download flow. Added browser coverage for enabling and disabling remote access, including cancellation and the case where no eligible appliance address is configured (`b2e4415`). The new tests use simulated responses and still need to pass. Actual enrollment, allowed and denied traffic, restart safety, recovery and hardware testing remain open.

## v1.3.0 release closeout — 2026-12-09

- [x] Release scope, version, changelog and README reviewed in #255. Published Marketplace compatibility revisions for 2 themes, 12 content packs and 8 collections in Marketplace #29 (7af5f1e), preserving immutable source history; 75 source tests and all catalog transition checks passed.
- [x] Exact release commit `4d70b9b029c00182b3c26385b9d7df143e450b1e`: [Core](https://github.com/ramseys1990/AfterGrid/actions/runs/48381491148) and [Production UI](https://github.com/ramseys1990/AfterGrid/actions/runs/48381491103) passed. Core reported 812 passed, 4 skipped; all published catalog entries compatible, representative native collection installation and offline reading, browser ZIM import with exact bytes and native catalog, and disposable recovery/lifecycle passed. Earlier synthetic content fixtures excluded 1.3.0; corrected tests preserve incompatible-version rejection. No production guard was relaxed.
- [x] [Draft evidence](https://github.com/ramseys1990/AfterGrid/actions/runs/48387529796) verified; archive SHA-256 `a96f5f6ea2e5083d13f3fc0a716e1f93ca2131e16cae71edc251b6e1ec53527f`, source SHA-256 `55b5fee62df5c29d7adf7d39a42de5707f1fba5fa9aa9950addeffc4ac2060e2`.
- [x] Maintainer approved publication in #256 (3d8cb36); [publication workflow](https://github.com/ramseys1990/AfterGrid/actions/runs/48391992568) succeeded. [v1.3.0](https://github.com/ramseys1990/AfterGrid/releases/tag/v1.3.0) published 2026-12-09 19:57:42 UTC. Independently confirmed latest stable release, lightweight tag at exact tested commit, matching changelog notes, uploaded asset digests and approval record. No retag or appliance deployment.

Release checklist closed for the tested scope. The earlier draft-stage notes above are historical; remaining physical phone/LAN, official multi-client Tailscale/WAN, offline transfer, shortcuts, community-app security/physical admission and bare-metal checks remain in [#245](https://github.com/ramseys1990/AfterGrid/issues/245) and its linked issues. Tailscale remains optional, requires explicit native route approval and appropriate tailnet grants, and does not replace local offline access. No claim of full physical acceptance or repeated recovery of every archive.


## Post-v1.3.0 — update reliability and release compatibility

The December 9 browser attempt from v1.2.1 on the test appliance reported
that the update needs inspection. The actual first executor failure is
not yet known. Source review independently found that the v1.2.1 updater
rejects changes to the modules tree, while published v1.3.0 adds Tailscale
and changes the Maps README. Keep the live appliance and retained
executor evidence intact. No automatic retry or reinstall.

- [x] Automatic local status monitoring and reconnection (#266); failure codes (#267); plain-language diagnostics (#268). Merged and validated on their exact PR heads, not yet released.
- [x] Persistent update notifications and one expandable, copyable update log (#272, `687a17d`). Supersedes #269 and #270. Exact-head [Core](https://github.com/ramseys1990/AfterGrid/actions/runs/48493263829) passed (865 tests, 4 skipped, disposable lifecycle); both push/PR UI and Core and PR community policy passed. Earlier #269 PR Core failure was a Grocy registry rate limit. Older attempts may have incomplete logs; no live deployment.
- [x] Preceding-release source-scope check before generating an ordinary update draft (#274, `025aaf9`). [Core PR](https://github.com/ramseys1990/AfterGrid/actions/runs/48492859214) passed (855 tests, 4 skipped). Both targeted published-archive probes verified exact archive/source digests and reproduced refusal from the released v1.2.1 scope check; push Core failed later on native browser visibility. Both UI checks passed. This proves the incompatibility, not a working migration.
- [ ] Inspect the failed live appliance and develop a separately reviewed, reversible one-time compatibility path (#273). Preserve all optional application containers and data; do not weaken the installed admission or rollback checks.
- [ ] Verify an actual prior-release upgrade on disposable native infrastructure, then the affected physical appliance when available. Record both separately.
- [ ] Prepare and separately approve v1.3.1 only after the required upgrade path is verified. No changes to published tags.

Keep this work focused on making ordinary updates reliable and understandable.
No new daemon, database, custom update service or feature expansion.


## Independent updater foundation — v2.0.0 published

### Release closeout — December 13, 2026

- [x] Fresh-install candidate #295 merged at `cbdf7aaf056943f2b3f07ad988ba5d2571fb5bf9`; exact-main [Core](https://github.com/ramseys1990/AfterGrid/actions/runs/48979213046) and [Production UI](https://github.com/ramseys1990/AfterGrid/actions/runs/48979213004) passed, including fresh baseline and published Marketplace compatibility.
- [x] [Draft preparation](https://github.com/ramseys1990/AfterGrid/actions/runs/48991325828) passed. Maintainer approval #296 merged at `1e1187213220166305dbcca17cb1029dc38af9d1`.
- [x] [Publication workflow](https://github.com/ramseys1990/AfterGrid/actions/runs/49013391243) succeeded December 12; [v2.0.0](https://github.com/ramseys1990/AfterGrid/releases/tag/v2.0.0) is no longer a draft. Independently compared the tag with the tested commit (identical) and read tagged VERSION=2.0.0. The workflow checked the approved artifact metadata/digests and final tag/draft state. Approved archive SHA-256: `a82d51bd7775311cf7e9ecf7e5a98c29adc358703b34b6f87a412d80c7364b90`; source SHA-256: `b0d14ce6cdfb0f10f2b5f4f282c912f8c1dd2839b5ea3f2525606e20ce1838ec`.
- [x] Independent offer is v2.0.0; legacy offer stays at v1.3.0. No retag, cross-version migration or appliance deployment.

### Next acceptance

- [ ] Fresh installation of the pinned v2.0.0 release on a designated isolated appliance, browser setup, LAN access, representative optional resource, backup and recovery. Keep the original v1.x appliance and #273 evidence intact.
- [ ] On the first subsequent independent release, verify the real upgrade from immutable v2.0.0, including data preservation, unchanged unrelated containers, browser status/logs and failure recovery. Use the existing workflow; do not manufacture a release solely for testing.
- [ ] Real skipped-version acceptance once sufficient independent releases exist.
- [ ] Complete deferred physical checks in #245 independently of unrelated development.

Historical development records follow; earlier statements of pending publication describe their original checkpoints, not the current release status.

December 11: #290, #291 and #292 merged. The fresh hosted install and native Marketplace compatibility checks passed on development branches, including all 30 revised listings for 1.3.0 and 2.0.0. Marketplace #33 and #34 merged. Marketplace acceptance #294 merged after Core and UI checks passed. Publication guard #293 merged after full Core and UI checks passed. The v2 candidate #295 passed Core checks, including the fresh installer and published Marketplace, but the UI runner failed before testing when its dependency mirror returned HTTP 403. Reconcile with merged main and require a successful UI run; exact-main acceptance and separate publication approval remain required. Existing v1.x recovery and #273 inspection are unchanged. No release or live appliance changes.

AfterGrid is still under active development with no known production installations. Use this opportunity to establish a durable upgrade boundary rather than maintain a migration engine for every early build. The existing v1.2.1 failure remains tracked in #273; the published releases are immutable. Preserve the failed appliance evidence before any reset. A clean development baseline is acceptable on a disposable or explicitly approved test guest; do not assume that other installations are disposable or that no public downloads exist. Document the old-version limitation and a safe recovery/reinstall option before setting a new supported baseline. Do not promise in-place migration from every early release.

### Design

- One mandatory, separately versioned updater image in this repository. Install it with the core, keep it outside the optional application catalog, and launch it only for update/recovery operations. No permanent updater process, extra port, login, database, marketplace listing or separate repository.
- Extract the existing detached executor, release validation, checkpoints, trial, rollback, receipts and sanitized logs. Keep one implementation, not two permanent update engines. Core remains the browser interface; worker keeps ordinary application lifecycle and native image updates. Docker Compose and Kopia remain responsible for their existing functions.
- Keep a small, root-owned launcher outside replaceable core/worker source, with a fixed local recovery entry point and a narrow versioned request/status contract. The worker may dispatch only known actions, never caller-supplied image names, paths, URLs or commands. The launcher verifies a fixed-origin approved updater artifact and exact digest, probes the replacement before selecting it, and retains the previous working image. No arbitrary remote scripts. The normal UI remains a single update action; a host recovery command is exceptional.
- One active transaction at a time, enforced durably across worker restart and host invocation. Bind each transaction to its exact updater image, release and source identities. Keep the existing maintenance hold, journal and evidence outside the replaced core; do not switch updater mid-transaction. Retain the known-good image and enough rollback evidence until a verified terminal outcome. Fail closed on uncertain state. Do not add automatic destructive cleanup or retry.
- Separate immutable release artifacts and version identifiers for core and updater, using the existing reviewed GitHub publishing process. Keep the existing format readable by old clients; add a small versioned compatibility record for the new launcher (minimum updater/protocol, supported source versions, target and digests). A required updater replacement is a verified first step, not an independently scheduled update. No general dependency solver or release graph; direct upgrades by default, explicit tested intermediate checkpoint only when necessary.
- Treat additive definitions and structural migrations differently. New optional modules and non-runtime documentation must not force existing applications to restart; preserve installed module configuration, user data and image overrides. Changes to existing runtime definitions or Compose/storage layouts require a narrowly reviewed transition with actual backup/rollback or recovery verification. Unknown differences refuse before mutation. Use the existing source transition and native Compose operations; do not build an arbitrary migration scripting framework.
- Keep the stable launcher and updater recoverable offline using the existing recovery package mechanism, with exact image identity and compatible metadata. A broken core/worker must not prevent the local recovery entry point from using retained verified artifacts. No new WAN dependency for normal use or offline recovery.

### Implementation and acceptance

Latest development: #289 merged after all five exact-head workflows passed ([Core PR](https://github.com/ramseys1990/AfterGrid/actions/runs/48711860327)). The independent release boundary reserves a separate fixed approval record for proposed v2.0.0 and later installations; the legacy record stays unchanged. Direct and skipped offer selection tests are not immutable prior-release upgrade evidence. Combined validation remains pending. No release approval, version bump, publication or live changes.

Latest development: #287 merged (`f4a6f7e`) after all four exact-head workflows passed, including combined native additive browser upgrade/rollback and actual disconnected updater recovery ([Core push](https://github.com/ramseys1990/AfterGrid/actions/runs/48696253358), [Core PR](https://github.com/ramseys1990/AfterGrid/actions/runs/48696263635)). #288 passed all four workflows ([Core PR](https://github.com/ramseys1990/AfterGrid/actions/runs/48696562317)); carry its bounded healthcheck-timing classifier onto merged recovery. The integrated structural branch admits only that reviewed Compose change on the independently approved compatible path, journals exact before/after file identities alongside existing source moves, uses changed timing in the isolated trial override and checks actual Docker timing at probe/finalization/cleanup. The native HTTP fixture now exercises 10s -> 12s successful core healthcheck interval promotion and 12s -> 14s deliberately failed canonical activation with restoration to 12s, alongside additive changes, Kopia and application preservation. Unit tests cover interrupted Compose moves, drift and frozen updater selection. Combined validation pending; no claim of arbitrary Compose, module-runtime or storage migration support. Updater 1.3.0 is a development capability, not a published artifact. Release draft guard remains unchanged; no appliance or release change.

Latest development: #285 merged (`4b36ba5`) after all five exact-head workflows passed ([Core PR](https://github.com/ramseys1990/AfterGrid/actions/runs/48684204198)); 995 passed, 4 skipped, including actual native HTTP additive promotion with verified Kopia backup and a deliberate canonical failure followed by verified additive rollback. #286 passed all four workflows ([Core PR](https://github.com/ramseys1990/AfterGrid/actions/runs/48684522112)); 975 passed, 5 skipped, including native archive import into an empty disconnected daemon, exact selected/previous updater recovery, local launcher and status, and native data/backup verification. Carry forward #286 on merged #285 with both native acceptance paths retained; combined tests pending. No publication or live deployment.

Latest validation: #285 head `4642811` passed 994 unit tests (4 skipped), historical archive classification, native additive bind-mount preservation, and existing guided recovery. The expanded HTTP rollback fixture failed before starting because its source anchor used literal backslash-n instead of a newline. Fixed the anchor and added an early Python AST/fixture preflight. #286 head `f84f997` passed 975 unit tests (5 skipped), native selected/previous image capture, local reconstruction and CLI fallback. Guided acceptance failed because adding the launcher to the source-file allowlist accidentally made its deliberately legacy fixture a partial independent installation; the missing-selection refusal was correct. The fixture now explicitly remains legacy until the disconnected export phase. Extended the existing disconnected package acceptance to capture selected and previous updater images, perform real archive import on an empty network-isolated daemon, stage canonical launcher assets and verify offline identity/status. The disconnected test is enabled for this PR; latest validation pending. No production guard weakened, no release or live appliance change.

Current development: #285 initially failed five mutation-helper unit tests because their fixtures omitted the existing configuration field. Corrected the fixtures and added frozen-updater identity coverage. Exact head `4642811` passed both Core unit suites, the immutable published v1.2.1/v1.3.0 scope probe (the old release refuses; the new classifier recognizes the additive changes), native additive bind-mount promotion/rollback, UI and community checks. The full HTTP canonical failure/rollback test and remaining lifecycle were still running at inspection ([Core PR](https://github.com/ramseys1990/AfterGrid/actions/runs/48666163485)). Keep the release-draft guard active.

#286 exposes explicit local retained-updater recovery and adds optional updater metadata to existing recovery assets. Capture the exact installed launcher and selected/previous images under the shared selection lock; sealed recovery packaging is allowed, active or ambiguous update evidence refuses. Import exact images without adding a Compose service; canonical replacement staging reconstructs the private external launcher/receipt without builds or pulls. Unit and native local asset capture/restoration tests are added, but full package import/disconnected acceptance remains outstanding. Proposed baseline is v2.0.0 fresh install, subject to acceptance and explicit publication approval; no v1.x cross-version restore claim. Structural migrations remain gated: first demonstrate one bounded reviewed Compose change with unchanged application topology/storage, using the existing source journal and verified core/worker checkpoints. Do not add a generalized migration engine.

Current development: #283 merged (`981f9a2`) after all five exact-head workflows passed ([Core PR](https://github.com/ramseys1990/AfterGrid/actions/runs/48642813683)). #284 passed all four workflows ([Core PR](https://github.com/ramseys1990/AfterGrid/actions/runs/48646158205)), including native Docker bind-mount preservation during additive promotion and rollback, but conflicts with the merged handoff changes. The integrated additive branch carries those tested primitives forward and uses the existing candidate plan and source-transition journal for independently approved additive updates, retaining before/after module identities and the exact selected updater. Existing runtime definitions and Compose remain strict. A native HTTP fixture now adds an optional module and changes Maps documentation while existing applications remain running; combined validation is pending, including end-to-end rollback for an additive failure. Updater 1.2.0 is a development capability version, not a published artifact. Existing release-draft safeguards remain unchanged; no live deployment or supported baseline has been approved.

- [x] Establish the supported upgrade baseline and document the early-version limitation. Inspect #273 evidence when available; do not spend effort on a one-off production bridge unless a real preservation need is identified. Keep any reset separate and explicitly approved.
- [x] Extract an on-demand updater and small launcher with no behavior expansion. Verify fresh core-only install, no additional resident container, existing update/rollback, and unchanged independent application containers/data.
- [ ] Verify independent updater replacement, failed replacement retaining the old version, concurrent request refusal, interruption recovery and a core/worker-unavailable local recovery path. Validate existing authenticated browser status/log flow; no new user interface.
- [ ] Support reviewed additive module/source changes and prove them on the actual baseline with a representative installed application. Exercise one bounded structural transition and its failure/recovery using existing primitives; avoid generalized migration machinery. Do not enable unsupported transitions.
- [ ] Establish release compatibility acceptance in existing workflows. Test actual immutable prior-release artifacts, not just same-tree fixtures: immediately preceding supported release and the oldest supported baseline or explicitly required checkpoint, with representative existing data and unchanged unrelated containers. Test a skipped-version path when a later release exists. Fresh install is separate. Repeat destructive failure/rollback, updater handoff and offline recovery acceptance when those mechanisms change materially; keep their normal regression coverage.
- [ ] Verify installer, offline recovery package, local recovery, desktop/mobile update status and failure handling. Record hosted native evidence separately from live appliance tests.
- [x] Choose the next version deliberately (including a breaking-version bump if needed), document supported upgrade paths and limitations, and keep the existing release draft safeguard until a tested replacement can enforce those paths. Publish only after exact-main evidence and separate approval.

This milestone supersedes the proposed unconditional v1.2.1 bridge requirement above, not the safety checks or the unresolved live failure investigation. No production support claim, source change, new release or appliance reset is implied by this plan.


Implementation update (December 10): #276 merged (`5da24e5`). Standalone image packaging passed both exact-head Core runs ([push](https://github.com/ramseys1990/AfterGrid/actions/runs/48590559631), [PR](https://github.com/ramseys1990/AfterGrid/actions/runs/48590602133)), UI and community-policy checks. This confirms a separate build target and identical engine files, not independent update activation. #277 adds the versioned local launcher, initial installation/resume and retained exact image selection. Its first expanded native bootstrap/resume check passed on [Core push](https://github.com/ramseys1990/AfterGrid/actions/runs/48598736894); broader lifecycle was still running. Rebase on the merged packaging commit and repeat acceptance, including offline persisted status without a core or worker. Full installer integration is not yet validated. Browser dispatch still uses the existing worker; offline recovery packages and updater replacement are not yet integrated. No new release or appliance changes.


Updater work: #278 replaces #277 on the merged packaging baseline. Earlier exact head `ee84584` passed the native standalone/bootstrap/status/handoff checks and unit tests on both [push](https://github.com/ramseys1990/AfterGrid/actions/runs/48604896211) and [PR](https://github.com/ramseys1990/AfterGrid/actions/runs/48604914686), with the rest of the lifecycle still running at inspection. Added a retained-previous fallback and a disposable missing-image recovery check; those new checks are pending. #279 introduces separate release approval and verified downloads, then reuses existing portable-image normalization to remove input tags and verify approved config/layers before any load. Earlier download head `1b030f7` passed unit tests and UI; native normalized load is newly added and unverified. The release config digest and actual local Docker image ID must be bound explicitly, including differing storage engines. Do not enable independent write dispatch until approved-artifact loading, shared transaction exclusion and exact executor cleanup are integrated. Both branches are still drafts. No appliance changes or publication.


Independent updater progress: #278 merged (`88c0c28`) after all five exact-head workflows passed, including [native Core acceptance](https://github.com/ramseys1990/AfterGrid/actions/runs/48611384683). Initial selection, resume, offline status, local image handoff and missing-image fallback passed on disposable runners. These do not establish a production upgrade path. #279 passed unit, UI and both native archive admission steps; remaining lifecycle checks and reconciliation with the merged launcher are pending. #280 adds shared exclusion for browser write dispatch using the existing host selection lock, without a Compose topology change or resident service. Its native browser contention test and lifecycle checks remain pending. The detached executor still uses the worker image until transaction identity and terminal cleanup are updated. No release or appliance changes.


Independent execution: #280 now selects the separately installed updater for discovery, preparation, application and terminal cleanup, under the shared host lock. Apply requires the exact successful preparation container (same image, commit, command and terminal state). Cleanup retains the existing exact-container checks, using the frozen selection for the independent path. Initial dispatch-capable image is version 1.0.1; installations with a missing or invalid known launcher selection fail closed. Only pre-foundation installations without launcher evidence retain the legacy worker path temporarily. The native HTTP test now builds and selects a real independent updater and asserts that both detached executors use it across two core/worker replacements, with app/data preservation and lock contention. This expanded implementation is not yet validated. Status polling still uses the worker's compatible receipt reader; offline local status is independent. #279 remains pending full lifecycle results. Authenticated replacement selection, release compatibility and offline recovery still require integration and validation.


Independent updater progress: #280 merged (`cc7640c`) after all five exact-head workflows passed, including [native guided recovery and HTTP dispatch acceptance](https://github.com/ramseys1990/AfterGrid/actions/runs/48621916892). The native HTTP fixture exercised two independent-updater core transitions with Kiwix and Kopia running. #279 also passed all four exact-head workflows ([Core PR](https://github.com/ramseys1990/AfterGrid/actions/runs/48611297397)); carry forward its release verification and tag-free archive normalization on the merged #280 baseline, preserving both native CI checks. The integrated branch adds staging of a specifically required approved updater, rechecking approval after download, private bounded normalization, tag-free Docker loading and exact config-to-local-image identity verification. Native acceptance now uses the actual staging helper with a disposable publisher fixture; integrated tests pending. The helper does not change selection, and no real updater release is published. Remaining: compatibility metadata and authenticated handoff under the shared lock, baseline/structural upgrade acceptance, offline recovery integration and release approval.


Updater compatibility and handoff: #281's push runner passed unit and native archive staging checks; its PR run failed an existing offline collection test because real free storage changed by 4096 bytes between two reads (940 passed, 4 skipped). The test now uses a fixed disk-usage fixture; production storage checks are unchanged. Combined validation remains pending. The next stacked branch adds an empty, versioned core compatibility record tied to the same immutable approval commit and exact target digests, with a minimum supported source and updater version. The stable launcher stages a required approved replacement through the currently selected image and holds the shared lock through selection; a sufficient updater is reused. The native fixture now attempts a verified replacement using an isolated publisher fixture before two actual browser updates, and checks reuse on the second transition. This is not yet validated or connected to the browser's automatic first step; a long download must use detached execution rather than an HTTP request. No supported baseline or updater offer has been published, and no live appliance was changed.


Automatic handoff: #281 corrected the nondeterministic storage test and both exact-head unit/native archive admission runs passed; broader lifecycle was still running at inspection. #282's prior head passed unit, packaging, archive admission and UI checks, with guided recovery still running. Expanded #282 now uses one fixed detached handoff helper launched by the existing authenticated prepare request. It verifies the installed launcher, holds the shared selection lock through compatibility check, optional authenticated replacement and exact prepare launch; apply requires both successfully exited executor identities. Status reports the coordinator through the existing preparation state and sanitized progress steps; failed or ambiguous helpers remain for inspection. Terminal cleanup retires only exact successful helpers. The native HTTP fixture now removes its manual launcher invocation, checks automatic handoff and selected-image reuse across two updates, and retains application/data checks. These latest changes require combined validation, including the expanded native fixture. Bundled updater version 1.1.0 denotes the new handoff capability; this is a development version, not a published release. No supported baseline or appliance change.
