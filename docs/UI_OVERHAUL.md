# Phase 4 — UI overhaul and theme extensibility

Status: Phase 3 closed at 13/13 on 2026-11-28. Operator approved the standalone UI design and Overwatch default; PR #23 merged. Production integration is underway in focused slices. Target 0.9, before 1.0. See [marketplace roadmap](MARKETPLACE.md). Keep Phase 3 evidence and acceptance separate.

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
- [ ] Inventory existing routes, DOM components, API/security boundaries and UX evidence; map current features to the new navigation without losing functionality.
- [x] Approve representative household/admin/first-run desktop and mobile prototypes; select default theme.
- [ ] Implement shared tokens, shell, semantic status, cards, forms, buttons, accessible dialog, navigation and error components; local fonts/icons.
- [ ] Implement versioned theme schema, renderer, four built-ins and light/dark/system preference with safe fallback.

### 4B — Household experience
- [ ] Redesign guest landing, task categories, installed-tool search, favorites and core-only empty state.
- [ ] Redesign preparedness/knowledge, maps/routing, communications/PACE, supplies and learning/notes/media entry points without inventing capabilities.
- [ ] Implement responsive navigation, touch/keyboard access and clear local/offline state.

### 4C — Administration
- [ ] Redesign overview, applications catalog and dedicated application detail/native onboarding views.
- [ ] Redesign content/download and maps/routing management, inventory/household views.
- [ ] Redesign updates, backups/recovery and activity/job views with linked current verification evidence.
- [ ] Replace native confirm/alert with accessible in-page dialogs; retain explicit consequences, server-side checks, cancel and focus return.
- [ ] Preserve expanded sections, focus, selected filters and scroll across polling; operation-specific errors and next steps; clarify backup denominators/exclusions.

### 4D — Setup and personalization
- [ ] Redesign first-run wizard, progress, independent retries and interrupted-session/resume behavior; core-only default.
- [ ] Add Appearance settings (theme, light/dark/system, comfortable/compact, reduced motion, reset); independent browser choices and admin default.
- [ ] Implement bounded admin local theme import/export, schema/example and compatibility docs; invalid import and safe fallback tests.
- [ ] Verify custom-theme storage, core updates, backup/restore and browser preference persistence without adding a new service.

### 4E — Release acceptance
- [ ] Test all eight theme/mode combinations, system switching, high contrast, keyboard/focus, reduced motion, mobile/tablet/desktop and no horizontal overflow.
- [ ] Run shared functional regression: guest/admin boundaries, setup, native LAN sharing, lifecycle, maps, content, updates, backup/restore, jobs, error/retry and destructive confirmations; no regressions to existing guards.
- [ ] Verify physical LAN phone and desktop on designated test host with WAN unavailable; no CDN/external asset requests, themes load, native tools retain access, and core-only update isolation remains intact. Distinguish disposable/browser network blocking from physical acceptance.
- [ ] Publish user screenshots/appearance docs and acceptance evidence (revision, environment, actual results, remaining exceptions); update release readiness and hand off to 1.0 gates.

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
