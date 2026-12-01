# M4 — Curated collections

Status: M4 development started after #142 merged with all checks passing. Candidate-specific release approval
remains separately tracked in #141 and is not a dependency for data collections.

## User experience

Open Market → Collections → choose a collection → review what is already
available, what will be added, optional items and required storage → confirm
once. Reuse Apps, Library/Downloads and Appearance. No extra daemon, account,
container orchestrator, package manager or new backup system. No automatic
activation of themes or LAN sharing.

## M4.1 bounded manifest and resolver

Use a separate static collection index from the same fixed curated GitHub
repository/commit; preserve the strict existing theme and content catalog
schemas and old-client compatibility. Reuse fixed-origin fetching, canonical
JSON, immutable history, bounded cache and transition checks. Catalog metadata
is data, never executable authorization. Start with exact references only;
defer version-range solving and nested collections. Strict fields, versioned
collection ID, name, description, publisher, license, core compatibility and
ordered required/optional item list (maximum 16). Each theme/content item
references its exact existing type, ID, version and manifest SHA-256. Do not
copy source URLs, commands, provider parameters or artifact checksums into the
collection. Resolve against validated existing catalogs; refuse missing or
changed reference, withdrawn/incompatible listing, same ID with conflicting
version/digest, duplicate item, unexpected fields or nested collection. No
collection nesting means collection cycles cannot occur. Native dependencies
come only from the existing reviewed module manifest and acquisition contract,
not from collection-supplied commands or service permissions. Detect cycles,
unknown dependencies and port conflicts in native review. Applications can be
added later using exact worker-approved references; no unapproved community
application is needed by the first collection.

## M4.2 review and execution

Initial collection: Offline Reference Starter (working name).
- Required: Wikipedia Knots, 1.0.0, manifest
  `aec1248915ce033aafda22b1ef5fb0908f5722c3f782a9f7c188ca479af96a03`.
- Required: Wikipedia Climate Change, 1.0.0, manifest
  `5c3e54abf4ed7af876729bbd387c4ff2984bf865f5fe1c0086a563e32d6e51d3`.
- Optional: Expedition theme, 1.0.0, manifest
  `4e595882b30696c08bb2a15e99ac54209208d60c78245c18078bffcf6462f207`.

Existing published references, not a new collection publication. Kiwix is the
shared prerequisite and should be installed/started at most once using existing
queue; never restart an already-ready module. Exact archives total 26,237,130
bytes, plus optional 600-byte theme artifact. These figures are transfer bytes,
not disk-space estimates including Docker images, filesystem overhead, backup
space or reserves. Use existing native space admission before any download.
If size unknown, report unknown and hand off to the native estimate workflow;
no combined estimate that silently counts unknown as zero. Initially exclude
regional preset downloads from automatic collection execution until existing
native estimate and approval can be integrated without a second downloader.

Review exact resolved items, installed state from native sources, known transfer
size and prerequisite actions; never mark a same-name archive verified solely
from its filename. Capture plan fingerprint including exact refs, selection
and catalog state. Re-resolve and recheck admission when confirmed by admin.
Use existing first-run/module queue, theme validation and exact-content
download admission. Deduplicate existing verified items, native dependency
actions and in-flight operations; do not overwrite local edits or uninstall
anything to reconcile a collection. If prerequisite is unavailable, stop with a
clear reason; keep completed items. Do not introduce a second generic queue.
Reuse persistent existing job/download receipts; if orchestration needs new
persistent collection state, store only bounded selected refs and receipts in
existing core SQLite. No automatic retries of uncertain writes.

## M4.3 acceptance

Unit tests for schema, exact references, required/optional selection, invalid
versions/hashes, unknown keys, duplicates/conflicts, native dependency cycles
and unknown costs. API/browser checks for admin/guest, review before mutation,
stale-plan refusal and offline cached browsing. Disposable real acceptance:
two shared Kiwix packs and optional theme, native dependency only once,
download sizes verified, partial failure and retry without duplicate completed
resources, installed resources unchanged, native reading offline. No destructive
collection uninstall or automatic theme switch. Release/physical checks remain
separately labeled. Keep the UI compact and usable on mobile.

## Development closeout

M4 development complete. #147 merged `25bc4fbc17443d1521102f9aabfac7f76a4b98b7` after full Core/UI/policy checks, real published collection install, exact archive verification, partial failure and explicit retry, and internal-only network reading and cached review. Missing/stopped Kiwix uses a separate confirmed prerequisite action and a new review after readiness rather than an extra orchestrator. Bad checksum partial requires explicit removal under existing native policy. No physical appliance deployment claimed.
