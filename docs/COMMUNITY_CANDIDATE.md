# First community application candidate: CyberChef

Status: candidate only, not approved for installation or listed in Marketplace.

CyberChef provides local browser-based file and text utilities (for example
checksums, encoding/decoding and format conversion). Reuse its upstream
container rather than writing similar AfterGrid tools. No separate user
database or application-specific backup service is intended.

Reviewed source references:
- https://github.com/gchq/CyberChef/tree/v11.6.0
- https://github.com/gchq/CyberChef/blob/v11.6.0/Dockerfile
- https://github.com/gchq/CyberChef/pkgs/container/cyberchef

The upstream v11.6.0 Dockerfile builds a static website and serves it using a
pinned unprivileged Nginx base. Published Apache-2.0 package, with amd64 and
arm64 images in the index:
`ghcr.io/gchq/cyberchef@sha256:847b3a20804815014babe9cfa628a1fd1980d92f98240f48cfc6c8e2f5ff7a14`.

The first disposable smoke pulls that exact upstream reference, checks the
image has no declared volumes, starts it with a read-only filesystem,
numeric non-root user (101:101 candidate), dropped capabilities,
no-new-privileges, no network, and only a temporary /tmp. Verify native
HTTP readiness and the served application. No custom image build,
host mount, Docker socket, external service, or real appliance access.

This is a screening check only. Before admitting a module to the core,
review published release provenance, dependencies/security advisories,
actual image configuration and supported architecture, browser asset
loading and common offline operations. Verify no required server-side
user state, no unexpected external requests during ordinary offline
use, and document that optional URL/network operations require
connectivity. Browser-local preferences/recipes are not a server
backup. Do not expose private information or label the software
network-isolated on the shared AfterGrid apps network.

Use existing Compose lifecycle and explicit LAN sharing only after the
worker admission policy and actual native module integration are verified.
Do not weaken the policy to accommodate an unsuitable candidate.

## Upstream release review — 2026-11-30

- [Official v11.6.0 release](https://github.com/gchq/CyberChef/releases/tag/v11.6.0), November 20, 2026, marked latest when reviewed. GitHub reports verified tag signature and verified commit `f464d62`. This verifies the published source release indication, not an independent signature or attestation for the OCI artifact.
- [Pinned release changelog](https://github.com/gchq/CyberChef/blob/v11.6.0/CHANGELOG.md) records the Nginx CVE remediation and npm dependency security updates in 11.6.0; earlier 11.1–11.5 releases contain fixes for availability, input handling and browser security issues. [Upstream advisory index](https://github.com/gchq/CyberChef/security) lists five advisories; the [recipe parser advisory](https://github.com/gchq/CyberChef/security/advisories/GHSA-w74r-jxjh-gwr6) explicitly identifies 11.3.0 as patched. The other individual advisory detail pages could not all be retrieved during this review; do not claim exhaustive advisory clearance.
- [Upstream security policy](https://github.com/gchq/CyberChef/blob/v11.6.0/SECURITY.md) supports patches on latest release only and warns against relying on cryptographic correctness. Document browser-local storage/recipes, avoid untrusted shared recipe links and do not market as a security-critical cryptographic tool. Optional network operations can make requests; ordinary offline operation is being tested independently. No new AfterGrid authentication, server or scanning daemon is needed.
- Exact upstream OCI digest was pulled and used in native screening and actual worker lifecycle acceptance. Image is stateless on server in tested configuration; browser-local data is not captured by server backups. Only amd64 runtime has been tested. Dependency/image vulnerability review and OCI source-to-image provenance are not exhaustively verified; core registration remains gated. #133 offline browser and #134 port/LAN tests pending.

## Published advisory applicability — 2026-11-30

All five advisories currently shown in the upstream repository's public advisory index were retrieved and checked against the exact reviewed version 11.6.0. The reported fixed versions are:

| Advisory | Upstream fixed version |
|---|---|
| [GHSA-444r-v5rp-3xwm](https://github.com/gchq/CyberChef/security/advisories/GHSA-444r-v5rp-3xwm) | 11.5.0 |
| [GHSA-gp3c-3939-33f7](https://github.com/gchq/CyberChef/security/advisories/GHSA-gp3c-3939-33f7) | 11.4.0 |
| [GHSA-w74r-jxjh-gwr6](https://github.com/gchq/CyberChef/security/advisories/GHSA-w74r-jxjh-gwr6) | 11.3.0 |
| [GHSA-fx6f-382r-j72c](https://github.com/gchq/CyberChef/security/advisories/GHSA-fx6f-382r-j72c) | 11.2.0 |
| [GHSA-hjwj-84x5-h7gr](https://github.com/gchq/CyberChef/security/advisories/GHSA-hjwj-84x5-h7gr) | 11.1.1 |

The published affected ranges do not include 11.6.0. This supersedes the earlier partial retrieval; it is not an exhaustive vulnerability assessment. Independent CI-only [#136](https://github.com/ramseys1990/AfterGrid/pull/136) checks the exact OCI artifact and production dependency lockfile from source commit `f464d62c7c943cda9749a765932a7548ba9bfb16`. High/critical findings require applicability review; failure to fetch an advisory database or audit result is not a clean result. Scanner image is pinned to the official Trivy 0.76.2 digest; it does not run on appliances. No independent source-to-OCI build attestation was established.

## Bounded version-change policy

For the stateless pilot, new versions are authorized only by a separately reviewed core release. Export any browser-local recipes before a planned change. Remove the old application and install the newly reviewed version using the existing administrator controls; no auto-upgrade, arbitrary image selection, or persistent-data migration. [#137](https://github.com/ramseys1990/AfterGrid/pull/137) verifies actual prior 11.5.0 and target 11.6.0 images in a disposable fixture, refusal of definitions until trusted review changes, unchanged sibling container, and explicit remove/install. Earlier version is a test fixture only, not an approved alternative. Testing pending. Core-only update isolation is checked separately by the existing guided recovery smoke. Physical LAN acceptance is separate from disposable private-network checks.
