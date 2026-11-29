# AfterGrid community marketplace — post-1.0 roadmap

Status: operator approved simplified GitHub-hosted data-only marketplace. M1.1 and M1.2a–c source tooling/test evidence retained. Static catalog revision 1 published empty on GitHub; no production signing infrastructure or runtime marketplace is active. UI/theme groundwork is in [Phase 4](UI_OVERHAUL.md). Release labels below are provisional sequencing, not dates or promises. Keep core fully usable without marketplace access; no new daemon, identity provider, paid service or runtime framework by default.

## Goals and scope

A curated app-store-like catalog of optional modules, content packs and themes, with plain-language description, category, publisher, screenshots, version, license, compatibility, size, dependencies, permissions, storage estimates, installed state and available updates. Admins approve downloads, installation, updates, removal and sensitive permissions; household visitors may select installed themes locally. No marketplace account to browse/download; contributors use GitHub pull requests. Never require marketplace to boot, use local tools or recover. Do not bundle unrequested optional modules.

Public repository: [ramseys1990/AfterGrid-Marketplace](https://github.com/ramseys1990/AfterGrid-Marketplace), initialized and foundation merged. Keep official core/modules/four themes in AfterGrid; marketplace holds versioned contribution schemas, templates, manifests, catalog index, validation/publishing workflows and modest package release assets. Large licensed content points to reviewed upstream downloads, not mirrored to GitHub by default. Start with one trusted catalog. Do not introduce a marketplace backend, plugin runtime, arbitrary execution API, cloud accounts, telemetry, or arbitrary third-party repository support in the initial releases.

## Product experience and navigation

Add a dedicated Marketplace destination using the existing shared responsive shell and four built-in themes. Keep Apps for installed application management, Resources/Maps for actual use and download management, and Appearance for theme selection. Marketplace discovers packages and starts the same existing jobs; it is not a second lifecycle manager. Admin-only management and download approval; public household browsing is optional and limited to safe cached metadata. No new accounts or public exposure.

- Discover: curated featured packages, categories, useful empty states, local search, compatibility and installed/update filters. Avoid fake ratings, popularity counts or personalized telemetry.
- Categories: Modules, Content, Maps, Themes and Collections. Maps are a specialized content view, not a separate installation engine. Collections are declarative references to other packages, not executables.
- Details: name, publisher, official/reviewed status, license and attribution, version/release notes, source, local preview, compatibility, prerequisites, download/installed/temporary space, offline capability and limits, required permissions, backup coverage and actual installed state. Unknown values remain unknown. Show a clear reason and action for unavailable items.
- Install review: explicit selection, dependencies, version conflicts, free space including staging, native accounts/LAN exposure, permissions and whether the item can be exported. Nothing selected by default except explicitly accepted required dependencies. Batch review never silently approves new privilege.
- Installed/update views: link to the authoritative installed app, resource or theme; distinguish queued, downloading, verifying, importing, readiness, failed, installed and update available. Offer real measured progress when available, safe retry/cancel and plain-language errors. Never claim installed or offline-ready from download completion alone.
- Desktop: compact search and filters, readable cards/list and detail panels. Mobile: shared bottom navigation or More destination, compact controls, full-width detail views where appropriate, no oversized buttons or horizontal overflow. Use accessible labels, focus, modal confirmations and spacing consistently across themes.
- Offline: cached discovery with last verified date and explicit stale state; installed resources continue to open; unavailable downloads explain how to refresh or import locally. No external image/font request for installed themes or cached catalog browsing.

### Geographic discovery

Use a single full-world coverage map in Resources/Maps and a shared map-pack discovery component linked from Marketplace. Bundle a lightweight local geographic outline; use authoritative dataset region footprints, not approximate installed coverage inferred from names. Clearly distinguish installed and verified coverage, available but not downloaded (orange hatching), unavailable/unknown, queued/downloading and failed; include text/patterns beyond color. Track basemap, routing and other layers independently; coverage of one does not imply the others. Click or search region, inspect compatible packs, sizes, source/date, license and layer types, then use the existing download queue. Provide a list equivalent for keyboard and mobile. Update coverage only after verified import; do not imply global detail tiles are installed merely because the world outline is visible.

### Collections and creation

Initial collection examples (not committed packages): Essential Preparedness, Homesteading & Self-Sufficiency, Off-Grid Communications and Offline Education. Each is a versioned reviewed set of package references and optional recommendations with a plain-language purpose. Expand dependencies, deduplicate by identity/version, present required versus optional items, reuse installed compatible packages, show conflicts and total disk impact, and allow deselection of optional items before approval. Never uninstall shared dependencies or roll back unrelated user data on partial failure. Show per-item results and retry only failed items.

Theme Studio should reuse the existing validated theme contract and live preview. Later content and collection builders generate data-only manifests; a module contributor kit provides reviewed Compose templates, local validation and test instructions rather than allowing arbitrary code or container definitions through the portal. Export for GitHub submission, not direct unreviewed publication.

## Repository and distribution layout

Target separate repository structure (initial theme-only subset implemented; remaining folders and publishing tooling are planned):

```text
AfterGrid-Marketplace/
  catalog/          # generated index and advisories
  modules/          # reviewed versioned module manifests
  content/          # reviewed content manifests
  maps/             # geographic content manifests
  themes/           # validated theme manifests/assets
  collections/      # reviewed package references
  schemas/          # versioned JSON schemas
  templates/        # contributor examples
  tools/            # validation and deterministic catalog build
  .github/workflows/ # separate untrusted checks and trusted publishing
  CONTRIBUTING.md
  SECURITY.md
  README.md
```

The core repository retains the fixed curated GitHub origin, compatibility rules, worker policy and native import/lifecycle implementations. An independent executable-package trust model is deferred to M3. Marketplace contains reviewed metadata and artifacts, not authority to change core security rules. Use public GitHub release assets for small immutable packages; use reviewed upstream sources for large files and images, with exact digests, provenance and redistribution terms. No paid packages, advertising or hosted marketplace service in initial scope.

## Shared package/catalog contract

Freeze a small versioned schema at the foundation milestone; reuse local theme, module and content contracts. Initially distribute only data-only themes via one curated GitHub repository. Maintainers review each package/version and publish a static index with cumulative advisories and content-addressed artifacts through ordinary reviewed PRs, with deterministic validation and immutable package history. Use HTTPS from fixed official GitHub endpoints, resolve main to an exact commit, fetch index and artifacts from that commit, verify SHA-256, size, compatibility, and native importer validation. No production keys, TUF runtime dependency, signing ceremony or special publishing service in M1/M2. GitHub origin plus checksums does not independently authenticate the publisher against repository compromise; the reduced risk is accepted only for strictly bounded data formats. Verify protected main/review policy before accepting external submissions. No arbitrary catalog URLs or Compose execution.

Client fetches static index on explicit refresh or later opt-in periodic polling (proposed 24h, bounded timeouts/size/backoff, no telemetry). No network requirement at startup, no polling by default. Cache last successfully validated catalog atomically; preserve known-good cache on failures; show last refresh and stale status. Reject rollback, same-revision mutation, historical identity change and dropped prior revocation relative to local state. A fresh client cannot independently prove freshness. Require a fresh successful catalog refresh before online install/update; verify target identity and native validation again. Preserve installed packages and data on delisting; block new install/unsafe update of revoked or unlisted versions. No automatic installs. Community executable modules require separately reviewed authenticated distribution or core-shipped reviewed definitions and the restricted worker gate in M3. Never extend this data-only policy to arbitrary software.

Trust labels: Official (maintained by AfterGrid), Reviewed community (maintainer-approved version, not a security guarantee), Local/unreviewed (manually imported supported formats only). Local imports initially themes and supported content, never arbitrary Compose. Curated marketplace displays official/reviewed packages only. No trust escalation from author-supplied labels. Store installed versions, source, hashes and receipts locally; integrate with existing backup/recovery, and keep browser preferences separate.

## Staged milestones / master checklist

### M1 — Foundation and theme marketplace (proposed 1.1; after 1.0)
- [x] Create public marketplace repository, CONTRIBUTING, maintainer review policy, schema/examples, licensing and reporting/delisting process. Foundation policy only; runtime admission and external-submission branch protection verification remain open.
- [x] Define versioned data-only catalog/package compatibility, checksum/immutable version and advisory rules, deterministic CI validation and simple static GitHub publication. Empty revision 1 and staged package fixtures verified; actual external submission and core installation acceptance remain gated. TUF/key management deferred to M3 security review.
- [ ] Implement bounded manual refresh, optional 24h polling, conditional requests/backoff and verified local cache; no new service.
- [ ] Build marketplace browsing/search/filter/detail, publisher/compatibility/trust labels and separate installed/update states using shared UI components.
- [ ] Reuse Phase 4 theme manifest validation for curated theme download, preview, install, select, update, reset and removal. No arbitrary CSS/JS or new external assets; use safe fallback.
- [ ] Test fixed-origin commit-pinned index/artifact retrieval, checksums, corrupt/incompatible/replayed inputs, cache behavior without WAN, failed fetch, opt-in policy, core upgrade and recovery of installed theme. Document first reviewed community submission and install end-to-end.
Exit: an ordinary administrator can discover and install a reviewed theme and use it on a disconnected LAN; invalid/untrusted artifacts are refused and no startup or guest functionality depends on marketplace.

### M2 — Content and map packs (proposed 1.2)
- [ ] Define typed content manifests: category, supported importer/module, file metadata/size/checksum, upstream URL, version/date, region/language, license/attribution and source provenance; distinguish collection/preset from actual verified files.
- [ ] Reuse existing Kiwix catalog/archive, maps/routing and other reviewed native import paths; enforce explicit dependency, storage/temporary space estimates and download confirmation. No new generic downloader or arbitrary install scripts.
- [ ] Stage, verify, index and safely remove/restore supported content; preserve existing libraries; support interrupted transfers via existing mechanisms.
- [ ] Add full-world coverage discovery and accessible region list, shared geographic metadata, independent map/routing readiness, native downloader links and verified-import coverage transitions.
- [ ] Curate licensed sample content packs; verify distribution rights and source quality (especially medical/safety references, clearly indicate source and date). Respect upstream terms and avoid copying massive assets to GitHub.
- [ ] Test bad checksum, unsupported format, traversal, insufficient space, interrupted download, offline reading, removal/retention and backup coverage. Document USB/local import where supported.
Exit: discover and acquire a reviewed pack, verify native use offline, preserve prior content through failure and removal.

### M3 — Reviewed community modules (proposed 1.3)
- [ ] Extend the existing reviewed module.yaml/compose.yaml contract only where needed: ID/category/upstream, dependencies, supported architectures, readiness, bounded configuration, ports, persistent storage, native auth/LAN policy, backup/restore and update constraints.
- [ ] Design separately authenticated executable distribution (or core-shipped reviewed module definitions), admin admission and fixed worker review boundary for versioned installed definitions; review and validate fully resolved Compose configuration (including interpolation, dependencies, paths, profiles/extends/includes), not only raw YAML. Do not allow a downloaded manifest to authorize itself or alter worker guards.
- [ ] Default deny host privilege: Docker socket, privileged containers, host namespaces, arbitrary devices/capabilities, unrestricted host bind mounts, cross-app/core data, arbitrary scripts/builds, unreviewed images or dynamic command injection. Pin reviewed images by digest. Exceptional hardware permissions need explicit per-version maintainer review, bounded policy and admin consent; defer if cannot safely support. No arbitrary local Compose import.
- [ ] Contributor tests and manual review verify source provenance/license, lifecycle, genuine readiness, authenticated native access, data ownership/retention, backup/restore, offline behavior, upgrade/migration and uninstall. Supply chain review each version; reject unsupported native prerequisites rather than inventing orchestration.
- [ ] Integrate install/configure/update/uninstall with existing queue, Compose projects, port conflict protection, verified backups, no-pull recovery and isolation; no Docker socket in portal, no broad worker commands.
- [ ] Test malicious definitions and archive inputs, permissions, dependencies/ports/conflicts, failed lifecycle, no unrelated container/data changes, controlled update and backup/recovery on disposable Linux then designated real LAN host.
Exit: one reviewed community module operates through existing safe lifecycle, with actual native acceptance and documented permissions. Never certify arbitrary Docker images as safe merely because they are listed.

### M4 — Curated collections (proposed 1.4)
- [ ] Define versioned collection manifests with exact or bounded compatible references, required/optional items, no scripts and deterministic resolution; reject cycles and conflicts.
- [ ] Implement collection review with deduplicated dependencies, installed-package reuse, combined space estimates and explicit approval; reuse the existing queue.
- [ ] Verify partial failure and safe retry, preservation of shared dependencies/data, guest/admin boundaries and disconnected cached browsing.
Exit: an administrator can review and install a small curated collection without unnecessary duplicate downloads or unapproved changes.

### M5 — Creation tools (proposed 1.5)
- [ ] Theme Studio: local palette/token editor with live preview, both modes, contrast/focus checks, safe reset, validated import/export and contributor submission instructions. No custom code.
- [ ] Add data-only content and collection builders, contributor kit and manifest validator; export for reviewed GitHub submission rather than direct publication. Module kit does not grant arbitrary Compose execution.
- [ ] Verify exported artifacts round-trip through the same validators, invalid inputs are refused, and a representative community contribution can be reviewed and published.
Exit: users can create and share validated themes and declarative package metadata; maintainers retain publication control.

### M6 — Offline distribution (proposed 1.6)
- [ ] Portable package collection: selected checksum-validated data manifests/assets plus separately authenticated module manifests and required exact Docker images and prerequisites where applicable; verified local import with no internet fallback, explicit omissions/compatibility, reuse existing recovery/image save/load tools; do not conflate install pack with complete recovery.
- [ ] Test disconnected transfer via USB/LAN to independent compatible installation, exact integrity, install, native readiness and no source mutation. Preserve custom theme/package metadata in existing backup/recovery.
- [ ] Consider additional explicitly trusted catalogs only after real demand and a trust/security design review. Not committed scope.
- [ ] Exclude credentials, personal data and private application state from package exports by default. Respect upstream redistribution rights, list omissions, include exact dependency versions and integrity metadata, with authenticated metadata for executable modules, and distinguish package portability from Kopia recovery.
Exit: offline installations can import a verified package collection with all required local prerequisites; no WAN fallback, no unreviewed module execution and no personal data leakage.

## M1.1 evidence — 2026-11-28

[Marketplace PR #1](https://github.com/ramseys1990/AfterGrid-Marketplace/pull/1) merged at `099d8492f72e0d6031dee1bb84208a6bd8775530`. [Source checks run 46225349638](https://github.com/ramseys1990/AfterGrid-Marketplace/actions/runs/46225349638) passed on exact PR head `6f9761425b7ca7b441c0d0fef80fff145e3326d5`: dependency installation and eleven source validation tests, including hash/identity, unsupported type, traversal, duplicate keys, compatibility range, unexpected file, symlink, executable-field and insufficient-contrast refusal. The reference parser is byte-identical to core blob `6e33872740c3e0a3e0aabf98b186c1e72ee4113b` at AfterGrid commit `35c1c48508a93fe0a3c9f34d0e40239dd028ae8e`. The actual target core remains authoritative; no live installation, runtime acceptance or signed catalog is implied. Manifest schema is draft, theme-only and data-only; example digest is a deliberate placeholder; fixture is not a marketplace listing. Read-only test workflow has no publisher or signing credentials. Local clone could not run in the development environment; hosted runner evidence is the verified result. Master checklist: 1/28, M1: 1/6. Next: M1.2 deterministic authenticated catalog and trust lifecycle.

## M1.2a evidence — deterministic catalog candidate

[Marketplace PR #2](https://github.com/ramseys1990/AfterGrid-Marketplace/pull/2) merged at `9ea90d1bfe1dd34b264007ea24b32e037addbbe9`. [Source checks run 46225829526](https://github.com/ramseys1990/AfterGrid-Marketplace/actions/runs/46225829526) passed on PR head `53fe3bc0322193b9ca39dc60fd77c0183fd356fc`. Adds the versioned candidate schema, deterministic local generator from explicit review records, manifest and artifact checks, content-addressed targets, monotonic candidate revision/timestamp, persistent immutable history across delisting and fourteen additional unit tests. It does not authenticate review records, verify the asserted source commit or authenticate a previous catalog; the trusted release process must supply those inputs from verified history and a clean immutable source checkout. No catalog publication, production trust root, signing or core client behavior is enabled. Proposed authenticated distribution uses The Update Framework (TUF) rather than custom crypto; verify with disposable fixtures before approving any real root. Master checklist remains 1/28, M1 1/6; the combined M1.2 trust/publishing item is not yet complete.

## M1.2b evidence — disposable authenticated catalog

[Marketplace PR #3](https://github.com/ramseys1990/AfterGrid-Marketplace/pull/3) merged at `306bb98022f940b55d3c4dc09442639c63d0d469`. [Source checks run 46225995921](https://github.com/ramseys1990/AfterGrid-Marketplace/actions/runs/46225995921) passed at exact head `1decdc5ba7bf42b661d42e8a5601c256abb5aa43`. Ten new tests use Python TUF and ephemeral generated keys, an in-memory repository and client fetcher, pinned fixture root and actual candidate/theme bytes. Verified exact signed targets, corrupt catalog/theme/snapshot rejection, expired and incorrectly signed timestamp rejection, trusted and untrusted root rotation, cached-client timestamp rollback refusal, and signed target delisting with retained immutable history. No production root, key ceremony, reviewer/source-commit binding, signed revocation advisory, release publication or core trust/cache integration is implemented. The test root uses a single key per role; production threshold and key custody remain open. No runtime or WAN acceptance is claimed. Keep M1.2 combined checklist item open; next implement authenticated release inputs and advisory policy, followed by protected publication and client trust provisioning.

## M1.2c evidence — release source binding and signed advisories

[Marketplace PR #4](https://github.com/ramseys1990/AfterGrid-Marketplace/pull/4) merged at `f14a8ab9f0713261759b6d0c1663af5e6cd92108`. [Source checks run 46226495299](https://github.com/ramseys1990/AfterGrid-Marketplace/actions/runs/46226495299) passed at exact head `f43a22a768ab9831343538533d7bfd620c85f3f1`. Nine new disposable Git repository tests and eight advisory tests augment the existing 35 tests. Release preparation binds approved manifest and package bytes to full source/release commit IDs, checks ancestry and exact bytes, ignores mutable worktree contents, and refuses symbolic refs, unexpected files and symlinks. Advisory policy requires catalog-bound cumulative revocations; tested signed-target tampering, mismatched signed catalog/advisory, revoked admission, immutable history and dropped revocation refusal. No automatic removal of installed data. Human reviewer authorization is not authenticated by this tool; it requires a separate protected release process. Protected publication order, independent key custody and rotation are documented proposals, not configured production infrastructure. The M1.2 combined item remains open pending production trust provisioning, verified release staging/publication and core trust integration. No live catalog, network refresh or runtime acceptance.

## Operator-approved simplification — 2026-11-28

The prior signed-distribution plan and fixture results above are historical evidence, not current M1 requirements. Retain the source schemas, validators, deterministic candidate builder, Git source binding, immutable history and advisory policy. Defer production signing, TUF trust root, key rotation and protected signing workflows. Start with a single static GitHub index and theme-only data, ordinary reviewed merges, HTTPS and SHA-256 verification. M2 may add strictly reviewed native content/maps; M3 executable modules must pass a separate authenticated distribution and worker security design review. The initial design intentionally accepts the GitHub repository trust boundary and cannot detect compromise of both catalog and checksums. No live deployment or package installation implied.

## Simplified M1.2 implementation evidence

[Marketplace PR #5](https://github.com/ramseys1990/AfterGrid-Marketplace/pull/5) merged at `3e8e31b4bdc50f15272dbe3b7d76dc0dd0c2feb9`. [Source checks run 46227035677](https://github.com/ramseys1990/AfterGrid-Marketplace/actions/runs/46227035677) passed at exact PR head `dd111e0191105100c0f467c6252e744f934a67a5`: existing source tests plus eight static catalog tests and read-only CI static index verification. Static catalog stage/check reuses immutable Git source binding, exact content-addressed theme bytes, native reference parser and cumulative advisory/history checks. [Catalog revision 1](https://github.com/ramseys1990/AfterGrid-Marketplace/blob/main/catalog/index.json) read back from main, empty intentionally. No production signing credentials or new service; previous TUF tests remain development-only. M1.2 revised definition and static publication path complete, checklist 2/28, M1 2/6. Repository branch protection settings cannot be inspected with the available connector and are not asserted configured; verify before external contribution publication. No real theme listing, client refresh, native install, live LAN or recovery acceptance yet. Next M1.3: fixed-origin commit-pinned refresh and atomic local cache, then storefront and first reviewed theme.

## M1.3a evidence — manual refresh and local cache

[AfterGrid PR #45](https://github.com/ramseys1990/AfterGrid/pull/45) merged at `67977a22b4c005ce4dde0a4cb194afbf52c1792e`. On exact head `d4c5efad1d47d1e7ada39b74ae8f25c78e59a67b`, [Production UI checks](https://github.com/ramseys1990/AfterGrid/actions/runs/46227434644) completed successfully; [Core checks](https://github.com/ramseys1990/AfterGrid/actions/runs/46227434748) had passed pytest, syntax checks, Compose validation, image build and disposable recovered-core startup when merged. Broader guided recovery and lifecycle steps were still running; their completion is not claimed. The core now retrieves the theme-only catalog from fixed GitHub endpoints pinned to a resolved main commit, validates bounded metadata and revision/history/advisory transitions, and stores the last successful catalog atomically in SQLite. Explicit admin same-origin refresh only; cache reads never contact WAN. Tests cover failed refresh, authorization, revision rollback and database export/restore. No live WAN or LAN deployment, conditional requests or polling acceptance yet. Keep M1.3 checklist item open. [PR #46](https://github.com/ramseys1990/AfterGrid/pull/46) storefront targets main and remains open pending rendered checks. [PR #47](https://github.com/ramseys1990/AfterGrid/pull/47) native theme installation backend is open pending validation. Checklist remains 2/28 (M1 2/6). No new service or runtime dependency.

## M1.4a evidence — storefront

[PR #46](https://github.com/ramseys1990/AfterGrid/pull/46) merged at `b24769cec3436f1cf6c160ad19aca29fe6971f0e`. On exact head `771002233fbf799b9d908cf76ebd79125c1633fe`, [Production UI checks](https://github.com/ramseys1990/AfterGrid/actions/runs/46227867613) passed, including browser_core_only.py; [Core checks](https://github.com/ramseys1990/AfterGrid/actions/runs/46227867645) passed pytest, image build and recovered-core startup before merge; longer recovery/lifecycle steps remain outstanding. Browser tests use fixture responses for cached listing, search, details, failed refresh preservation, mobile/desktop navigation and guest hiding. Screenshot artifact 15296906778 exists; separate visual inspection and live catalog/installation acceptance not claimed. M1.4 remains open pending full integrated install-state and actual listing checks.

[PR #47](https://github.com/ramseys1990/AfterGrid/pull/47) closed without merging after a route overlap with #46; replacement [PR #50](https://github.com/ramseys1990/AfterGrid/pull/50) carries forward native theme install and tests on current main. [PR #49](https://github.com/ramseys1990/AfterGrid/pull/49) now targets main, but must wait for #50 and browser verification. First-party Expedition theme source [Marketplace PR #6](https://github.com/ramseys1990/AfterGrid-Marketplace/pull/6) remains unlisted and awaits source checks and target-core acceptance. Exact source payload size (600 bytes) and SHA-256 verified independently against Git blob identity; no actual package publication. Master checklist remains 2/28.

## First implementation slices (M1)

1. Establish repository and maintainer policy; check existing core theme validator, job/storage model and catalog contracts; add small schema/example fixtures and offline threat model. No live downloads.
2. Implement deterministic validation/build and simple static GitHub catalog, with checksums, immutable source/history, cumulative advisories and read-only PR checks. Defer signing/rotation to the executable-module security review. Verify main protection and fixed-origin commit-pinned client behavior before opening community publication.
3. Add admin-controlled refresh and local verified cache; fixture-based tests for size limits, timeout, redirects, failure preservation and disconnected boot. Opt-in polling only after manual refresh is validated.
4. Build shared responsive read-only marketplace pages against verified fixture/cache, with meaningful installed and unavailable states; render desktop/mobile across built-in themes.
5. Connect one reviewed theme to the existing local validated import path. Prove install, select, update, remove/reset, malicious artifact rejection, offline use and backup/restore on disposable Linux and a designated LAN installation.

Each slice should be a focused PR. An empty static catalog may be published during development; external submissions and real package installation remain gated by review/protection and native client acceptance. Do not change unrelated services or reopen completed release acceptance. M1 ends at the first reviewed theme end-to-end, not an empty storefront.

## Acceptance and maintenance

Track implementation separately from actual verification in ROADMAP.md; record revision, tests, environment, failures, mitigations, and user-visible evidence. Small focused PRs, update checklists as each slice is verified. No completion claims based on mockups. No live client polling, package installation or executable module admission until the relevant validation gates pass. Keep completed Phase 3/4 evidence and 1.0 requirements independent; the marketplace must not delay the appliance release. Future modules/content mentioned in mockups (weather stations, power, local AI, home automation, etc.) are examples, not committed functionality.
