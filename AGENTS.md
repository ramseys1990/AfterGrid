# AfterGrid development rules

AfterGrid is an offline-first, modular preparedness appliance for ordinary users.

## Appliance-first acceptance

The target operator is a household member with no Docker, Linux, networking or identity-management experience. Optimize for the number of decisions, commands and accounts required to get a working appliance, not the sophistication of its architecture.

- One initial install command, a printed LAN URL, and browser setup. Routine administration must not require SSH, a terminal, custom DNS, a reverse proxy, or a separate identity service.
- The default dashboard offers only actions a normal operator can use: install, open, configure, update, back up, and remove an application. Show progress and a plain-language next step on failure. Put diagnostics and exceptional recovery in advanced documentation.
- Keep native read-only resources accessible without needless accounts on the trusted LAN. Keep authentication for administration and private or editable data. Use supported upstream setup and permissions; do not bypass security.
- Reuse Docker Compose for lifecycle and Kopia for backups. No new daemon, proxy, orchestrator, database, or framework merely to automate an existing command. Add complexity only for a demonstrated user need or concrete safety requirement.
- Keep one straightforward, manually approved system update. The independent on-demand updater is the system update boundary for v2 and later; preserve normal core-only restart scope and keep independent applications running unless a specific reviewed migration requires otherwise. Never expose arbitrary host commands to the portal.
- Each milestone must define a simple user journey, test that journey, and stop adding scope when it works. Defer speculative features and rare failure automation if a safe, documented recovery path exists. Never represent a disposable test as a released feature.

## Non-negotiable design
- Compose first: each optional module is a standard, independently named Docker Compose project. Use upstream maintained images and documented settings. Prefer configuration to custom deployment logic.
- Install only the core by default. The initial CLI bootstraps Docker and core, then hands off to a browser wizard.
- Let Compose pull, start, stop, restart, inspect and remove containers. Stream its real output; do not implement a second orchestrator, downloader or fake progress estimates.
- Module prerequisites: ordinary intra-stack dependencies belong in Compose; shared module dependencies use a simple list. Only add special hooks for demonstrated needs.
- Local administrator authentication, trusted-LAN shared resources, optional family profiles. Households are organizational groups; ownership and physical location are distinct. No mandatory OIDC, Authentik, SSO, identity service or external database.
- Native app authentication is acceptable; never bypass an app's security. Sensitive modules retain their own access controls. Admin operations are authenticated and CSRF protected.
- One shared Homebox for durable assets/QR labels and one shared Grocy for consumables/recipes. Avoid duplicating inventory. Use stable local hostnames for labels.
- Kopia handles backups, encryption, retention and scheduling. Use application-consistent snapshots or database exports; use Docker image save/load for offline recovery. Initial installation can be online. Do not claim full offline recovery until tested.
- Debian/Ubuntu, bare metal, Docker hosts and suitable Proxmox guests; no fixed VM/CT IDs, dev branches or lab-specific configuration. Never change unrelated Docker projects or install Docker on the Proxmox hypervisor.
- No cloud dependencies or telemetry by default. No public exposure by default. Offline functionality must be tested, not assumed.
- Docker access is privileged: portal does not expose arbitrary shell, Compose, volume or Docker commands. Use a narrow separate worker with reviewed module definitions and fixed actions; keep secrets out of logs.
- Keep data on persistent storage; stop/uninstall preserves data by default; deletion requires distinct confirmation.
- Pin initial module image versions for reproducible installs. Use one shared Docker Compose module updater for subsequent stable upstream images, not bespoke migration engines, per-release compatibility allowlists or separate module update jobs. Upstream publishers own application migrations and supported upgrade paths. AfterGrid owns fixed publisher/tag selection, explicit optional Kopia backup where available, isolated project pull/recreate, readiness and honest error reporting. No arbitrary image/Compose input, automatic database downgrade or claim that a healthy container proves migration correctness. Auto-updates remain opt-in if added. Keep application image updates separate from system updates.
- The independent system updater is mandatory, separately versioned and on demand, not a Marketplace app or resident daemon. Reuse the existing update engine and recovery infrastructure. Keep the launcher small and backward compatible, bind each transaction to exact approved artifacts, retain a known-good updater, and preserve the offline recovery path. See the independent updater milestone in `docs/ROADMAP.md`.
- Do not add dependencies or abstractions for hypothetical future features. Keep core resource footprint small.

## Workflow
Build vertical slices, use small focused changes and practical tests. A module is complete only when install, real readiness, start/stop, configuration where needed, data preservation, offline behavior where applicable, backup/restore and uninstall have been exercised. Record untested behavior honestly. CI supports development, not a substitute for runtime validation. Never make unrelated changes, publish personal data or secrets, or claim unrun tests passed.

## Content acceptance

Test the shared mechanism once with representative real data, and keep its normal regression coverage. For new standard Kiwix ZIM listings, review provenance and rights, verify exact upstream metadata and bytes, native indexing/readability and catalog compatibility. Batch these checks where practical. Do not require a full Kopia backup/restore, appliance recovery or module lifecycle exercise for every archive or collection that uses an unchanged, already verified path. Repeat system-level acceptance when the importer, application, backup/recovery implementation, storage layout, content format or resource envelope changes materially, or a relevant regression occurs. Record reused evidence separately; never claim a particular new archive was restored through Kopia unless it actually was.

## Writing on GitHub

Write like a project maintainer talking to other people. This applies to issues, pull requests, comments, commit messages, release notes, README files and documentation.

- Use plain language, short paragraphs and ordinary punctuation. Say what changed, why it matters and what still needs testing.
- Keep commit subjects short and specific. Use familiar terms instead of internal milestone jargon or inflated phrases.
- Avoid repetitive summaries, unnecessary headings, canned introductions, decorative emoji and boilerplate status reports.
- Keep detailed test evidence where it belongs. Link to a run or a technical note rather than repeating every job ID in a public update.
- Be honest about what was tested, what is planned and what is not ready. Never invent personal experience, test results or authorship.
- Edit existing public text when it needs attention; do not rewrite history or flood issues with minor wording updates.

## Third-party module security review

Use maintained official upstream images and retain exact-image scan evidence for new module admission. A scanner finding or severity count is a triage signal, not an automatic release veto or proof of exploitability. Review the affected feature, actual configuration and reachability, privileges, impact and available upstream fix. Block material exploitable risks without adequate mitigation, unresolved material exposure, and missing or invalid review evidence; document the rationale and residual risk for other findings. Prefer patched official stable releases when available. Do not suppress findings, rebuild upstream images merely to clear a scanner, or introduce bespoke per-release module update gates. Revisit material findings on upstream changes or relevant advisories. The existing core/Marketplace admission, authorization, isolation and runtime acceptance requirements remain unchanged. Review applies equally to first-party and community module candidates; a completed scan is not release approval.

## Release housekeeping
- `core/VERSION` is the single source of truth for the core version. Select an explicit SemVer bump (patch for fixes, minor for backward-compatible features, major for breaking changes); do not bump on every commit. Never retag a published version.
- Every release preparation must include the exact matching `CHANGELOG.md` section. The existing release workflow generates GitHub notes from that section and checks source version and release artifacts. Keep the README feature claims, installation instructions, screenshots, known limitations, roadmap and documentation aligned; prefer dynamic latest-published-release links/badges over manually repeated version numbers. Distinguish source on main from published releases.
- Before a core version bump, review the published Marketplace theme, content and collection compatibility bounds. If a first-party package needs a new supported range, publish a reviewed new immutable package revision and preserve historical hashes; never bypass admission or rewrite old releases. Verify actual catalog consumption for the target core.
- Before publishing a subsequent compatible release, prove the supported upgrade path from actual prior-release artifacts in addition to fresh install. A new breaking baseline without a supported predecessor requires fresh-install evidence and explicit documentation of the incompatible boundary, as with v2.0.0. Do not advertise a release as installable through an incompatible updater; keep old published releases immutable, document support boundaries, and never silently bypass safety checks.
- Preserve exact-main validation and separate release approval. Verify the published tag, version, notes and artifact evidence before closing the release checklist. Do not move main with unrelated documentation while an exact release candidate is being prepared. After publication, record the release evidence and any remaining physical acceptance limitations. Automate routine version bookkeeping through the existing workflow only when it reduces work; no new release service or unattended publishing.
