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
