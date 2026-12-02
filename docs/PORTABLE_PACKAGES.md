# M6 — Portable resources

## Operator journey

On the source appliance, select installed themes and verified, redistributable
offline reference archives; review the size, omitted items and prerequisites.
Export one portable data package. Move it via USB or LAN. On an independent
compatible installation, review and verify that package locally, confirm
import, and use the existing Appearance and Library controls. Never require WAN
for local verification or data import. A missing native reader is reported
explicitly, not silently downloaded.

## First implementation boundary

Use one uncompressed ZIP64 archive with a bounded canonical JSON index and
fixed, content-addressed entry names. No extraction by supplied paths, symlinks,
directories, compressed payloads, nested archives, executable packages, SQL
databases, arbitrary URLs, or private application directories. Stream hashes
and exact sizes; reject extra/duplicate members, invalid metadata, corrupt
bytes, incompatible content, and destination collisions. Select at most 16
resources. Theme data uses the existing theme validator; exact Kiwix ZIM
metadata uses the existing content validator. Content-addressed theme exports
are the validated installed package, not a claim of original marketplace
artifact bytes. Require explicit redistribution acknowledgment; private
themes must not be exported. No whole-database export, sessions, credentials,
households, notes, recovery configuration or application state.

Archive hashes detect corruption, not publisher identity. An administrator
must trust the person/media providing an archive. Import data as local
resources without adding or replacing trusted Marketplace catalogs/receipts.
No automatic theme activation, overwrites or LAN sharing. Report missing
prerequisites and omissions rather than treating a portable resource archive
as complete appliance recovery. Regional map/routing presets do not identify
immutable archive bytes; defer until their exact local receipts and licensing
can be safely carried without rebuilding the native downloader.

## Follow-on slices

1. Pure bounded archive format and exact verification; unit tests.
2. Source selection and destination admission using existing core storage,
   theme table and Kiwix index. Streaming transfer with bounded disk space and
   explicit confirmation. Preserve completed resources and refuse conflicting
   files. No new service or queue.
3. Separate native image prerequisite workflow, only for a core-shipped
   reviewed module and exact authenticated image identity. Reuse the existing
   Docker image save/load implementation where its trust boundary fits.
   Never accept an arbitrary tar/Docker image or new Compose definition merely
   because a portable manifest contains a checksum. Until that path is
   validated, require a pre-installed compatible native reader.
4. Real disposable disconnected transfer to an independent core, content
   reading, theme selection, corrupt/collision refusal and source preservation.
   Physical USB/LAN release checks and external trust expansion remain separate.
   Additional trusted catalogs are deferred: no demonstrated need to add a
   second origin, signing or separate identity infrastructure.

A portable pack is a selected distributable resource set. Kopia and existing
recovery assets remain the path for private backups and complete appliance
replacement.

## Native acceptance and reader prerequisites

The #155 native smoke passed Core run 46683184530 and UI run 46683184866;
merged at `c1ed9aabcf5955fb114068d0b79b12e0ee953b8a`. It used a real pinned
OpenZIM fixture, native indexing and article serving, independent data stores,
and a network-none container. This is not two physical appliances or a
complete disconnected installation.

The next slice allows a normal Kiwix installation to reuse a locally present
image only when the immutable digest from the installed release's Compose
configuration resolves locally and matches Docker's recorded repository digest.
The normal readiness check and no-pull Compose startup are unchanged. Missing
or unverified images follow the ordinary install path; portable import itself
never downloads anything. No new archive loader or trust source is introduced.
The existing private recovery loader requires an empty Docker daemon and is
not a safe general-purpose image importer for a running appliance. A data
package cannot authorize executable content. Independently authenticated image
transfer remains a separate, unverified acceptance requirement. Tests for the
local-image reuse slice are pending.

### Offline executable identity evidence

The first executable-admission slice is a pure, offline digest-chain validator.
It starts from the immutable registry digest in the installed reviewed release,
not an identifier asserted by a portable package. Raw registry index bytes,
the selected unique platform manifest, and image config bytes are checked in
sequence against SHA-256 and descriptor sizes. The validated config ID and
ordered uncompressed layer identities can then anchor the separate archive
admission step. Only linux/amd64 and linux/arm64 are supported.

This is not an image importer. No Docker load, tag, Compose change or new
trust source is authorized by these results. The actual archive format, all
layer bytes, safe local image admission and disconnected installation must
still be validated before enabling an executable transfer feature. Registry
evidence must preserve exact raw bytes, rather than reserializing JSON.

### Native archive normalization

The next review slice verifies a single native Docker save against the
release-authenticated config and ordered uncompressed layer digests. It reads
only bounded regular tar members; no filesystem extraction, arbitrary image
tags or incoming OCI index are passed to Docker. A fresh tag-free archive
contains only the exact config, verified uncompressed layers and generated
manifest. Compressed gzip layers are decoded under size limits. The caller
must own exclusive private staging and discard partial output on failure.
Native Docker save/load acceptance is added to the existing disposable fixture
test. That fixture uses synthetic registry evidence for a locally built test
image; it does not prove the actual pinned Kiwix registry chain or production
admission. No runtime import endpoint or loader is enabled in this slice.

### Native admission acceptance

The next slice uses the already-reviewed Kiwix digest as the sole executable
trust anchor. The fixed admission helper verifies and normalizes the incoming
archive before loading only its generated tag-free image through Docker.
It checks the resulting exact image ID, ordered layers, platform and unchanged
unrelated image inventory/tags. Repeated import verifies the supplied bytes but
reuses an existing exact local image. No service is started by admission.
A disposable test acquires the actual registry proof and saves the reviewed
native image, then transfers the files to an independent Docker daemon
inside a network-none harness and tests actual reader HTML. The test is not a
production portal integration. Its results remain pending; no executable
uploads are enabled by this slice. The browser integration and full physical
transfer remain separate acceptance requirements.

### Reader prerequisite transfer file

The executable prerequisite is a distinct, bounded uncompressed ZIP containing
only the exact registry evidence, image configuration and one native Docker
save. It is deliberately separate from data-only resource packages and private
recovery exports. Source preparation requires the reviewed local image and
exact registry evidence; the destination checks the installed release's pin
and architecture and independently verifies all supplied bytes with no WAN.
The existing Docker save mechanism is reused. This helper does not yet add a
portal endpoint or start the module. Browser integration and acceptance remain
open; the real disconnected test now exercises the production package helpers.

### Existing worker lifecycle integration

The reader transfer uses the existing private worker socket, two fixed
private staging slots and the ordinary serialized module job queue. A
confirmed import is allowed only when Kiwix is not installed, checks ports,
authenticates the exact release image, then records a fixed local image-ID
Compose override and uses existing no-pull/no-build startup and native
readiness. Normal stop/start and uninstall use the same reviewed selection
while its release pin matches; no other module is modified. Recovery modes
retain their separate controls. Temporary transfers can be cleared without
removing installed resources. No arbitrary worker commands or image references
are accepted. Source export requires explicit redistribution confirmation.
The browser proxy and rendered workflow are not yet included in this slice;
unit and native acceptance remain pending.

### Browser transfer and full acceptance

The optional Kiwix transfer section on Portable Resources prepares a separate
reader ZIP (explicit upstream redistribution confirmation), downloads or uploads
that ZIP, then queues verified offline installation through the existing worker.
No terminal or new account is required. A compatible destination with Kiwix
already installed needs only the data ZIP. Both temporary files can be cleared
without deleting installed content. Source reader preparation needs internet
access to obtain the exact registry evidence; destination import does not.

A real Chromium fixture tests the rendered controls separately from native
acceptance. The full native test starts a fresh core/worker on an independent
Docker daemon without WAN access, uploads the real release-pinned reader
package through the authenticated portal, installs it using the existing
worker queue, imports actual ZIM and theme bytes, serves the native article,
stops/restarts the reader, clears staging and verifies unchanged source ZIPs.
The trusted bootstrap images are separate test fixtures, not part of either
portable package. No production appliance is modified. All new acceptance
results remain pending; physical USB/LAN transfer remains separately tracked.

## Verified integrated result — 2026-12-01

All implementation slices #151–163 are merged. Exact #163 head
`85dddbaf149bb05b6e0a0fcff92fe67973699f03` passed Core
[46765070295](https://github.com/ramseys1990/AfterGrid/actions/runs/46765070295)
and Production UI [46765069999](https://github.com/ramseys1990/AfterGrid/actions/runs/46765069999);
merged `76b6cbf03a8d28dcffa7bf035716c9d84f8472dd`. Actual Core job
143063485749 logged successful independent disconnected portal reader upload,
verified native installation, ZIM/theme import, article HTML, stop/start,
cleanup and unchanged source ZIPs. Native resource collision refusal,
missing-reader refusal, exact reuse, and source preservation also passed.
Private core export preserves installed theme records without including the
staged ZIPs or active sessions. The prior pending implementation notes above
are historical, superseded for this bounded scope by the successful run.

Physical USB/LAN transfer and restored portable-imported theme/package
metadata on a designated appliance remain unverified. No release activation
or physical device test is claimed. Other application images and map/routing
assets remain outside the supported portable formats.

## Native recovery of imported resources — verified

#165 merged `dac6d947fc26787608b40e414cf8acf247184fe6`; Core
46798733110 and UI 46798733072 passed. Job 143179341453 confirmed
the actual portable-imported theme/default and exact ZIM survived native
Kopia backup and restoration, the original transfer remained unchanged,
and temporary staging ZIPs were excluded. The separate empty-daemon
disconnected replacement also passed with the imported theme/default
and exact archive. This supersedes the pending automated recovery note
above; designated physical LAN/USB acceptance remains deferred in #166.
