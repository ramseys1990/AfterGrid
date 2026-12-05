# M3 reviewed community module admission

## Decision: core-shipped executable definitions, data-only Marketplace

M3 uses the existing reviewed core release/update boundary for executable
definitions. The Marketplace will advertise exact core-approved module versions;
it cannot provide Compose files, environment, images, commands, URLs for
readiness, arbitrary permissions, or worker configuration. This deliberately
trades immediate third-party executable publication for a smaller trust boundary.
A new or changed executable module requires a reviewed core release first.
No signing service, marketplace daemon, arbitrary Compose import or second
lifecycle manager is introduced. Independent executable distribution, if ever
needed, requires its own security design; HTTPS/checksums on Marketplace
metadata alone do not authenticate software against catalog compromise.

## M3.1 initial native contract

Use the existing modules/<id>/module.yaml (JSON-compatible YAML) and compose.yaml.
Reserve the community- prefix for new reviewed module IDs; never reuse a
built-in ID or allow a remote listing to register one. The core worker's reviewed
policy is authoritative, independent of the Marketplace manifest. The first
pilot is a single service, no dependencies, no state or secrets, one TCP port,
explicit numeric non-root user, read-only root filesystem, ALL capabilities
dropped, no-new-privileges, pinned OCI image digest, and only the existing
AfterGrid apps network. Only an explicitly reviewed optional /tmp tmpfs is
allowed. No privileged mode, host namespaces, devices, host binds, extra
capabilities, build, arbitrary command/entrypoint, includes, extends, env files,
profiles or extra services. Additional persistent/configured modules require a
separate reviewed extension, including per-module own paths and Kopia coverage.
Stateless means no user-managed persistent data; verify this against the image.

The contract pairs the existing native manifest fields (id, name, category,
description, upstream, port, dependencies, readiness_url and LAN policy) with
core-owned review metadata: exact version, architecture list, image digest,
container port, source/license reference, stateless backup policy and release-only
update policy. A catalog may display these facts but must never change them.
No arbitrary architecture, configuration, dependency, permission or update
selection in the first pilot. Record native authentication requirements; first
pilot must expose only explicitly public read-only local functionality and no
private data. Shared AfterGrid apps networking is **not** network isolation.
Review network behavior of the upstream image; do not promise egress prevention
or treat cap dropping as protection from all software vulnerabilities.

## M3.2–M3.3 admission sequence

1. Core maintainer approves the exact module and pinned manifest/Compose bytes.
2. Worker validates identity against an independent core-owned allowlist; unknown
   community IDs are unavailable. No downloaded definition can self-authorize.
3. Before mutation, validate the exact core-owned source files and resolve Compose
   using fixed project name, file, environment and paths. Validate the complete
   normalized configuration using a deny-by-default schema and exact reviewed
   image, service, ports, network and security settings. Raw YAML scanning alone
   is not sufficient. Reject unknown keys rather than silently ignoring them.
4. Reuse authenticated, CSRF-protected existing module actions and native queue;
   do not add a generic command or container API. Recheck admission on execution,
   and use the same validated effective config for mutation. Refuse unsupported
   update/recovery overrides until separately supported.
5. Marketplace listing must resolve to an exact worker-approved module version.
   Missing or incompatible modules say a reviewed AfterGrid update is required.
   No install merely by refreshing metadata.

The worker integration reuses the existing queue and fixed lifecycle stages.
The worker-image approval map is empty: no community application is admitted.
Source files are verified at discovery and queue execution; each existing
mutation resolves the approved source with fixed native Compose options and
passes the validated effective configuration back through stdin. No new API,
service or persistent generated config is needed. Updates and special offline
recovery overrides are deliberately refused for community modules until tested.
Native integration checks, release provenance, first candidate review, actual
lifecycle, offline functionality, recovery and designated LAN acceptance remain
outstanding. Official module paths are unchanged.

## M3.4–M3.6 acceptance

Select one maintained, small, useful offline-capable candidate with published
source/license and architecture support. Review immutable image digest and
image contents/entrypoint, native read-only behavior and network requirements.
Test real readiness, explicit LAN opt-in, start/stop/restart, uninstall with
retained applicable data, controlled core-shipped version changes, port conflicts,
malformed/unapproved definitions, offline operation and native recovery. Test
on disposable Linux before designated appliance acceptance. Stateless pilot must
prove no user state is lost; do not invent a meaningless data backup. Preserve
all existing application workloads and do not enable new modules by default.

## Risk-based vulnerability review

Follow the repository-wide security review in AGENTS.md. Retain complete scan
reports, including high/critical findings. Distinguish a successful scan from
a release decision. Group duplicate occurrences by vulnerability and affected
component; examine advisory prerequisites, exact image, actual runtime feature
use, exposure, privileges, impact, mitigations and upstream fixes. Document
remaining risk and the basis of the decision in the candidate review. An
unreachable or unused affected component may be acceptable with evidence;
an unresolved material risk or unavailable scan is not an approval. Keep
normal upstream updates simple and never treat a clean scanner as proof of
safety. This does not change the existing executable admission policy,
worker allowlists, functional acceptance or required release approval.
