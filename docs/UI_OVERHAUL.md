# Phase 4 — UI overhaul and theme extensibility

Status: Phase 3 closed at 13/13 on 2026-11-28. Operator approved the standalone UI design and Overwatch default; PR #23 merged. Production UI integration merged in PR #28 on 2026-11-28. Disposable browser and full native integration passed for the merged implementation; CT115 deployment and the physical phone LAN check passed. The operator verified phone and desktop LAN access with internet disabled. Target 0.9, before 1.0. See [marketplace roadmap](MARKETPLACE.md). Keep Phase 3 evidence and acceptance separate.

## Product direction

One AfterGrid portal, two experiences: a welcoming household launcher organized by tasks, and an authenticated operations/administration workspace. Use a shared shell, components, icons and consistent AfterGrid wordmark/tagline (Life beyond the grid). The tactical operations-center concept is the reference for the first visual implementation, not a mandate for a military-looking default. Support all four built-in themes, each in light and dark plus system-following mode. Theme and density change presentation, not permissions, data or functionality. No new service, frontend framework or identity provider is assumed; start from the existing bundled HTML/CSS/JS and FastAPI endpoints. Keep native app UIs and security intact. No public exposure or mandatory accounts for existing shared LAN resources.

| Theme | Design direction | Starter palette (subject to contrast testing) |
|---|---|---|
| Outpost | Modern outdoors/preparedness; topographic texture, warm surfaces, rounded cards | Pine #263F34, sage #829477, sandstone #D5BF97, canvas #F2EFE6 |
| Essential | Minimal consumer technology; generous spacing, restrained accents | Ink #222936, blue #3978EF, pale gray #F8F9FB |
| Fortress | Industrial/rugged; graphite, steel, amber, sharper corners | Graphite #15181B, steel #30353A, amber #ECAA39 |
| Overwatch | Tactical operations center; charcoal, olive, green, subtle grid/topographic patterns | Near-black #101713, olive #233829, green #9ECB85, slate #35483A |

Approved default theme: Overwatch (dark), with all four available without download. Shared logo across themes. No invented telemetry: mockup readiness percentage, battery/power, mesh connectivity and inventory counts are illustrative, not acceptance claims. Show observed state, source, timestamp, unavailable/not configured/not installed distinctly; distinguish internet reachability, LAN access, app readiness and offline content presence. Do not expose private inventory, backup metadata or diagnostics to anonymous LAN visitors.

## Information architecture

- Household home: installed/accessible tools, favorites (local), search app names/tasks, clear offline availability; knowledge, maps/navigation, communications/PACE, supplies/recipes, education, notes/media. Hide absent optional tools or explain them without exposing administration; core-only empty state links to admin setup. Do not imply searching third-party content globally.
- Administration: overview and actual health; installed applications and catalog/detail views; content and regional maps/downloads; households and inventory; updates; backup/recovery; settings/appearance; activity/jobs and advanced diagnostics. Accessible desktop sidebar and responsive mobile navigation. Native setup stays browser-first with explicit LAN sharing, native credentials, private access warnings and safe retry.
- First run: welcome/local administrator; optional app selection (nothing selected by default); review prerequisites/storage; real persistent job progress and independent retry; ready/next native setup actions. Skip to core-only. Do not reimplement Compose progress or change installer protocol.
- Application details: human-readable purpose plus upstream name, readiness, native login and LAN sharing, storage and data retention, lifecycle actions, backup/verification, approved updates and logs. Separate uninstall from destructive deletion; no silent installation.
- Map/routing, communications, PACE, inventory, content and recovery pages: reuse working APIs and native views. Preserve map keyboard/touch interactions and native app data. Keep advanced actions behind appropriate admin authorization, not simply hidden by CSS.

## Versioned theme contract (v1 target)

Use semantic CSS custom properties generated from a small validated declarative JSON manifest. Built-ins and local imports use the same schema and renderer; no arbitrary CSS/JS, HTML, remote URLs, templates, scripts or executable hooks. Proposed manifest fields: schema_version, id (namespaced, unique, bounded), name, version, author, description, license, theme_api compatibility, light/dark token maps, bounded style enums (radius, supported bundled fonts, approved patterns). Include foreground/background/surface/muted/border/accent/on-accent/focus/disabled and semantic status tokens or safe derived defaults; enforce accessible contrast for meaningful text, controls and focus. Semantic warnings and confirmation controls cannot be suppressed or recolored to misleading states; state is never color-only. Density and reduced motion are independent preferences, with accessible minimum target sizes. Start with bundled assets and predefined patterns; future package artwork restricted to bounded, validated local raster formats (no arbitrary SVG/HTML/fonts in v1 imports). Treat text metadata as data and escape it. No network fetch on theme activation.

Support browser-local preference per device, system mode using prefers-color-scheme, admin-defined installation default for new visitors, reset to built-in safe theme, and resilience to unknown IDs, invalid data or missing package. Store only non-sensitive preferences in browser storage; no new user identity model. Persist installed custom themes and admin default in reviewed core storage; include them in existing backup/recovery coverage and migration tests. Theme import/export restricted to appropriate admin installation and nonprivileged local selection; validate schema, size, identifiers, versions, token types/values, duplicate paths and safe storage; no overwriting built-ins or path traversal. Use plain JSON import first; defer package archives, custom font upload and theme editor until needed. Export round-trip and fallback must work without WAN. Provide documented example/schema and contributor guide before 1.0, but do not promise indefinitely stable pre-release schema. Future marketplace uses this same validated import path.

## Master checklist (prototype approval complete; runtime acceptance tracked separately)

### 4A — Design foundation
- [x] Inventory existing routes, DOM components, API/security boundaries and UX evidence; map current features to the new navigation without losing functionality.
- [x] Approve representative household/admin/first-run desktop and mobile prototypes; select default theme.
- [x] Implement shared tokens, shell, semantic status, cards, forms, buttons, accessible dialog, navigation and error components; local fonts/icons.
- [x] Implement versioned theme schema, renderer, four built-ins and light/dark/system preference with safe fallback.

### 4B — Household experience
- [x] Redesign guest landing, task categories, installed-tool search, favorites and core-only empty state.
- [x] Redesign preparedness/knowledge, maps/routing, communications/PACE, supplies and learning/notes/media entry points without inventing capabilities.
- [x] Implement responsive navigation, touch/keyboard access and clear local/offline state.

### 4C — Administration
- [x] Redesign overview, applications catalog and dedicated application detail/native onboarding views.
- [x] Redesign content/download and maps/routing management, inventory/household views.
- [x] Redesign updates, backups/recovery and activity/job views with linked current verification evidence.
- [x] Replace native confirm/alert with accessible in-page dialogs; retain explicit consequences, server-side checks, cancel and focus return.
- [x] Preserve expanded sections, focus, selected filters and scroll across polling; operation-specific errors and next steps; clarify backup denominators/exclusions.

### 4D — Setup and personalization
- [x] Redesign first-run wizard, progress, independent retries and interrupted-session/resume behavior; core-only default.
- [x] Add Appearance settings (theme, light/dark/system, comfortable/compact, reduced motion, reset); independent browser choices and admin default.
- [x] Implement bounded admin local theme import/export, schema/example and compatibility docs; invalid import and safe fallback tests.
- [x] Verify custom-theme storage, core updates, backup/restore and browser preference persistence without adding a new service.

### 4E — Release acceptance
- [x] Test all eight theme/mode combinations, system switching, high contrast, keyboard/focus, reduced motion, mobile/tablet/desktop and no horizontal overflow.
- [x] Run shared functional regression: guest/admin boundaries, setup, native LAN sharing, lifecycle, maps, content, updates, backup/restore, jobs, error/retry and destructive confirmations; no regressions to existing guards.
- [x] Verify physical LAN phone and desktop on designated test host with WAN unavailable; no CDN/external asset requests, themes load, native tools retain access, and core-only update isolation remains intact. Distinguish disposable/browser network blocking from physical acceptance.
- [x] Publish user screenshots/appearance docs and acceptance evidence (revision, environment, actual results, remaining exceptions); update release readiness and hand off to 1.0 gates.

Do not mark checks complete based on design images or unrun tests. Use focused PRs and keep real-machine validation separate. Existing [Phase 3 roadmap](ROADMAP.md#phase-3-master-checklist--installation-and-deployment) remains authoritative for current deployment work. Native application theme settings are optional upstream features, not part of the core theme guarantee. No marketplace polling, community module admission, content marketplace, theme editor or additional infrastructure is required to complete Phase 4 or 1.0.


## Runtime integration — first slice (2026-11-28)

Phase 3 is closed; no need to reopen deferred acceptance. Approved prototype PR #23 is merged at 4eeba67d558cf3a87b22b10f4f1d0ea8c82a7f66. I1 adds explicit local CSS/JS assets and fixed built-in preferences to all four existing core-served pages. All eight palettes match the approved prototype; unknown or malformed preferences safely return to Overwatch dark. No custom imports, admin default persistence, schema migrations, new authentication, API writes, or native UI changes in this slice. Existing map styles and tiles are not themed. The original portal structure and IDs remain intact. Source-level palette/persistence/asset assertion bodies passed; actual built-image, core browser regression and real LAN validation remain outstanding. Do not mark the broader shared-shell, versioned custom-theme or appearance acceptance items complete from this limited change.


### Runtime shell slice I2 — 2026-11-28

I1 merged in PR #27 (29efd2d754fccf56e39ef23457c87859bea11f35) after Core checks 46145565838 passed, including the real portal appearance and offline map browser journey. Real LAN deployment remains unverified.

I2 introduces the approved mark, sticky header, role-aware desktop section rail, mobile bottom tabs and existing-section grouping. Desktop initially shows All; mobile starts at household overview or pending optional-app setup. The authenticated role comes from existing status; guest cannot select System, Activity or Setup. Existing server permission checks and hidden attributes remain authoritative. Resources groups content/maps/routing/downloads and households; System groups updates and backup; Activity groups installation summary and jobs. Selection changes reuse existing DOM, preserve entered form values, and preserve app/household fragments. Existing 115 IDs are retained with no duplicates; no API path count changes. Focus and breakpoint behavior are covered in extended real-browser tests. Source syntax and three role navigation cases passed; full browser regression, rendered review and live LAN acceptance remain pending. This slice is not the entire approved shell or completed household/admin redesign: collapsible rail, portal search, catalog details, finer subpage sections and broader polling/focus work follow in focused changes.


#### I2 follow-up — navigation and catalog discovery

The existing shell PR #28 also adds the icon-labelled compact desktop rail (browser-local preference), mobile tab icons, and an explicitly dismissible local search dialog (Ctrl/Command+K, Enter, Escape and focus return). Search uses existing public module metadata and role-appropriate portal destinations, never queries native/private content or adds network requests. It reveals the target section and clears catalog filters for direct application navigation. The catalog now filters the existing real module cards by text, category and exact reported status, retains desktop grid/list preference, and preserves expanded backup/version details through re-render without retaining credential text. Mobile uses a single column; no module state, availability or storage estimates are invented. Source checks passed: JavaScript syntax, all 115 prior HTML IDs retained with no duplicates, exact API path multiset unchanged, role-filtered search and representative catalog filter assertions. Browser regression tests now exercise the controls; exact-head rendered/CI and live LAN acceptance remain pending. Full application details/lifecycle redesign, finer resource and system sections, household favorites and persistent notification features remain separate work.


#### I3 first application detail slice — 2026-11-28

PR #28 now provides compact application browsing and focused details using the existing real module card, not a duplicate implementation or additional backend endpoint. Service contains the existing open/native onboarding, LAN sharing and routine lifecycle actions. Maintenance contains existing backup source plans, snapshot/verification, image history and update operations. Advanced separates container removal and retains the exact original data-preservation confirmation. Guests get service only; maintenance/removal are generated only for authenticated administrators, with existing server checks unchanged. The desktop All view remains a compatibility escape hatch and retains existing controls. Back preserves catalog filters; search and existing app fragments open the detail. Navigation clears revealed native credentials and discards stale credential responses; prior-role cards are cleared before rendering the new role. No credentials are persisted. Source verification confirms JavaScript parses, all 115 original HTML IDs remain unique and present, the exact API path multiset is unchanged, and all 39 original confirmation call tails match. Added browser cases exercise guest/admin detail tabs, removal warning, focus return and compatibility view. Full exact-head browser, rendered and live LAN verification remain pending. This does not yet close the whole I3 gate or Phase 4 master checklist row; actual native operational journeys must still be validated.


#### I4 resource workspace slice — 2026-11-28

PR #28 adds focused Library, Map downloads, Routing, Downloads, Households, Live inventory and Connections views. Household visitors see only the shared directory; private inventory and administration tabs use the existing authenticated role and underlying authorization. The resource view retains existing DOM/form state and the All compatibility view; selecting a discovered native location reveals the existing reference editor. The real offline map gains Map only, Route, Places, Saved plans and All tools sections without replacing its map instance, routing data, overlays or local tile requests. Desktop defaults to All tools; mobile defaults to Map only. Communications gains PACE, Devices, Services and All sections with real PACE stage content in responsive cards; no device telemetry or simulated readiness is introduced. Desktop defaults to All and mobile to PACE. Source verification: all 152 original IDs across index/maps/communications preserved, no duplicates, all 44 existing confirmation call tails and exact API path multisets unchanged, all three JS files parse. Isolated resource selection assertions pass for guest, denied admin-only selection, administrator library/connection selection and All. Extended real browser tests cover resource-role tabs, retained form drafts, local map controls and guest/admin communications views. Exact-head browser CI, rendered visual review and live LAN validation are outstanding; do not mark I4 or broader resource acceptance complete. Maintenance, first-run and custom-theme integration remain separate.


#### I5 maintenance and activity slice — 2026-11-28

PR #28 adds focused Core updates, App updates, Backup health, Repository, Retention, Schedules, Recovery and All system views, plus Installation, Recent jobs and All activity views. The existing controls, backup evidence, eligibility, exact snapshot verification and recovery inventory remain authoritative. Health is the default system section; recent jobs is the default activity section. Search and deep links reveal the appropriate subsection. The shared recovery result remains alongside both snapshot and inventory operations; verification is never implied by capture success. Unchanged installation/job responses no longer replace their DOM on every poll; changed jobs retain open log sections and restore focused log summaries where possible. Post-logout job responses are discarded. No new scheduling, update or backup operations, API calls or permission changes. Source checks passed: original 115 dashboard IDs retained and unique, exact API path multiset and all 39 original dashboard confirmation call tails unchanged, JS parses, and isolated role/section assertions pass. Extended browser tests exercise system and activity selection without triggering maintenance operations. Full exact-head regression, visual review and LAN acceptance remain pending. Next: browser setup wizard, then bounded local custom themes and production acceptance. Do not mark the broader I5 acceptance gate complete yet.


#### I6 first-run wizard slice — 2026-11-28

PR #28 introduces the existing administrator setup as step 1, optional applications as step 2 and explicit review as step 3. Both desktop and mobile open pending setup directly for an authenticated administrator. Nothing optional is selected automatically; a visible count distinguishes core-only from selected services. Users can review core-only setup, choose available essentials explicitly, clear selections or return from review with selections intact. Confirmation uses the existing first-run API. A server-saved unconfirmed selection (including an empty array) is immutable and can only be retried exactly; no alternative selection or duplicate batch is created. Confirmed optional selection opens the actual installation summary and retry/progress evidence; confirmed core-only selection opens overview. Storage totals are explicitly not estimated; native setup, LAN sharing and content requirements remain visible. No credentials or draft choices persisted to browser storage. Source verification passed: all 115 original dashboard IDs retained and unique, exact API path multiset and 39 original confirmation call tails unchanged, JS parses. Six isolated wizard assertions passed (default empty, core-only review without submission, selected review without submission, retained selection, saved-empty lock, exact empty replay and overview). Disposable Compose smoke now exercises real browser selection/review and submits the existing Kiwix/Homebox batch, then checks idempotent API replay and waits on the exact Kiwix job. The actual core-only submission is not exercised by that browser fixture, which must install two modules for the remaining lifecycle tests; existing backend tests and separate live acceptance remain applicable. Full exact-head browser CI, rendered review and LAN acceptance are outstanding. No I6 acceptance closure yet; custom theme management and comprehensive production acceptance remain.


#### I7 local theme management slice — 2026-11-28

PR #28 adds a local installed-theme page reached from Appearance, with plain JSON import from file/paste, export of installed packages or editable starting palettes, removal, administrator-defined installation default and browser-local selection. The existing SQLite core database holds at most 16 custom themes, each limited to 16 KiB. Server validation requires exact v1 fields, namespaced IDs, bounded metadata, nine six-digit hex color tokens per mode, integer radius and 4.5:1 text contrast for both palettes. Duplicate JSON fields, built-in replacement, unknown schema, arbitrary CSS/JS/HTML, URLs and archives are rejected. CSS is generated only from validated tokens and served by a same-origin stylesheet; existing CSP remains unchanged. Public reads expose only normalized theme packages and the default; import, removal and default writes require existing administrator authentication and same-origin checks and respect existing recovery maintenance admission. No marketplace, external fetch, new service or custom assets. Removed or invalid theme IDs fall back to a valid installed default or Overwatch; reset explicitly selects Overwatch dark. Existing whole-core SQLite export includes both theme tables; test coverage checks export contents, session exclusion and restart persistence but real restore acceptance is still outstanding.

Five appearance assertion groups passed through an independent JavaScript adapter (approved palettes, malformed preferences, local assets, installed choices and template parity). Added Python validation/API/export tests and real disposable browser import, selection, reload, export, removal and guest-denial tests; full CI has not yet executed these. Theme Studio's graphical editor is not promoted to runtime in this slice; editable JSON templates provide the bounded creation workflow. Existing native application branding is unchanged. Freeze further feature expansion and resolve exact-head regression and rendered/LAN acceptance before marking Phase 4 complete.


#### I8 acceptance preparation — 2026-11-28

Feature expansion is frozen. Source review identified a core-only startup defect: unavailable worker job history prevented the portal from completing its refresh. The refresh now reports the missing history and continues into the existing module catalog and first-run flow; existing backend authorization and operation eligibility are unchanged. Application detail tab controls are no longer recreated when their set is unchanged, preserving focus; catalog refresh is hidden during focused detail views.

Added a separate Production UI checks workflow with real FastAPI and Chromium against disposable local core data and an intentionally unavailable worker, not a mock HTTP API. It tests real administrator creation, actual empty first-run submission, guest/admin navigation and all eight built-in palettes across mobile and desktop; captures screenshots without entering production credentials. Python theme tests and Node appearance tests also run here independently of Docker. The existing full Compose lifecycle regression captures additional native portal, map, route, inventory and application screenshots. Both artifacts are retained for review even if a subsequent test fails. No running native workloads or CT115 are modified. The new workflow does not replace native lifecycle, theme restore, disconnected LAN or physical acceptance. Exact-head CI and screenshots have not yet been received; do not close Phase 4 or deploy until defects and acceptance evidence are resolved.


#### I8 visual refinement pass — production screenshot review

The successful Production UI checks run 46154863774 at 2624c83 produced 22 screenshots. Review found the interface functional but overly text-heavy, with excessive mobile scrolling, a four-plus-one desktop card arrangement and weak theme differentiation. Operator approved simplifying copy and presentation. This pass replaces the overview with six icon-led task cards (three columns desktop, two mobile), one-row mobile header, focused Overview default on desktop, repeatable launch shortcuts, compact accessible app catalog (guest only sees accessible running apps), and grouped core/worker/recovery controls. The All compatibility view remains explicit. Overwatch gains a subtle tactical grid, Outpost contour-like pattern, Fortress diagonal accent and Essential remains plain. All are local CSS; imported palettes remain supported. Dashboard explanations are consolidated behind About these indicators; safety-critical warnings, same-origin and permission checks, native account boundaries and 39 existing confirmation calls remain intact. Static portal paragraph copy reduced from 923 to 539 words (42%, before additional map/communications/theme copy reductions). All 152 existing portal IDs retained; JS syntax, original API request paths and confirmation strings checked. Browser regression expectations updated for Overview default, guest catalog, repeated shortcuts and compact mobile layout; new rendered evidence is required before claiming visual acceptance.

Further polish candidates, not new release blockers unless testing exposes a defect: native application brand icons; stronger zero-data and partially installed states; screen-reader and long-label review; populated map, inventory, communications and maintenance screens; measured mobile scrolling on real devices. Avoid fake readiness scores and additional status prose. Finish acceptance of the revised head before merge; prior successful screenshots do not certify the new code.


## Merged runtime acceptance and release handoff — 2026-11-28

PR #28 merged at `8e548426e0cb62608f66a8758e3ea146ee29fe14`. [Core checks 46171375756](https://github.com/ramseys1990/AfterGrid/actions/runs/46171375756) passed at `0f218a8`, including 312 Python tests (one skipped), native lifecycle, recovery startup and guided recovery, and the actual Chromium map/route/places/saved plans/guest journey. The disconnected replacement archive step was skipped in that run. [Production UI checks 46180988165](https://github.com/ramseys1990/AfterGrid/actions/runs/46180988165) passed at `608aabe`, including 20 expanded sidebar combinations, core-only setup and theme rendering. The compare from the successful native head to the merge head changes only `tests/browser_core_only.py`. Native screenshot artifact 15274242629 and final production artifact 15277162580 provide rendered evidence, not physical LAN acceptance. No new native application service or authentication provider was added.

The conservative master checklist is now 10/20 complete. Remaining rows are partially implemented or unverified: shared components/in-page confirmations, household favorites, polling/focus/error behavior, appearance regression, custom theme recovery/update continuity, broader accessibility, functional acceptance exceptions, physical LAN and user documentation. Do not count a partial row as complete. The earlier phase 3 gate is closed, not reopened. Release decisions must explicitly resolve or defer remaining scope rather than imply it was validated. A follow-up fixes the reduced-motion handler dropping the installed custom palette and adds a real-browser regression; that change still requires verification.

### CT115 live deployment — 2026-11-28

The operator approved commit `083a8171d5a4a5233f6777e513467d7e49cf08d1`. The GitHub archive SHA-256 matched independently in the development workspace and CT115 (`253c6ec7d998535f1a03a998f30fac5b8bb063bc3088a8ff6e0b416dcc7a515c`). The installed source matched the reviewed digest (`56cc84b6883528c40e4f20b2e898f3943dd7944c3e7c301cbcbb520fdec932eb`).

The protected browser updater verified both backups, sealed the recovery inventory, promoted the release and completed maintenance. Both core services reported healthy. The signed-in administrator session survived activation. All eight independent application containers retained their IDs, image IDs, start times and running states. Desktop navigation collapsed and expanded, and the appearance selector listed all four built-ins with Overwatch selected.

[PR #29 targeted UI checks](https://github.com/ramseys1990/AfterGrid/actions/runs/46182385699) and the [full Core rerun](https://github.com/ramseys1990/AfterGrid/actions/runs/46182385757) passed. These runs supplement the live deployment evidence.

The operator confirmed on a physical phone over the LAN that AfterGrid displayed its bottom navigation and Kiwix displayed and opened an article. This verifies post-deployment phone access. The Kiwix browser check during activation was inconclusive. The operator repeated the phone check with internet access disabled and confirmed both bottom navigation and Kiwix article loading. The operator also confirmed the desktop portal, theme switching and Kiwix article loading with internet access disabled. Together with the earlier container identity comparison and disposable browser checks for external requests, this completes the LAN acceptance row. Phase 4 is now 12/20. Live guest navigation, appearance interactions and persistence, custom theme recovery and update continuity, and representative native, map and PACE workflows remain open. At deployment, the checklist was 10/20.

### Household favorites

PR #33 completes the household landing row. The app catalog offers a browser-local favorite toggle and the household overview links to favorites that are currently accessible. [Production UI checks](https://github.com/ramseys1990/AfterGrid/actions/runs/46194205646) passed for adding, removing, reloading, stopped apps and administrator-only app visibility using disposable catalog fixtures. Phase 4 is now 11/20. CT115 live favorite persistence was verified in the bundled update below.

### Polling and keyboard focus

PR #34 preserves focus on matching activity and download controls when rows change. When a focused action disappears, focus moves to its containing panel without scrolling. Unchanged download responses leave the rendered controls in place. [Production UI checks](https://github.com/ramseys1990/AfterGrid/actions/runs/46196005807) verified that job logs stay open, retry focus survives a job update, and focus falls back to the panel when retry becomes unavailable. Broader polling, operation-specific error guidance and backup coverage wording remain open. Phase 4 stays at 11/20.

### CT115 bundled UI update

The operator approved `3890999a50ea8e676e283ac4879c979f30d78dbd`. CT115 verified the archive and extracted source, created and verified protected core and worker backups, sealed recovery inventory, and promoted the release. The installed source digest matched `ccab3a447367fd132d6e1534ff12830f312d27e866ac35db0dcd4ec84e11be35`. Both services were healthy, the administrator session survived, and all eight independent containers retained their IDs, images, start times and running states. The in-page Finish maintenance confirmation cleared maintenance. The desktop search control measured 360 px and opened its dialog. The Kiwix favorite persisted across reload in the administrator browser. Activity polling focus was verified in disposable Chromium, with live polling acceptance still open.

### Appearance settings and live verification

Open **Appearance** in the portal header to choose a theme, color mode, density, and reduced motion for this browser. **Reset appearance** clears your local choices. Use **Installed themes and management** to view installed themes. An administrator can set the default for browsers without a saved theme choice.

On CT115 at `3890999a50ea8e676e283ac4879c979f30d78dbd`, all four built-in themes applied in both light and dark modes. Reload retained the selected theme, Follow system, Compact density, and Reduce motion. Reset restored Overwatch dark, Comfortable density, and normal motion. The existing [theme API regression](../tests/test_ui_themes.py) covers setting and serving an administrator default, and the [production UI suite](https://github.com/ramseys1990/AfterGrid/actions/runs/46204050749) provides disposable browser evidence. Phase 4 is now 13/20. The broader accessibility matrix and custom-theme recovery and update continuity remain open.

### Shared dialogs, accessibility, and release evidence

PR #36 shares the in-page confirmation dialog across the portal, maps, communications and theme management. Confirmation copy and server-side checks remain in place. [Production UI checks](https://github.com/ramseys1990/AfterGrid/actions/runs/46208188365) passed for all eight palettes at phone, tablet and desktop sizes without horizontal overflow, system color change, forced colors, keyboard search and confirmation focus, reduced-motion preference, and custom-theme storage and SQLite export recovery.

The [README screenshots](../README.md#screenshots--themes) identify the rendered revision and disposable environment. The CT115 deployment sections above record the actual live revisions and offline access tests. Phase 4 is 17/20. The open items are polling and error guidance, native custom-theme recovery and update continuity, and the complete functional regression. The [roadmap](ROADMAP.md) retains disconnected and clean-machine recovery and release documentation as 1.0 gates. PR #36 awaits live deployment on CT115.

### Custom-theme native continuity

The guided native step of [Core checks](https://github.com/ramseys1990/AfterGrid/actions/runs/46208188360) verified that an imported theme and its administrator default survived detached core promotion and a clean replacement restored from native Kopia snapshots. Browser-local preference persistence was verified separately in the Production UI suite. Phase 4 is 18/20.

### Polling recovery and backup coverage

PRs #34, #36 and #37 keep expanded output, existing catalog filters, and focus on refreshed retry and routing controls where the action remains available. Focus restoration avoids scrolling. Polling pauses during confirmation and keeps independent panels updating after an individual request fails. The portal identifies failed reads and explains automatic retry. Backup totals distinguish supported sources (including optional apps) from excluded sources. [Production UI checks](https://github.com/ramseys1990/AfterGrid/actions/runs/46208397482) passed, including independent download refresh and recovery after a failed activity read. Phase 4 is 19/20.

### Phase 4 closeout

[Core checks 46208188360](https://github.com/ramseys1990/AfterGrid/actions/runs/46208188360) passed the full shared regression at PR #36, including guided recovery and the Compose lifecycle smoke with the native Chromium journey. [Production UI checks 46208397482](https://github.com/ramseys1990/AfterGrid/actions/runs/46208397482) passed the subsequent polling-only change in PR #37. The checklist is **20/20**. The newer changes are on GitHub. CT115 live evidence above is for `3890999a50ea`; deployment of the closeout bundle is pending exact-release approval. The 1.0 disconnected and clean-machine recovery gates remain on the roadmap.

The operator approved closeout commit `df8be575d4fdeedd508c48dfdcb86f062a8b634b`, which was promoted on CT115 after verified protected core and worker backups. The installed source digest matched the reviewed candidate. The administrator session survived, the shared in-page confirmation completed maintenance, and both services reported healthy. All eight independent application containers retained their IDs, images, start times and running states.

## Post-release UI consistency and usability polish

Operator approved 2026-12-02 after v1.0.2 publication. Track [#199](https://github.com/ramseys1990/AfterGrid/issues/199) separately from historical Phase 4. Review the current main branch, not obsolete UI draft #39 (which has conflicts and mixes historical backend changes). Reuse the existing four-theme responsive design and native application boundaries.

- [x] P1 — Render and audit every current route/tab for guest and administrator, core-only and populated states, at phone (360/390 px), tablet and desktop widths. Capture evidence of concrete issues and prioritize them: home, navigation/All, login/setup, apps/detail, Library/Maps/Routing/Downloads, Communications/PACE, households/inventory, Marketplace, System/Updates/Backups/Recovery, Activity and Appearance/Theme Studio.
- [x] P2 — Correct shared inconsistencies: typography, headings, spacing/gaps, card and form layout, search width, button sizes and hierarchy, touch targets, icons, status language, modal confirmations, feedback/empty/loading/error states, focus and overflow. Remove unnecessary steps, duplicate actions, redundant labels and exposed diagnostics; use plain language and existing disclosures for advanced details.
- [x] P3 — Resolve page-specific defects with small changes to existing HTML/CSS/JS and theme tokens, especially visually inconsistent Maps, Communications/PACE and Marketplace. Preserve keyboard/touch map controls, persistent form state and native authentication; no new frontend framework, custom app fork or redesign.
- [x] P4 — Record rendered before/after results and focused browser regressions at mobile/tablet/desktop widths, all four built-in themes in both appearances and representative custom theme, guest/admin, core-only/populated, keyboard and offline scenarios. Keep permission/lifecycle regression checks; distinguish implementation from actual visual and physical-device verification. Refresh README screenshots if affected. Close when concrete findings are fixed or separately deferred with a reason.

Run the polish pass after release bookkeeping and before adding new UI features. Do not imply that untested screens or hardware have been validated.

### Initial source-review findings (P1/P2/P3; rendered validation pending)

| Finding | Location | Correction | Evidence needed |
|---|---|---|---|
| Search modal backdrop selector repeats the pseudo-element; browser ignores the rule. | Portal search, style.css | Use one ::backdrop selector and preserve dialog focus/keyboard behavior. | Browser computed backdrop and rendered modal screenshot. |
| A breakpoint change switches Communications to its default tab even after explicit selection. | Communications/PACE | Preserve the user's selected tab; apply responsive defaults only before manual selection. | Real PACE unsaved input and selected tab survive viewport change. |
| A breakpoint change hides or switches active map tools after explicit selection. | Maps | Preserve selected tool; resize existing map without replacing it. | Real map canvas, route input and selected tab survive resize. |
| Standalone Maps, Communications, Themes and Contributor have different header/chrome styles from the portal. | Tool pages | Review current screenshots and align shared visual language in a subsequent small slice. | Before/after desktop/mobile captures; no map interaction regression. |

Source inspection identifies candidates, not completed visual acceptance. First three corrections and targeted assertions are in the initial polish branch. Full rendered route/theme matrix and physical review are still outstanding.

### Rendered review — first visual findings

Inspected the actual Production UI screenshot artifact (run 47033596989, artifact 15685790670) for #202. The archive contains 54 captures spanning core-only setup, guest/admin portal, all four built-in theme appearances at three widths, Marketplace, geographic selection, updates/backup/recovery, contributor, Theme Studio, portable resources and search. Representative captures were visually reviewed; this is not a claim of exhaustive native route coverage. Some full-page captures show a sticky header at a scrolled position, not a duplicate header in the live UI; verify viewport position before interpreting them as defects. The unavailable-worker activity notice and synthetic release/Marketplace statuses come from deliberate disposable fixtures.

- Marketplace heading squeezed between two mismatched action buttons on mobile and widely separated on desktop: group actions, use secondary refresh, compact map-pack label, equal mobile widths.
- Map description inline link appears on its own line with orphaned punctuation: keep paragraph links inline.
- Region filter and transfer permission checkboxes appear centered above their labels: align as accessible compact checkbox rows, retain explicit confirmation.
- Installed theme cards touch each other and all export controls are primary: spaced responsive grid and secondary export/remove styling, preserve confirmation.
- Contributor paired fields shrink awkwardly and nested field groups lack spacing: responsive paired-field grid with full-width mobile fields and uniform vertical gaps.
- Portable resources and native setup still use legacy headers: extend the branded standalone header without changing access or native account setup.

Corrections are staged on the rendered-layout polish branch with browser geometry assertions. Reinspect after screenshots arrive; real populated native PACE/Maps acceptance and remaining page/theme matrix still open. No deployed system changes.

### Second rendered review — action hierarchy

Retrieved the #203 Production UI artifact 15685937926 (run 47035000237, 56 captures). Both PR and push Production UI checks passed. Inspected the updated Marketplace, regional search, Theme Studio, contributor, portable resource, central updates and recovery captures: equal Marketplace actions, inline link, aligned checkboxes, theme card gaps, full-width mobile fields and shared standalone headers are visible. The full-page sticky-header positions and mocked update/worker data are fixture artifacts, not production defects. Native setup/PACE/maps and populated coverage still require their native results.

Remaining observed issues: non-primary refresh/cancel/skip/navigation controls compete with primary actions; automatic title-casing overrides authored sentence-case labels; the transient activity refresh failure uses the same green status text as Core online. Corrected these on a focused follow-on branch using existing palette tokens; preserve explicit warnings, backup choices and confirmation behavior. Added browser style assertions for primary/secondary distinction and refresh-failure feedback. After-render verification pending.

### Native rendered review and control follow-up

Inspected all 14 native captures in #202 artifact 15685673972 (Core 47033596999, success), including real household and admin views, app detail/removal/maintenance, inventory, recovery, setup, offline map, route, multi-archive view, geographic filter and PACE. The map canvas is a synthetic native fixture; monochrome fixture map imagery is not a theme defect. No radio hardware or physical-device test is implied. Also inspected #204 artifact 15685678769 (Production UI 47036420562, success, 56 captures): primary update check versus secondary refresh, and clearly error-colored transient notice are visible. The duplicated header position in full-page screenshots is a sticky-scroll artifact. Confirmed action hierarchy remaining on native screens: PACE save versus clear/refresh/delete, route planning versus pick/clear, and inventory pagination. Follow-on changes reuse existing secondary and danger styles and map theme tokens, add native browser assertions for computed contrast between actions and mobile touch targets. Native re-render for this follow-on remains pending. Full scope closure still requires recording route/state coverage and explicitly deferring unavailable physical evidence; avoid endless cosmetic scope expansion.

### Post-release polish closeout — 2026-12-03

PRs #201–#205 are merged. #205 exact branch-push Core 47037925351/UI 47037925518 and PR UI 47037933520 passed. PR Core 47037933588 retry (job 144189403135) passed after an earlier DokuWiki form timeout; no test was waived. Native screenshot artifact 15687823938 was reviewed, confirming PACE controls, mobile route controls and header, desktop inventory and route layout. Prior sections document the actual before/after review of #202–#204. P1–P4 close for this bounded refinement pass, not a claim of exhaustive combinatorial coverage.

| Area | Evidence and limitation |
|---|---|
| Portal shell, Overview, app browsing, login/setup | Production UI and native Chromium journeys; phone 390, tablet 768, desktop 1440 (native 1280); 360px contributor/header check; responsive rail 851–1920. |
| Library, map discovery, routing, downloads, PACE and device views | Core-only fixture and native offline map/route/plan tests; native 390/1280; retained manual input and selection. No physical radio hardware test. |
| Households, inventory, module detail/removal, System/updates/backup/recovery and Activity | Admin and household permissions, populated native journeys and core-only fixture flows; independent polling/focus, optional backup and confirmation checks. |
| Marketplace, contributor, portable transfer, Themes and search | Production UI screenshots and browser assertions; all four built-in palettes in both modes at three widths, representative custom themes, keyboard and forced colors. Fixture data and sticky-scroll full-page captures are identified above. |

Deferred explicitly: an exhaustive cross-product of every route/tab, theme, role and viewport (including 360px across every native screen), physical phone/tablet and radio/device checks for this exact code, and fresh README marketing screenshots at the next actual release. These are not asserted complete; representative rendered/browser evidence and all identified concrete defects are accepted for this polish pass. Existing physical acceptance issue #166 remains independent. Open a focused follow-up for reproduced defects instead of extending this pass indefinitely. No live appliance was changed. Next: U1 dashboard customization, then U2 notification center.
