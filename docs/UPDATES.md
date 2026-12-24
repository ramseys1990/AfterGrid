# System update transition

## Preparing 2.1.0

This candidate uses updater 1.3.2 for in-place upgrades from 2.0.0, 2.0.1 and 2.0.2. It downloads the portal and worker images for the appliance's architecture. Keep internet access available during preparation. If either image fails verification, preparation stops. Fresh installations still build locally.

1. Wait for Core checks, Production UI checks and Independent upgrade preflight to pass on the same main commit. Confirm fresh installation, Marketplace, both updater architectures and all three prior-release upgrades passed.
2. Run **Prebuilt core rehearsal** on main with that full commit in `publish_commit`. A blank input only tests the images. The publishing job pushes the tested images to GHCR and checks anonymous pulls. Keep the resulting `proposed-core-images` artifact.
3. Run **Prepare GitHub release draft** on the same main commit with version `2.1.0`. Verify the draft's target, release notes, source archive and evidence. If main moved, repeat the checks for the new commit.
4. After review, prepare one approval change with exactly three files. Use the draft evidence for `releases/core-update-independent.json`, set its matching compatibility target in `releases/core-compatibility.json` with minimum source `2.0.0`, minimum updater `1.3.2` and protocol 1, and copy `core-images.json` from the artifact into `releases/` byte for byte. Leave the updater and legacy offers unchanged.
5. Merge the approval only after separate publication authorization. The approval commit's first parent must be the tested commit. Verify the public tag, both image pairs, source download and live browser update before closing the release.

## Earlier releases

AfterGrid v2.0.0 is the first published release with the independent on-demand updater. It was published on December 12, 2026. Earlier v1.x installations do not have the complete independent launcher and compatibility contract. The actual published v1.2.1 updater refuses the v1.3.0 archive because the module catalog changed. Do not bypass that check, edit approval records, delete failed executor containers or repeatedly attempt the same update. The affected appliance still awaits log inspection (#273).

**v2.0.0 is a fresh-install baseline only.** It is not an in-place upgrade from v1.x, and importing a v1.x backup into v2 is not a supported migration. Keep verified backups, the existing recovery inventory and off-host copies of important data. Verify a separate installation before replacing an existing appliance; do not reset the original without explicit approval. Use the matching v1.x recovery procedure for existing installations.

The test appliance upgraded from 2.0.0 to 2.0.1 through the portal. Temporary DNS failures stopped preparation twice. A later attempt detected an earlier test build in the routing module directory. The administrator retained that build and restored the published module files before the successful upgrade.

## Preparing 2.0.2 and updater 1.3.1

The release candidate keeps the original module tree. The worker applies the smaller routing cache on service startup. The updater retries a temporary name lookup failure once before reading a response. Installed updater 1.3.0 still handles its own initial download, so it needs working DNS.

Use the independent upgrade preflight on the exact main commit. Check both prior releases, Marketplace results and both native updater artifacts. Each artifact contains a compressed Docker archive and JSON evidence with the platform, commit, image configuration digest and archive checksum. Branch results are for testing only.

After separate approval, publish the exact verified archives as aftergrid-updater-linux-amd64.tar.gz and aftergrid-updater-linux-arm64.tar.gz under updater-v1.3.1 at that commit. Verify the public assets before offering the core update. Use the reviewed core draft and the same commit for the independent offer, compatibility contract and updater record. Require protocol 1, minimum source 2.0.0 and minimum updater 1.3.1. Leave the legacy channel unchanged.

## Release offer boundary

Immutable v1.x clients read `releases/core-update.json`, which remains at v1.3.0. Independent installations read `releases/core-update-independent.json`, which carries approved v2 releases. There is no channel selector in the portal. Old clients must not receive independent releases; the other support boundary is rejected by independent release discovery.

The baseline passed exact-main [Core checks](https://github.com/ramseys1990/AfterGrid/actions/runs/48979213046) and [Production UI checks](https://github.com/ramseys1990/AfterGrid/actions/runs/48979213004), followed by separate approval (#296) and [publication](https://github.com/ramseys1990/AfterGrid/actions/runs/49013391243). Subsequent independent releases require exact archived-source checks, a compatibility record bound to the same approval commit, the required updater artifact when necessary, and native upgrade evidence from the previously supported release and oldest supported source. The first baseline has no earlier independent release. Real skipped-version acceptance becomes possible after enough independent releases exist. Keep updater-only releases out of the repository's latest core release indicator.

## Local updater recovery (independent installation only)

If the portal is unavailable, the root-owned launcher can inspect the
selected image and persisted transaction receipts without the core or worker:

```sh
sudo python3 /opt/aftergrid-updates/updater_launcher.py identity
sudo python3 /opt/aftergrid-updates/updater_launcher.py status
```

The exceptional fallback command selects only the exact retained previous
updater already present on the local Docker engine. It does not contact the
network, download or rebuild an image, restart applications, or roll back
the core/database:

```sh
sudo python3 /opt/aftergrid-updates/updater_launcher.py restore-previous
```

Run this only on the installed Linux guest, not the Proxmox host. The
command refuses an active or ambiguous candidate, executor or maintenance
hold, missing history or mismatched image. A failed attempt remains for
inspection; this command does not clear failed receipts. If the previous
image is missing too, preserve the evidence and use reviewed recovery assets.
The command is not available on old released installations and is not
intended to repair the v1.2.1 failure. Hosted development acceptance has exercised
independent updater capture, exact image import into a disconnected disposable
Docker daemon, and canonical replacement staging. This does not verify a
particular live appliance or cross-version v1.x recovery.

---

# Application updates

AfterGrid uses the reviewed image references in each module's Compose file. The local version report (administrator-only) displays that configured reference, the image IDs used by existing containers and the image ID currently associated with the configured reference in local Docker storage, if available. An image ID is not an application semantic version. Matching local IDs is not proof that a registry has no newer build. No registry requests are made by viewing versions.

Manual Update requires explicit acknowledgment of a current application-consistent backup and is only accepted for a running supported module. This is an administrator attestation, not a verified snapshot. Compose pulls the configured image and recreates the project if needed, then checks readiness. It does not select an arbitrary new tag, prune old images, remove data or attempt automatic rollback of schema migrations. Recent update jobs and their outcomes appear in the version details; existing installation activity provides job output. Update can briefly interrupt service. If an update fails, inspect the logs; recovery may require both the prior image and a consistent backup. Do not use reinstall as an upgrade procedure.

Routing updates are explicitly blocked until graph migration and recovery are validated. A new reviewed tag is normally introduced through a future AfterGrid release. Core upgrades, verified pre-update backup, automatic per-module scheduling and exact image recovery remain separate work. No automatic update is enabled.

## Explicit online registry check

The administrator can separately request a registry check for the exact reviewed Compose image reference. Docker Buildx inspects raw registry manifests without pulling image layers or changing containers. For an image index, select a unique manifest matching the Docker daemon OS and architecture; ambiguous variants return unavailable. Compare the image config digest (not the manifest/index digest) to installed Docker image IDs. A single-manifest result does not independently establish its platform. The report is read-only, time-bounded and uncached; registry or platform failures are unknown, never up to date. Only one registry check runs at a time. Current modules are single-service projects.

A digest-pinned reference remains fixed. A tag can be republished, so a different config digest does not mean a newer or compatible version. This check does not enumerate upstream tags, bypass the reviewed version policy, automatically install anything or verify signatures. A release with reviewed Compose image changes is still the path to a different version tag. The check requires internet access and is never run automatically. Native registry availability is independent of local operation.

## Next milestone: backup-aware automatic updates (implementation plan)

Keep Compose as the lifecycle engine and Kopia as the backup engine. Do not
introduce a second container orchestrator, general-purpose updater, automatic
tag crawler, mutable latest channel or arbitrary image overrides. No automatic
update is enabled by this plan.

### Candidate and opt-in rules

- Review a new release reference and platform-specific expected image identity
  in the repository before it is eligible for automatic installation. A
  registry mismatch or republished tag alone is not an approved upgrade.
- Initially support one digest-pinned, single-service reader: Kiwix. Its
  content mount is read-only and it has an existing native content backup
  and verification path. Core content admission must still exclude concurrent
  library writes. Retain the old image and reviewed Compose configuration.
- Application updates are off by default and individually opt-in. Require
  an administrator-defined maintenance window before unattended execution.
  Do not attempt updates in either recovery mode, during recovery maintenance,
  active worker jobs, content changes or an unresolved update failure.
- A reviewed release needs an explicit new target; a deployment with no
  approved candidate should report "no approved update", not pull latest.
  Keep manual update behavior separate from the unattended path.

### First executable slice and gates

1. Add a read-only candidate/eligibility report using the current reviewed
   module definition, local Docker identity and explicit registry check.
   Distinguish missing candidate, matching image, unknown registry and blocked
   admission. No writes or container actions.
2. Implement a single administrator-confirmed guarded Kiwix update using
   existing worker jobs. Capture and fully verify an exact new native content
   snapshot protected at creation. Record its manifest and job IDs plus
   original image identity. Preserve the old image and content; defer if a
   fresh verified pin cannot be confirmed.
3. Use only the reviewed exact target, check registry identity and pulled
   image identity, let Compose recreate the reviewed service, check actual
   readiness and fixture content readability. Record original and resulting
   IDs. Never prune or delete persistent data. Recheck all admission
   conditions before execution; do not assume a previous backup proves
   consistency after intervening content writes.
4. Test failed pull, unexpected digest, failed readiness, missed window,
   interrupted job, disconnected registry and pre-update backup failure.
   Pause on ambiguous outcomes; no unattended retry. For the reader-only
   pilot, test restoration of the exact previous image without replacing
   content. Do not imply application schema rollback for database-backed apps.
5. Only after the guarded pilot passes, connect opt-in per-module scheduling
   to the existing portal admission loop. Retain manual updates and make
   status and failure visible. No catch-up burst after an offline period.

### Scope held back

Kopia itself, worker/core upgrades, MicroTAK, routing graph migrations and
database-backed native applications are not unattended pilot targets. Review
each application's version compatibility, data/credential backup coverage,
migration behavior and actual rollback or recovery procedure before expanding.
A pinned backup is not a complete system recovery package, and pin storage
needs explicit operator review; do not automatically unpin old recovery points.
Native and physical clean-host acceptance remain distinct.

### Advisory eligibility implementation

The first read-only slice is implemented. The repository-owned
`modules/kiwix/update-candidate.json` deliberately has a null candidate.
A later reviewed release must provide the exact digest-pinned Kiwix Compose
target and approved source/target image config IDs for each supported
platform (linux/amd64 or linux/arm64). The worker requires exact Compose
target agreement, a known approved installed starting point, a ready
reader, connected Kopia and idle worker; an explicit online check also
requires matching registry config and platform-manifest evidence. A
single manifest without confirmed platform selection is not sufficient.
Unknown registry, recovery modes, missing candidates and mismatched
identities do not authorize an update. Local inspection does not contact
the registry. The portal serializes the explicit online check with its
existing maintenance/content admission. Results are advisory; no image
pull, backup, update execution or automatic scheduling is exposed here.

### Protected preparation rehearsal

An explicit administrator-confirmed preparation is accepted only for a
repository-approved Kiwix transition. The worker rechecks online registry
and installed image identity, verifies the old image exists by ID, holds
the existing content guard throughout new pin-at-creation snapshot and full
exact-manifest read verification, rechecks the native pin and local identity,
and records evidence only after successful guard release. No image pulls,
tags, service recreation, pruning or data replacement occur. Preparation
evidence is historical, **never reusable authorization**: the eventual
guarded update must repeat capture and verification under its own continuous
guard. External content writers remain the operator's responsibility.
The approved candidate remains null; the native fixture confirms rejection
in that state, while focused regression tests cover the mocked successful
and failed preparation sequences. Actual positive native transition acceptance
and preservation of the prior image against pruning are still outstanding.

### Previous image preservation

Preparation now saves the exact prior Kiwix image ID as a native Docker
archive in the private worker state volume, deduplicated by image ID.
An archive is independently useful even if local Docker images are pruned;
a tag alone is not sufficient. Before publication, verify the archive
checksum and the saved image configuration's SHA-256 against the expected
image ID. Writes are staged and synchronized; invalid existing archives
are not silently overwritten. Space preflight, a 4 GiB archive limit and
a bounded save time apply. An interrupted save can leave private staging
files for operator inspection. No automatic archive removal or load
endpoint is exposed. Preparation evidence records archive bytes and
checksum, not authorization for a later update. The worker-state volume
is local, not an independent off-host backup; these archives are not
included in the current worker recovery export. Preserve important
portable packages separately. The disposable native fixture checks actual
save and load without deleting any image. Positive approved-transition
acceptance remains outstanding.

### Administrator-triggered guarded update

A separate confirmed Kiwix action now repeats the entire preparation under
one content guard, persists pre-update recovery evidence, rechecks registry
and local identity, pulls only the reviewed digest-pinned Compose target,
and refuses recreation unless the pulled image config ID is exactly the
approved target. It records the recreation boundary durably before Compose
up (no pull/build), checks actual reader readiness and installed image ID,
and compares a bounded nonempty native catalog entry-ID sample before and
after. This is a catalog check, not full article retrieval or schema
migration acceptance. Failure/interruption retains prior archive and pin
evidence and blocks another guarded update; no automatic rollback or retry
yet. Existing manual update semantics remain separate. The repository
candidate is still null, so the production action cannot execute until a
reviewed transition is supplied. Positive native transition acceptance,
explicit recovery handling and scheduling are subsequent gates.

### Reader failure recovery

After a guarded Kiwix recreation attempt fails, the worker attempts image-only
rollback while still holding the content guard. It requires unchanged reviewed
Compose file bytes, the exact saved archive and matching checksum/config
identity, and an existing protected snapshot. It restores the local old image
if missing, sets a reserved exact-ID tag and publishes a persistent private
Compose image override with pull policy never. The rollback uses the same
reviewed reader configuration and does not overwrite content. Verify the
installed image and compare the native catalog sample to pre-update evidence.
A restored reader is still a failed update, never a successful upgrade.
Unconfirmed rollback or interruption requires host/operator inspection.
The hold blocks further update, install and restart; Start uses the
exact local recovery tag and refuses pull/build. No automatic hold clearing,
image pruning, data restore or update retry. Host-side lifecycle commands
outside AfterGrid can bypass the hold. The current portable recovery export
does not carry the local hold or image archive; it captures the actual running
container image separately. This is not database migration rollback.
Disposable native reader rollback helper coverage and regressions added;
positive approved-transition acceptance and explicit hold resolution remain
outstanding.

### Update preferences and maintenance windows

The Kiwix pilot accepts a private, persistent, administrator-confirmed
preference and weekly UTC admission window (Monday=0; same-day, 30–360
minutes). Missing preferences are disabled. The report distinguishes an
open window and the next start. An open window is not an execution
authorization or a guarantee that a long verification will finish within
it. No scheduler or registry polling is connected. Saving a preference
does not consent to future execution: separate activation after positive
native acceptance is required. Recovery mode disables mutation. These
local preferences are not included in the current recovery export and
must be configured again after replacement recovery. No other module
has automatic-update eligibility.

### Administrator update health

The local dashboard combines approved candidate, reader state, effective
Compose and installed image identity, rollback hold, maintenance preference
and separate latest guarded, manual and preparation job evidence. A later
preparation cannot conceal an unresolved guarded update. Refresh is
read-only, performs no registry check, full archive read, backup or
container mutation, and labels previous backup and archive evidence as
historical. No unattended dispatch or rollback hold clearing is exposed.

### Rollback resolution preflight

The health dashboard now explains local prerequisites for hold resolution: a matching failed guarded job and recorded restored image/pin/archive, an idle worker, actual readiness and the exact installed rollback image, and the unoverridden digest-pinned base Compose target resolving locally to that same recovered image. Base inspection is config-only; no registry lookup or pull. A mismatched base target must not be reactivated by deleting the override. Local prerequisites are advisory only, not clearance: explicit fresh native archive/pin/catalog checks and a controlled resolution operation remain required. No hold mutation or retry is enabled by this slice.

### Explicit hold resolution

The administrator may queue an exact failed-job/image resolution only when the unoverridden reviewed base Compose target resolves to the recovered image locally. The worker repeats local checks under the content guard, validates the previous image archive, fully reads the pinned native snapshot again, checks the pin again, compares the recovered catalog, and checks the base fingerprint before removing the override. No container recreation, pull or data replacement. The original failed job remains failed; only a matching successful resolution job clears its admission block. An interruption or failure leaves the original outcome unresolved; a crash after override removal may require host inspection. A changed base target is not automatically rewritten. This is not retry authorization or automatic scheduling activation. Regression coverage added; native acceptance pending.

### Gated automatic dispatch

The existing portal scheduler now includes a Kiwix dispatch path with a release gate (`EXECUTION_ENABLED=False`), separate administrator activation, private persistent window claim, local eligibility, one online identity check, idle/maintenance and window recheck, and the same guarded worker queue. A claimed window is never retried after a timeout, rejection or process restart. Changing preferences disables activation. Disabled release or preference performs no registry polling. The activation endpoint cannot enable execution while the release gate is false. This intentionally leaves unattended execution off until native resolution and scheduler acceptance are confirmed. No new service or installation process is introduced.


## Core update preparation (restricted pilot)

The host-only `core_update.py` prepares a reviewed exact commit archive with an independently reviewed SHA-256. It builds two isolated candidate image tags, records the original healthy core/worker container and image identities plus configuration hashes, and leaves all running services unchanged. Example: `sudo python3 /opt/aftergrid/core_update.py /path/to/reviewed.tar.gz --commit <40-hex-commit> --sha256 <64-hex-sha256>`. The operator supplies the reviewed archive; a checksum is integrity evidence, not a signature. Only unchanged base Compose and module trees are accepted in this first slice. No automatic activation, database migration, rollback readiness, image pruning, or browser root command is claimed. Next: verified consistent core and worker snapshots, maintenance admission, exact image retention, controlled replacement and rollback acceptance.


### Pre-activation recovery evidence

After preparing a candidate, begin existing recovery maintenance with no optional modules selected. Create protected core and worker snapshots, run their isolated restore verifications, generate the final recovery inventory and seal maintenance. Run `sudo python3 /opt/aftergrid/core_update.py --check-backups /opt/aftergrid-updates/<candidate>` to check the original running core/worker identity, unchanged configuration, sealed inventory hash, recent post-preparation captures, exact successful verification jobs, worker envelope digest and current native Kopia pins. This is read-only advisory evidence, not an activation authorization. A later seal release or state change invalidates it; activation must repeat admission and separately retain exact prior images and consistent rollback data. During capture maintenance the protected snapshot endpoint now admits only core and worker sources for the maintenance owner. No new backup engine or automatic deletion.


### Exact prior-image retention

Run `sudo python3 /opt/aftergrid/core_update.py --retain-previous /opt/aftergrid-updates/<candidate>` before taking the final fresh sealed backups. It records dedicated prior image tags, saves the two exact image IDs using the existing Docker archive helper, checks the Docker archive configuration digests and hashes the full archive. It produces candidate and previous image-only Compose override files with pull policy never, plus a private retention record. It does not run Compose or replace containers. Archive configuration verification is not a native image-load test, nor a consistent state rollback; retain the files and do not prune. Activation and rollback remain unavailable until the durable maintenance boundary and state recovery are accepted.


### Durable update maintenance claim

A restricted administrator API can claim a matching sealed core-only inventory using the candidate plan SHA-256. The persistent `updating` phase blocks ordinary portal mutations, login/logout, scheduled work and ordinary maintenance release across core restarts. No browser control exposes the claim yet. The host-only `--check-activation CANDIDATE` checks the matching hold, retained archive hash and image IDs, both exact no-pull overrides, current configuration and fresh native pinned backup evidence. It deliberately reports activation disabled and consistent local checkpoint absent. `--cancel-claim CANDIDATE` returns an unactivated claim to sealed maintenance only if the original healthy containers still match and no activation journal exists. Then release maintenance normally. The claim is not a barrier against direct host Docker administration or native app writes; activation must establish a stopped-service local state checkpoint and durable transaction journal before changing images. Do not use the claim on a live system until acceptance is complete.


### Stopped-state checkpoint and independent application availability

Routine core updates target only the two services in `aftergrid-core`: `core` and `worker`. Never stop optional application projects, remove the shared `aftergrid-apps` network, run a global Compose down, or copy unrelated data. The internal checkpoint primitive validates the exact stopped containers, reads the core data bind and named worker-state volume (a network-isolated, no-pull local helper mounts the latter read-only), refuses overlapping writable Docker binds and checks both SQLite databases and archive hashes. This is not exposed as a production command. A disposable guided CI scenario stops the two core services, checks the Kiwix reader during the outage and compares Kiwix/Kopia container IDs and start timestamps before and after. The local checkpoint includes private state; store it privately and do not treat it as a substitute for the independently verified Kopia recovery point. Native app activity may continue; avoid direct host changes during maintenance. The actual activation journal, restore and controlled replacement remain to be implemented.


### Disposable candidate replacement trial

Native acceptance exercises journaled Compose replacement using candidate references and copied core/worker state, leaving original persistent state authoritative. The trial uses only core/worker targets, no dependency recreation, no build/pull, and always returns to the previous images and original state even if the probe fails. The native fixture reuses the same image IDs under candidate tags to exercise replacement and state isolation; a unit test injects probe failure. This is acceptance-only, not production activation, promotion or crash recovery. Next: distinct reviewed release images, durable production promotion/source identity, native forced-failure acceptance, and a narrow browser update handoff.


### Distinct candidate and failed verification acceptance

The disposable fixture now creates distinct local candidate image IDs from the installed images with a harmless fixture label (not a separately released version), executes both a successful probe and an intentional native failed probe, and checks return to the exact original images and state without interrupting Kiwix/Kopia. A read-only `--trial-status CANDIDATE` reports journal phase and whether inspection is required; it never claims production activation. Candidate plans now bind core, worker and module source tree hashes plus Compose identity; changed or legacy unbound candidates must be prepared again. Source hashing does not establish a reproducible or signed build. Actual production promotion, crash reconciliation, and browser handoff remain gated.


### Interrupted disposable transaction reconciliation

The guided fixture now preserves candidate entrypoint/command/user/working-directory configuration (the earlier fixture overrode the entrypoint, so the distinct candidate startup failed). It also tests abrupt process exit after healthy candidate replacement using an isolated subprocess, then reconciles back to the original state with exact project, container, image and mount validation. The original maintenance hold must still match; unknown containers or state mounts fail closed. This remains a disposable-only procedure. Production promotion and reconciliation must separately define the authoritative state and installed source transition; do not run this on an installed host.


### Canonical promotion acceptance (disposable only)

Stage reviewed core/worker source trees on the installed filesystem. A journaled directory transition retains both original trees and reconciles interrupted renames by exact tree digests, refusing unknown paths. A successful completed isolated trial, matching original maintenance hold, fresh Kopia evidence and retained images are prerequisites for the disposable promotion. Stop only core/worker, capture a fresh local checkpoint, promote source, tag exact candidate images as the base Compose images and start against canonical original state mounts. Verify portal data and application availability, then recreate from base Compose to exercise persistence. The fixture adds a harmless source marker and distinct labeled local images, not a separately compiled release. The original source and pre-promotion state archives remain retained. If canonical startup or verification fails, journal inspection is required; automatic restoration of canonical databases and crash reconciliation are not implemented. No production activation command or browser control is enabled.


### Canonical promotion rollback (disposable only)

On a failed canonical startup or verification, the disposable promotion now attempts to stop only inspected core/worker services, revalidate the exact checkpoint and maintenance hold, restore the core bind from its private archive (retaining the failed directory), restore the named worker volume through the retained local worker image with a fixed offline helper, restore prior source and restart exact prior images. Failed worker state is retained in a private quarantine directory within the named volume; it is not automatically deleted. The native fixture deliberately adds a table to each canonical database then fails verification, checks that neither table survives rollback, verifies prior source/images, and checks application availability. Interrupted or failed restore is not automatically retried and remains held for inspection. Production activation remains disabled. The disposable fixture uses separate promotion directories; its previous success-directory collision was corrected.


### Dashboard and terminal maintenance release

The administrator dashboard now reports core update status and any host reconciliation requirement without exposing an activation control. The terminal disposable promotion/rollback path releases its update claim only after validating the recorded outcome, source transition, exact healthy running images and original matching maintenance hold. It returns to sealed maintenance, then normal recovery maintenance release is used. The current release boundary remains deliberate: no production activation, no automatic retry of a partially restored canonical state, no arbitrary host command interface. A release gate must require successful native promotion and schema rollback, a separately reviewed release build, interrupted canonical restoration acceptance, and a reviewed host execution/handoff. Existing application updates and recovery workflows remain independent.


### Resumable canonical restoration (disposable only)

Core restore now recognizes an interrupted directory rename and checks the extracted tree against the checkpoint before continuing. The worker restore helper records durable move/extract/complete phases inside its private quarantine and preserves partial extraction attempts. The internal resume function validates the promotion journal, configuration, checkpoint and matching hold before retrying restoration; it does not resume after prior startup begins, because the original services may already have changed state. The unit fixture interrupts the core directory rename and verifies idempotent restoration. Worker mid-restore interruption and prior-startup reconciliation still require native acceptance. Production release remains disabled.


### Appliance-first release boundary

Full hosted CI runs 45540553164, 45541062798 and 45541686525 passed, including native canonical activation and rollback of both modified databases, disconnected recovery and Compose lifecycle. Stop broadening updater architecture. Initial release should offer one manually approved reviewed update through a narrow, fixed execution mechanism. Reuse existing Compose and Kopia operations; no background updater service or arbitrary command API. The dashboard must distinguish ready, updating, succeeded, safely restored, and needs help in plain language. Keep optional applications running at their existing addresses. An ambiguous interrupted restore may stay safely held for documented operator/support recovery rather than requiring speculative automation; never release a hold without validated outcome. Actual release-build validation, narrow production authorization and browser action remain outstanding. Current native fixtures use distinct locally labeled images, not a published release.


### Source-built candidate startup acceptance

The update extractor keeps its outer source directory private (0700), but normalizes reviewed build-context files to 0644, executables to 0755 and inner directories to 0755. Docker COPY preserves these modes. Private mode 0600 for ordinary source files produced an image whose unprivileged core could not import app.py; fixture images made by relabeling installed containers did not expose that failure. Runtime data is outside the extraction allowlist, and special permission bits are not preserved.

On an explicitly designated Linux Docker test guest, run `AFTERGRID_CANDIDATE_BUILD_TEST=1 python3 -B tests/core_candidate_smoke.py CANDIDATE` after preparing a candidate. The runner reads source/ and candidate.json; a build-only build.json receipt is also supported for testing before live preparation admission. It starts a uniquely named native Compose project with fresh test data, no published ports, network none and no Docker socket. It checks exact images, embedded application source hashes, both health checks, first-run status, anonymous administrative refusal and native setup imports. It stops its two containers afterward, retains its private fixture/result for inspection and compares pre-existing container image/start/status identities. It does not activate the candidate, restore user data or test a production update. Production activation remains gated.


### Source-built promotion coverage and build metadata

The guided native fixture now archives only Compose and reviewed source trees, extracts them through the real updater and builds candidate images from those contexts. Its trial, forced failure, interrupted reconciliation, canonical schema rollback/resume and successful promotion paths use these source-built images rather than Docker-committed installed containers. The CI commit is supplied explicitly.

Candidate builds add and read back `org.opencontainers.image.revision`, `org.opencontainers.image.source` and `org.aftergrid.component` on the exact resulting image. Invalid commit/suffix values are refused before build; absent or mismatched labels refuse preparation. This metadata describes the requested build and does not authenticate a release. Production activation and browser execution remain gated.


### Tool packaging for independent execution

The existing worker image now includes core_update_tools.py and recovery_assets.py using its existing Python and Docker CLI. Top-level host commands keep their existing names through compatibility entry points. Tool packaging adds no service, privilege, host mount or update action, and does not enable activation. Native image checks load both CLIs with no network, read-only filesystem, dropped capabilities and no Docker socket or host binds. An independent executor still needs separate constrained dispatch and lifecycle acceptance.


### Detached core-only checkpoint executor acceptance

The exclusive guided CI fixture starts a detached container from the exact installed worker image, using its packaged fixed updater tools. The installation is mounted read-only at its original path, checkpoint output is a separate private writable sibling, and the helper has no network. Existing local Docker socket access is needed to run the reviewed core-only Compose operations; no host command API or production dispatch is exposed.

Both the normal path and an intentional post-checkpoint failure must recreate core and worker from their original image IDs, preserve the administrator session and maintenance hold, validate both checkpoint databases, and leave Kiwix/Kopia container IDs and start times unchanged while the reader stays accessible. The caller explicitly releases maintenance only afterward. This verifies the independent execution mechanism in disposable CI, not a production update or browser handoff.


### Detached host-side canonical promotion acceptance fixture (guided native validation passed)

The disposable guided-recovery smoke runs canonical candidate promotion in an isolated Python interpreter in a separate host session, importing the retained installation's update tools. It covers successful promotion and an intentionally interrupted worker-state rollback, followed by the existing resume command. The driver checks the source digest, session identity, maintenance journal, restored databases and unchanged optional application identities/read availability.

The executor receives fixed fixture paths and non-secret container identities. It inherits only PATH, Python's dynamic-library path, locale and the explicit disposable-test flag; it receives no portal password or session cookie. Its private output is mode 0600. This is privileged host-side acceptance tooling and does not claim container/network isolation or a released production handoff.

The first container-based experiment failed in Linux run 46080039147 because its writable installation bind overlapped data/core. The existing checkpoint guard correctly refused it and remains unchanged. Moving this fixed test program to the host removes that writable Docker mount rather than weakening the guard. Both embedded programs and the driver compile. Guided native recovery acceptance and the full Linux regression step passed on code 5542a7ab0e85b6f557a58268e68950cf95b2c759 in run 46081279555 (job 140780586323). This includes source-built promotion, forced schema changes, an interrupted worker restore and explicit resume; Kiwix and Kopia identity/read checks remain active. The final unrelated application lifecycle step is still running, and disconnected replacement was skipped in this PR run. Production activation remains disabled.


### Fixed filesystem helpers for detached update execution (native validation pending)

The detached executor can keep the installation read-only while short-lived helpers perform only four fixed operations: stage source, promote source, restore source, or restore core data. Source helpers mask runtime data read-only; the core restoration helper mounts source read-only and grants the data parent needed for atomic core-directory replacement. Helpers use the exact retained local worker image, no network, no Docker socket, a read-only container filesystem and fixed arguments. Reviewed source/checkpoint identities and the durable maintenance hold remain required. Unknown operations, overlapping candidate paths and a mismatched retained worker image are refused before Docker execution.

The existing guided disposable fixture now exercises both its previously accepted host process and a detached container whose installation remains read-only, including interrupted worker restoration and explicit resume. The canonical checkpoint guard is unchanged. Eighteen focused local tests and driver/tool/embedded-program compilation passed; native Linux/Docker acceptance of this new boundary is pending. No production activation command, browser dispatch, daemon or permanent service is introduced. Production updating remains gated. Main commit 34c94b7 independently completed its existing full CI run 46084266093 before this change.

### Reviewed production transaction candidate (release-gated)

The proposed host-owned production entry point `--apply-reviewed CANDIDATE --candidate-sha256 DIGEST` reuses the isolated state-copy trial, canonical checkpoint/promotion, exact-image rollback and terminal maintenance reconciliation. It is an internal support/acceptance path, not the ordinary household browser journey. Invoke outside both core services, only on the installed Linux guest. It is deliberately disabled: PRODUCTION_EXECUTION_ENABLED is false and APPROVED_CORE_RELEASES is empty. No environment flag or operator-supplied archive checksum enables it.

A separate release review must approve the exact commit, archive checksum and reviewed source digest. Root-owned private staging and an exact prepared-candidate digest are mandatory. Existing protected backup evidence, matching durable update hold, source/configuration checks and local image retention still apply. An exclusive durable dispatch receipt refuses repeated attempts; the fixed native probe checks exact running image identities, core health and maintenance marker, and read-only SQLite integrity/schema in both services. Only a validated promoted or restored outcome returns the marker to sealed maintenance. Other failures leave evidence and the hold for support inspection; never automatically retry.

Focused unit tests cover the release gate, confirmation mismatch, replay refusal, and terminal/ambiguous transaction behavior. New native acceptance has not yet run. The previous host and container fixture evidence must not be described as production execution. Browser candidate preparation/selection and constrained detached dispatch, release artifact review and live acceptance remain explicit gates. Do not expose a browser activation control or change the release gate until these are accepted. No new permanent service or arbitrary command endpoint.

### Browser reviewed-release handoff candidate (disabled pending acceptance)

The administrator dashboard can now select a release from the installed worker's compiled policy, prepare it via the fixed GitHub archive endpoint, protect and verify the two core recovery sources, seal the inventory, and explicitly confirm the candidate and inventory digests before applying. The existing Unix socket accepts only reviewed commit/digest fields; no URL, path, image name, command, or Docker arguments are supplied by the browser. Core authentication, same-origin checking, idle admission and the persistent maintenance claim remain in place.

The existing worker starts a fixed short-lived preparation container (network access only for the reviewed archive/build) and a separate no-network executor from the exact installed worker image. The executor survives core/worker replacement, keeps the installation bind read-only, and uses the existing narrowly scoped filesystem helpers for source/core restore. Its staging bind is private; the stopped-state checkpoint overlap guard is unchanged. Terminal finalization uses a fixed compare-and-replace in the verified running core as UID 10001; the sealed maintenance marker includes the result so the new core need not offer the old release again. Ambiguous starts, failed preparation, interrupted captures and nonterminal transactions require inspection rather than automatic retry. Fixed executor names and the exclusive dispatch receipt prevent duplicate attempts; cleanup of completed executor records is still an exceptional support operation for this initial one-update pilot.

Fresh install/resume provisions the private /opt/aftergrid-updates sibling; older installations may require explicit support migration before this feature is released. It must be root-owned mode 0700 and not a symlink. No new permanent container or broad host write bind is added. Both the release flag and approval list remain disabled/empty. A reviewed release must preserve the terminal status protocol, unchanged Compose and module scope, and compatible state schema. This is not a general arbitrary-release updater.

Before enabling any release, run the focused regressions and full native acceptance for the exact stacked changes, including browser authentication/CSRF, prepared release identity, protected backups, successful browser dispatch with portal reconnection, independent native app availability, forced schema failure and prior-state rollback, receipt replay refusal, and interrupted preparation/capture/restore behavior. Test the target release with real images and verify successful maintenance completion after restart. No live update or native validation of this new browser path has yet been performed. Keep manual support recovery for ambiguous failures; never bypass the release gate or maintenance marker.

## Core semantic versions and GitHub releases

The existing published GitHub tag `v1.0.0` is a historical release; its
portal still reports `0.8.26-dev`. Do not retag it or claim that old images
report a corrected version. Subsequent releases must set `core/VERSION`
to the exact stable X.Y.Z value before the release commit is tested and
tagged. Development builds retain their explicit -dev suffix.

The versioned updater selects a human-readable AfterGrid version while
submitting the same exact reviewed commit and preserving archive/source
SHA-256, fresh protected backups, isolated trial and recovery gates. Each
approved record now requires a unique stable version plus the two exact
digests. Candidate source version must match before build and activation.
Unknown or unversioned legacy approvals are not selectable. No new
production approval is supplied and the execution gate stays disabled.

Next: prepare versioned GitHub releases with exact commit-bound metadata,
changelog and a reviewed publication step; then connect a bounded, fixed
repository release discovery and separately reviewed future-release admission
so an installed updater can discover new releases without already containing
their commit hashes. Merely publishing a tag or listing a release is not
execution authorization. Preserve local/offline use and core-only update
scope; changes to optional module definitions still require separate
compatibility and lifecycle review.

### Maintainer release preparation

1. Choose the next stable semantic version after reviewing the actual release
   scope. Set `core/VERSION` and add the corresponding `## X.Y.Z` section
   to `CHANGELOG.md` in a normal reviewed PR.
2. Verify the exact main commit's relevant checks and compatibility before
   preparing a release. Run **Prepare GitHub release draft** manually on
   main with the matching stable version.
3. The workflow validates the immutable commit archive against the checked-out
   source tree and emits `aftergrid-release.json`, `aftergrid-source.tar.gz`
   and release notes. It creates a draft named AfterGrid X.Y.Z only, never
   changes a previous tag or publishes automatically. The write permission is
   limited to the draft job.
4. Review the draft, release notes, exact commit, digests and test evidence.
   Publish explicitly when approved. A published release is not yet an
   updater-approved executable target; existing production gates remain.

The old v1.0.0 tag remains untouched. No new version is selected or released
by adding this workflow. No release draft has been dispatched yet.

### Published release discovery

The System > Core updates screen now has an explicit Check for updates action.
The core queries only the fixed public AfterGrid GitHub latest-release API,
using the existing bounded no-proxy/no-redirect transport. It accepts only
published stable vX.Y.Z tags and compares numeric version components (a stable
version sorts after the same -dev version). Notes are bounded plain text,
with a fixed GitHub release link. Network failure is unavailable, not an
up-to-date result. No polling, persistent cache, new service, executable
authorization, asset download or update occurs. The existing local Refresh
status action remains usable offline. Recovery and maintenance deny online
discovery. Published releases and locally reviewed install options remain
distinct; future exact-release admission and successive-update validation
are separate follow-ons.

### Optional pre-update backup (operator requirement)

Before installing a prepared core update, ask whether to create a new Kopia
backup. **Back up first (recommended)** retains the existing protected snapshot
and isolated restore verification workflow. **Skip backup and install** requires
an explicit confirmation and does not require a configured Kopia repository,
create a new Kopia snapshot, or pretend one exists. Cancel makes no changes.
The administrator's decision applies to this update only.

Both paths retain exact release verification, idle maintenance admission,
previous images, and mandatory internal local state checkpoints used by the
isolated trial, promotion and rollback transaction. These checkpoints are
not independent disaster-recovery backups; the skip choice warns that disk or
appliance loss is not covered. Failed or ambiguous execution remains held for
inspection; no blind retry or fallback to skipping a requested failed backup.
The skip claim is separately recorded, bound to the candidate and worker job
baseline, and rechecked before trial and promotion. Tests cover the API,
worker admission and rendered choice; actual native skip-path promotion and
rollback acceptance must pass before production release activation.

### Future-release approval: fixed publisher, separate reviewed record

A normal installed updater must not require its executable to contain every
future release's commit hash. Reuse the official GitHub repository as the
publisher trust boundary: a separate reviewed change to
`releases/core-update.json` selects one stable release, or null when none is
approved. No extra service, user-managed key, arbitrary URL or automatic
execution is introduced. The record is deliberately empty.

The read-only resolver binds the document to the exact current main commit,
checks a strictly newer version, resolves the lightweight tag to the exact
approved release commit, and checks the published, non-prerelease GitHub
release's unique uploaded source asset size and SHA-256 against that record.
The source digest remains independently required. Network failure is unknown,
not an eligible update. A release tag, draft or notes alone never authorize
execution. The repository maintainers and GitHub HTTPS are trusted; this
does not independently protect against compromise of that publisher.

After exact release validation, review a separate PR setting the approved
version, commit, archive SHA-256 and source SHA-256 from the prepared release
evidence. Do not approve or repoint a previously published mutable tag.
The next executable slice must download only the exact reviewed archive,
verify full bytes and source digest before build, compare unchanged Compose
and module definitions, and persist a private immutable candidate approval
for the disconnected executor. Recheck the online approval before preparation;
keep installed local status and execution offline-capable. Successive updates,
cleanup, rollback and optional backup acceptance remain release gates.
The resolver is not wired to activation in this slice. Production execution
and the original compiled-in approval policy remain disabled.

### Exact approved archive preparation

The next internal preparation primitive downloads the actual published
`aftergrid-source.tar.gz` asset rather than relying on GitHub regenerating a
commit archive with identical compression bytes. The download uses only the
fixed official repository path and allows at most one HTTPS redirect to
GitHub's release-assets CDN. It streams with exact approved byte count and
SHA-256, removes incomplete output, and refuses to overwrite an existing file.

The installed version and official approval are checked again immediately
before candidate preparation. Archive extraction checks the exact commit,
stable source version, and approved source-tree digest **before** building
either image. The candidate plan durably records the exact resolved approval
inside the private root-owned staging directory; offline production scope can
recheck its version, commit and digests without contacting GitHub. This trust
boundary relies on local root isolation and the reviewed publisher; it is not
a separately signed release.

The function is gated and is not yet reachable from the browser. The default
approval remains null and production execution remains disabled. Existing
Compose/module configuration constraints, previous-image retention, trial,
optional Kopia choice, local checkpoint and rollback safeguards are unchanged.
The next slice must wire explicit online discovery to the worker's fixed
preparation request, preserve offline status/activation, and handle successful
terminal cleanup safely for consecutive updates. No native published-release
build or live installation is claimed here.

### Browser-approved release selection

The explicit core release check also asks the existing worker to check the
reviewed GitHub approval. The fixed helper has network access only for this
check, no Docker socket, a read-only installation mount and private staging.
It replaces its cached offer only after validating the exact release. Failed
checks invalidate the offer, not an already prepared candidate. Local status
reads that private cache without network access; it omits releases that are
not newer than the installed version. Approval status unavailable is distinct
from a release that is published but not approved.

The browser selects the semantic version; only the exact commit is sent.
The worker verifies that the commit is offered before starting the fixed
preparation helper. Preparation independently rechecks the entire approval
against GitHub before download and before build, verifies the exact bytes and
source, retains previous images, and publishes the private candidate receipt.
Offline execution retains its independent maintenance, backup-choice,
checkpoint, trial and rollback gates. Existing compiled approvals remain
supported during the transition. Neither an arbitrary commit nor a cached
offer alone authorizes execution.

Production remains disabled and the release approval file remains null.
This slice connects discovery to the existing controls; native browser
installation, guided orchestration, terminal cleanup and consecutive upgrade
acceptance remain outstanding. No live appliance changes or actual release
publication are implied.

### Guided core installation

Choose a version, select **Install update**, and choose **Back up first
(recommended)**, **Skip backup and install**, or **Cancel**. The choice is
made before preparation; nothing is downloaded or backed up until confirmed.
The existing browser workflow checks the exact selected release, starts
preparation once, waits for the matching candidate receipt, and creates and
verifies protected Kopia backups only when requested. It submits the same
exact candidate and either the sealed inventory digest or the explicit skip
flag. Internal stopped-state checkpoints and prior-image retention are still
mandatory rollback safeguards, not independent disaster-recovery backups.

No separate daemon, scheduler or durable browser task is introduced. Keep
the browser open during preparation and optional backup; if interrupted,
inspect status and explicitly continue from a prepared candidate or a sealed
capture. A failed or interrupted requested backup never silently falls back
to skipping. A changed candidate, lost authorization, unexpected maintenance
state or ambiguous installation submission stops the flow; do not retry a
possibly accepted mutation. Existing maintenance completion stays explicit.
The server retains authoritative admission and rollback checks. Browser
regressions exercise cancellation, guided skip and failed backup refusal;
native successive update and rollback acceptance is still required before
enabling production execution.

### Successive native upgrade acceptance

The existing exclusive disposable guided recovery fixture now builds two
distinct candidate versions from its reviewed build context, promotes them
in sequence, verifies runtime and installed source versions after recreation,
and observes Kiwix and Kopia container identity and reader availability
throughout. The first upgrade uses real protected snapshots and isolated
verification. The second uses the exact skip-backup maintenance marker and
requires the unchanged worker job baseline plus native local checkpoint
and promotion evidence. Prior interrupted rollback tests remain in place.

The skip marker is constructed by the disposable fixture, not a production
browser request. Browser admission, guided choices and terminal executor
cleanup have separate regression coverage. This test does not publish
synthetic versions or turn on production execution. The native run must pass
before claiming the successive version transition verified.

### Terminal cleanup for consecutive core updates

Finish maintenance now requires successful retirement of the exact completed
browser transaction when a verified promotion or rollback marker is present.
The fixed offline helper checks the candidate digest, terminal dispatch and
promotion journals, source transition, unchanged configuration and currently
healthy core/worker image identities. It removes only successfully exited
prepare/apply executors whose exact container ID, name, previous worker image
and command match the completed transaction. It never force-removes a
container, prunes an image, deletes a candidate directory or touches an
independent application.

The active candidate receipt is renamed to a digest-specific completed
receipt in private staging. The old offer is cleared, so the next update
requires an explicit release check. All prior source trees, image archives,
checkpoints and journals remain available; their storage retention policy is
a separate concern. A repeat cleanup after an interrupted response may use
the already retired receipt while the matching terminal maintenance marker
still exists. The portal releases maintenance only after the worker confirms
the exact retired candidate and outcome. Ambiguous or failed transactions
remain held for inspection. An explicitly rechecked release after rollback
is not an automatic retry.

This implements terminal cleanup, not evidence of successive real upgrades.
Native two-upgrade acceptance and rollback, including optional backup paths,
remain mandatory before production activation. The gate and remote approval
record remain disabled/empty.

## Shared core and native application update experience

Operator-approved direction: version and release notes first, advanced Docker
identities in details. An explicit check for updates queries official fixed
upstream repositories, not arbitrary image labels or user-supplied URLs.
Native module versions follow the upstream scheme (including LinuxServer build
suffixes, Jellyfin two-component releases, and DokuWiki date tags). The first
read-only slice compares the configured version with the latest stable upstream
release and reports whether the installed image matches the local reference.
A mutable tag or published upstream version is not proof of an installed
version, a reviewed compatible image, or authorization to install. Notes are
bounded plain text with a fixed upstream link. No automatic network requests,
asset downloads, or module mutation.

Next: review exact image availability and per-module compatibility, show
intervening release notes where available, then unify the guided update action.
Offer Back up first (recommended), Skip backup and install, or Cancel; retain
mandatory internal rollback protection where supported. Do not force Kopia
configuration or silently skip a requested failed backup. Preserve existing
per-module migration/recovery limits; no unsupported generic rollback promise.

### Central updates screen

System > Updates now places core updates and installed native application
release checks on one page. The existing application maintenance view reuses
the same release rendering/check helper. Check installed apps runs bounded
per-module requests sequentially, without polling or background downloads;
uninstalled and unsupported applications are omitted. Results remain visible
until the installed application inventory changes or the page is reloaded.
The existing App health tab retains Kiwix health and guarded-update diagnostics.
This is read-only discovery; Manage app links to existing application controls
rather than presenting an unapproved upstream version as installable.

### Cumulative release notes

When a newer stable release is found, read one bounded page of up to 20
official release entries. Display intervening versions in numeric/native
version order, omit prereleases, and cap notes to 16,000 characters.
Keep the latest release visible if history cannot be retrieved. Show a
partial-history notice for missing baseline, missing target, invalid entries,
duplicate versions, a full page or truncated notes. History is advisory;
unpublished versions or omitted upstream notes cannot be reconstructed.
Core history uses its runtime version; application history uses the configured
version, not an assumed installed image version. No extra service, scheduled
polling, automatic installation or expanded release authorization.

### Combined native browser-helper acceptance (U6)

The exclusive disposable guided fixture now exercises the same host helper
functions used by the browser: explicit discovery, cached offer, exact archive
preparation, production transaction, terminal retirement and another update.
The fixture supplies local publisher responses and a local archive, temporarily
enables the gate only in its host process, and uses real Docker builds and
core/worker recreation. It tests offline cache clearing and current/downgrade
refusal. The two backup choices use real protected snapshots/verification and
a fixture-created skip claim respectively. Existing interrupted rollback
coverage is retained, with an additional unit check for terminal rollback
identity and cleanup.

The fixture checks actual native Docker retirement using exited fixed-name
stand-ins, not actual worker-dispatched executors. The installed production
gate remains disabled; skip admission and final HTTP maintenance release
are fixture-assisted. Do not claim a combined real browser-to-worker
acceptance or release publication from this test. Exact head 77b121fb passed
Core run 46911485585 (635 passed, 1 skipped) and UI run 46911485842;
the native logs confirm both upgrades and retained Kiwix/Kopia availability.
Merged #182 as 9ea378ee.

### Historical v1.0.0 compatibility (U7)

The immutable historical tag points to
`35c1c48508a93fe0a3c9f34d0e40239dd028ae8e`. It reports runtime
version 0.8.26-dev, has no `core/VERSION`, and its compiled updater
execution gate is disabled with an empty approval list. Do not retag it or
expect it to discover and install a newer release directly.

At main `18581b6dd7888d7754dc4697df275ef5c9606894`, the historical
Compose file is unchanged, but the module tree differs in
`modules/routing/build.sh`: the new script records the exact PBF size and
hashes in the generated graph slot and refuses a changing input. Its
historical blob is `79f17a2b60647cf2a14c549d8e3890c306f3c6b9` and
the reviewed new blob is `4465f3c4655ae5624e03e17a5f5c32bb18216aed`.
Routing mounts the module directory read-only; do not change it during
a graph build, and do not delete or regenerate existing graph data simply
to make a core update eligible.

Keep the normal updater scope strict. The proposed one-time legacy bridge is
an advanced, explicitly reviewed maintenance operation, not a new permanent
service or a generic module migration engine. First validate a clean historical
fixture and preserve its exact prior source and native data. Use existing
maintenance admission to exclude concurrent work, migrate only the reviewed
routing script (or refuse a divergent installation), then reuse the existing
host-side reviewed core transaction with exact source and image evidence.
Test source/data restoration on failure and verify optional app container
identity and routing graph retention. The historical installed updater cannot
supply its own release gate, so the bridge requires a separately reviewed
bootstrap from the target's tools. Do not offer an untested console command
or publish an update as compatible until that path has passed native tests.

The new `scripts/legacy_bridge.py` is a read-only preflight, not an installer.
It requires independently reviewed archive SHA-256 values for the historical
commit and exact target commit. It compares the entire installed build context
with the historical archive, refuses Compose changes or unexpected module
changes, and verifies both reviewed routing-script blob identities and mode.
It reports the source digests and target version, never authorization to
activate. CI constructs archives from the actual fixed historical Git commit
and the checked-out candidate. This does not verify installed image identity,
maintenance admission, graph data, or migration/rollback at runtime. No
operator command for a real installation is offered yet.

The private fixed-file transition now atomically replaces only the exact
reviewed routing script and restores the historical script only after the
old core/worker tree and expected migrated module tree are confirmed. It
preserves file ownership/mode, syncs the replacement and directory, and
refuses repeat or divergent transitions. The historical and target archives
must remain retained and the caller must exclude concurrent jobs and graph
builds. The public command remains read-only. The one-time branch CI fixture
exercises the actual historical Git source forward and backward, checks
normal updater scope after migration and verifies retained fixture graph bytes.
Unit coverage adds an injected replace failure and refusal of restoration
after unrelated source changes. Exact historical preflight and reversible transition passed in Core run 46940330439.

The dedicated `tests/legacy_bridge_native_smoke.py` fixture builds actual
historical core/worker images from the fixed Git tree, starts Kiwix and
creates household state using historical HTTP endpoints. It admits idle
maintenance, transitions the exact routing script, builds a synthetic stable
candidate through the existing prepare/retain functions and runs the native
isolated trial. An injected canonical probe failure must restore the prior
images and source before the script is restored and maintenance released;
a new explicit attempt then exercises successful promotion. The Kiwix
container ID/start time and HTTP availability are observed throughout, as
are retained fixture graph bytes. The historical portal lacks skip-backup
admission, so CI supplies the exact skip marker after checking its real
maintenance and worker job baseline. No native Valhalla graph, actual
browser dispatch or public legacy migration command is exercised. The
fixture restores the normal CI image tags afterwards. Core run 46940330439 (job 143672835444) passed the actual historical rollback and promotion, with populated Kiwix catalog, exact ZIM bytes and retained routing fixture bytes. The later unrelated DokuWiki lifecycle form submit timed out; this was not a bridge failure. Production execution remains disabled.

### Installed worker dispatch acceptance (U6)

A separate exclusive disposable fixture now builds source copies with a
fixture-only enabled release gate, private root/staging paths and local
publisher metadata/archive transport. The real administrator HTTP endpoints
perform discovery, candidate preparation, optional verified Kopia capture,
exact apply admission, detached worker executor dispatch and maintenance
release/cleanup twice. No fixture-created maintenance marker or executor
stand-in is used. It checks runtime and installed source versions, retained
household state, unchanged Kiwix/Kopia container IDs and start times, and
Kiwix populated catalog and exact ZIM bytes. The second update checks that no backup jobs were
created. The regular source and release gate remain unchanged. It runs via
the existing guided CI entry point on non-export runs. Native Core run 46940177190 (job 143672293457) passed both sequences, with and without new Kopia backup; PR #184 merged as 4e31cb81. The the fixture substitutes publisher transport and exercises the HTTP
path, not browser DOM clicks or real GitHub release publication.

### Native registry availability (MU2 first slice)

The existing explicit release check now resolves newer release labels to
fixed repository and tag conventions for ten shipped native services. The
worker verifies its configured reference, checks numeric/native version
ordering, and reads registry manifests for its own supported platform using
existing bounded Docker metadata inspection. It does not accept a caller's
repository, image digest, URL or Docker options, pull layers, change local
images, or authorize installation. A unique platform manifest establishes
metadata availability only; a single unqualified manifest is unconfirmed,
as are missing, ambiguous, busy or offline registry checks. Release notes
remain usable when the registry check is unavailable. The portal distinguishes
available images from AfterGrid compatibility approval without adding another
button or background task. Native schema migration review, exact transition
approval and runtime version/rollback acceptance remain separate. MicroTAK
has no reviewed candidate image convention in this slice.

Core run 46940359242 (job 143672934963) passed 664 tests and full guided recovery/lifecycle acceptance; Production UI run 46940359212 passed. Earlier community native test failed downloading CyberChef from GHCR (EOF). Actual Jellyfin public runtime version retrieval is advisory and fails closed; no native module activation is authorized.

### Historical bootstrap admission hardening

The historical source is now pinned independently to the complete build-context
SHA-256 observed in native acceptance, not merely a matching operator-supplied
archive. The routing transition checks file identity and bytes while ignoring
incidental access-time changes. The next disposable acceptance exercises both
backup choices: a real historical protected Kopia capture, isolated verification,
seal and HTTP claim on the successful retry; explicit skip on the rollback
attempt. The private skip primitive requires a core-only historical capture,
unchanged worker job baseline and exact prepared/retained candidate. It stops
only the identified historical core container before comparing and atomically
replacing its maintenance marker, checks for overlapping writable core-data
binds, and restarts the same container before checking existing activation
evidence. A requested backup failure never falls back to skip. Kiwix and
Kopia remain independent; the fixture verifies their container identities.
The primitive is restricted to the exclusive disposable fixture. Public
preflight remains read-only; production bootstrap, release approval and
operator-facing activation are still gated. Native results for the expanded
acceptance are pending.

### Historical bootstrap — host command acceptance

PR #186 native Core run 46952593617 passed both the exclusive historical
skip claim with rollback and the real protected Kopia claim with promotion.
The next slice makes the existing bridge a single explicit host operation
for historical installations only. It authenticates via the existing
recovery client, checks the published approved target and exact source,
retains historical source outside the installation, uses the existing
maintenance and protected capture endpoints (or explicit skip), and invokes
the normal core transaction and terminal receipt cleanup. On verified
rollback it restores the exact historical routing script before releasing
maintenance. Ambiguous failures retain the hold and local artifacts; no
automatic retry or fallback from a requested backup. The CLI is read-only
by default. `--apply-reviewed` is release-gated and is not yet a supported
production command. The native fixture now calls the same host operation
with synthetic publisher approval and a fixture-only enabled gate. Results
pending. Do not run on an existing appliance yet.

### First real database-backed module candidate

Grocy ls352 to ls353 compatibility passed in run 46960042956 (#187). The
actual publisher images were tested with cold copied state; authenticated
account, location fixture and SQLite integrity survived. The exact previous
image restarted on the untouched original data, not the candidate's migrated
copy. This is compatibility evidence, not yet a guided application update
or a Kopia restore test. Keep the shipped Compose definition unchanged until
the reviewed manual update flow works. Defer further candidate expansion.

### Stable v1.0.1 release closeout

The historical host command passed native acceptance in Core 46984665024
(698 tests) and #188 was merged. The next stable release is v1.0.1, not a
retag of historical v1.0.0. The release candidate enables the existing
reviewed execution code but does not authorize any unreviewed release.
The approval document remains empty until the draft is checked. The existing
GitHub release workflow prepares the v1.0.1 draft only when the exact main
commit has passed Core and Production UI push checks. Separately review and
merge the exact version, commit, archive SHA-256 and source SHA-256 into
`releases/core-update.json`. The workflow publishes only the matching draft
and verifies the resulting lightweight tag. No live installation changes
or unapproved execution are implied by merging the release candidate.

### Superseding design: shared Compose-native module updates

The operator has directed that the bespoke Grocy and other module-specific updater approach be replaced before v1.0.2 publication. Use the existing worker queue and Compose project to pull the selected stable publisher image, recreate the module, and verify startup. Reuse release discovery and existing optional Kopia backup controls. A requested backup failure must not silently continue. The application publisher, not AfterGrid, owns supported migration paths and schema changes. Do not build a general migration engine, maintain an individual approval list for every image version, or promise automatic database rollback. Recovery uses matching prior image/data and upstream guidance. Keep existing installed selections and unrelated content/recovery features intact. Core updates remain separate. The replacement implementation and representative acceptance are recorded below and in ROADMAP.md.

The shared updater replaces the older application pilot implementation described above. Existing historical Kiwix rollback markers are never automatically removed; if one exists, keep the recovered image and inspect the retained job and backup records using advanced host recovery guidance before changing the image. The previous pilot scheduling preference file, job history, backups and image archives are not deleted. The shipped module directory is unchanged for core-update compatibility. An optional backup uses the existing application/content snapshot functions and records snapshot IDs in Activity; a requested backup failure aborts the update. A successful backup is not automatically restore-verified. Use Kopia to restore matching data under the publisher's documented recovery instructions.

A separate application compatibility workflow is no longer part of release acceptance. Use the shared representative lifecycle fixture with both backup choices; this verifies AfterGrid's operation rather than certifying every upstream schema migration.

### Shared updater acceptance and v1.0.2 candidate

PR #194 merged at `cbb02c714ef03bb1f5ef2ff835acb5496e890634`. Exact tested head `86b88d40993d4228407884f366b6beae4e6b6ac4` passed both Core runs 47018173909 (with Kopia backup) and 47018167401 (explicit skip), including 693 Python tests passed and 3 skipped per run, recovered-core startup, guided native recovery, and the actual shared Grocy pull/recreate and restart journey. Notes and Kopia container IDs and start times remained unchanged. Both Production UI runs 47018173793/47018167381 and Community policy run 47018173795 passed. Earlier native failure was corrected by restoring four missing job IDs in the existing restore verification progress calls; direct regression coverage was added. S1–S3 are complete. Release v1.0.2 supersedes the obsolete #193 candidate; the exact release main commit must pass Core and Production UI checks, then the draft and its archive/source SHA-256 evidence must be approved separately using the existing release mechanism. v1.0.1 and its current approval record remain unchanged until that approval. Native acceptance is representative, not a claim that every publisher's migrations are safe. No live appliances changed.

Release closeout: [v1.0.2](https://github.com/ramseys1990/AfterGrid/releases/tag/v1.0.2) published 2026-12-03 03:59:38 UTC (December 2 Eastern) at exact commit `4b2a3cb46eb34f30ac05f9f8d9a790da10d47ea2`. Main Core run 47023290859 retry (job 143981662564) and UI 47023290892 passed; draft workflow 47030829478 and publication 47031826930 succeeded. Approval PR #198 merged as `ec3f57fae234ca6556f4433f124508caec04566d`; archive SHA-256 `37e8c315897815e95f5953fbab7ede778ade5d643a4346065c703f64c30425aa`, source SHA-256 `5a9b4ce2bdebb777d91d96d969c737e637b002916bc6988fd2de6912120f8a15`. Public release and lightweight tag independently confirmed. README/AGENTS.md housekeeping #197 merged after publication; next-release version-bump automation is tracked in #196. Prior candidate failures were registry rate limits; first exact-main attempt failed on native DokuWiki setup timeout. Exact-main retry passed without bypass or source changes. No live deployment or blanket upstream migration certification; automatic module updates remain a separate future opt-in feature. No further shared-updater development required for this milestone.

### Preparing future core releases

Keep pending changes under `## Unreleased` at the top of CHANGELOG.md. Choose the version bump according to the actual change: patch, minor, or major. From a clean development branch, preview with `python scripts/bump_version.py patch`, then apply with `python scripts/bump_version.py patch --apply` (substitute minor or major as appropriate). Review the two changed files and submit a release preparation PR. The helper changes only core/VERSION and CHANGELOG.md; it never commits, tags, uploads, publishes or deploys.

After merge, the existing release workflow recognizes a stable core version newer than the current approved version, waits for exact-main Core and Production UI success, and prepares the immutable draft and generated notes. There is no per-release workflow edit. Review the draft archive/source checksums and merge the separate approval record as before. Repeated ordinary commits at the already-approved version do not start a new release. Never retag a published release. Review README claims and screenshots, and record evidence in the roadmap after publication. No release is initiated by this tooling change itself; the runtime remains v1.0.2.

Release housekeeping closeout (#196): #200 merged at `d5b146dcdce9b8372c5232d6c6e4bf18e04a143d`; exact-head Core 47032792957 and 47032800585 and Production UI 47032792977 and 47032800645 passed. Integrated main `97674b59e2d0112c591b3ce52897cc44c52be6f1` Core 47037708785 and UI 47037709196 passed. Tests cover patch/minor/major calculation, preview without writes, matching version/changelog edits, invalid and duplicate notes, and version mismatch rejection; existing artifact preparation and separate approval remain. Latest stable v1.0.2 verified unchanged. Generalized automatic draft creation will be exercised on the next intentional version bump; no dummy release or retag.


### Opt-in automatic application updates

Use the existing portal schedule loop and the same worker update action as
manual updates; no new container, daemon or update engine. Initial
behavior: disabled by default; an administrator opts in separately per running
supported application, chooses whether a new Kopia backup is required, and
accepts possible application downtime. A fixed weekly interval starts one
week after enabling. Routing and experimental TAK remain excluded. Core
updates remain explicitly separate.

Each due check uses the existing fixed upstream stable release and image
checks. Unavailable metadata, a stopped app, or no newer eligible image
does not install anything. A missing/uninstalled app disables its policy.
A requested backup must be supported and complete; never fall back to
skipping it. Only one update is admitted at a time, and active worker jobs,
content operations, recovery and maintenance take precedence. The existing
Activity job records show the update outcome; failure, interruption, or
uncertain dispatch pauses the policy until explicit re-enable. No automatic
database rollback, reinstall, or repeated uncertain dispatch.

The backend stores opt-in policy and last known job identity
in the existing core SQLite database. Restricted recovery modes do not run
the schedule. Managed recovery exports disable automatic update policies in the exported
copy and clear old worker job references, without changing the running
appliance's settings. Re-enable deliberately on the recovered appliance.
The administrator uses the existing Applications update dashboard: open
Automatic updates, select Off or a weekly backup choice, and Save. No live appliance activation is implied; this feature is on main and not in published v1.1.0. Track #222.

PR #223 merged as `929e98d536860d9f2ef6a41e110f1d9f0dcd21bb`. Exact-head Core PR run 47243983779 (job 144742216890) passed the full suite, including scheduled Grocy update with real Kopia backup, Compose pull/recreate, restart and unchanged unrelated containers. Core push retry 47243980666 (job 144755274275) passed the same scheduled native journey with explicit backup skip, then failed a later unrelated Jellyfin login selector timing assertion; earlier attempt stopped in existing recovery rollback protection. Both Production UI runs 47243980715 and 47243983702 passed; both Core runs reported 730 tests passed and 3 skipped. Scheduled native tests use deterministic official-release metadata fixtures and actual registry/image checks, worker jobs and application operations; unattended live publisher discovery and physical deployment are not claimed. Integrated-main validation remains separate.


### Release upgrade compatibility (December 10, 2026)

The published v1.2.1 updater requires identical base Compose and module
trees. v1.3.0 added the Tailscale module and changed the Maps README in that
tree, so a standard v1.2.1 to v1.3.0 preparation cannot pass the existing
scope check even on a clean installation. The exact failure in the
operator's appliance still needs the retained executor logs. Do not
remove the failed executor, edit module files, or retry the update
without review.

Before generating another release draft, compare the candidate's Compose
and module trees with the preceding approved release commit. The draft
workflow now refuses changed scope and lists the changed paths. This is
a guard for the existing strict updater, not a general migration mechanism.
It does not repair already published incompatible upgrade paths. Track
the one-time affected-version recovery and a real previous-release upgrade
fixture in [#273](https://github.com/ramseys1990/AfterGrid/issues/273).
Keep existing tags immutable and avoid restarting independent applications.

The targeted source regression downloads both exact published source assets,
checks their approved archive and build-context digests, and invokes the
v1.2.1 implementation in a disposable directory. A passing result confirms
the refusal, not a working migration or an actual live failure diagnosis.
