# Tailscale — optional remote access

The module is optional and available in source on main. Check the published release and the remaining physical acceptance in [#245](https://github.com/ramseys1990/AfterGrid/issues/245) before relying on it. The optional
module uses the official userspace container, its native browser enrollment
and a private state volume. There is no additional identity provider, public
Funnel, host networking, TUN device, exit node, imported route or DNS change.

The initial remote access design advertises only the private IPv4 address
already configured for the appliance's LAN portal (/32). Use the same LAN
IPv4 URL remotely; the initial pilot does not configure DNS or a second
portal origin. Reserve that address before enabling remote access. The daemon
loads an empty route list from its native startup configuration before it can
connect. The setting remains unlocked so an administrator can explicitly request
the route after checking the address and tailnet grants. Revoke the old route in
Tailscale before changing addresses. An enrolled rehearsal on a private Headscale
network retained the device identity and cleared saved route preferences. A previously approved route remained unreachable throughout an unexpected restart in the isolated Headscale fixture; official multi-client tailnet acceptance remains deferred. A /32
limits destination addresses, **not ports**. Tailnet grants are additive;
an existing broad allow rule may make a new narrow grant ineffective.
AfterGrid does not read or modify tailnet policy and cannot certify its
permissions. Native route approval and authorization are separate operations.

Official references:
- https://tailscale.com/docs/features/subnet-routers
- https://tailscale.com/docs/features/access-control/grants/grants-explained
- https://tailscale.com/docs/reference/syntax/policy-file

## Candidate security review — 2026-12-07

The upstream [container registry](https://github.com/tailscale/tailscale/pkgs/container/tailscale)
still identifies v1.106.4 as the latest stable image. Retain the official
multi-architecture digest in Compose; do not rebuild or silently substitute
the image to reduce scanner counts.

Evidence from source head `4dbe66c4789bfb392b4ed400849ba4cc16f82639`:
[image scan](https://github.com/ramseys1990/AfterGrid/actions/runs/47524264433/job/145687121196)
reported 7 HIGH package occurrences (3 unique CVEs), 11 MEDIUM, 10 LOW
and no CRITICAL; [native smoke](https://github.com/ramseys1990/AfterGrid/actions/runs/47524264433/job/145687120831)
passed disconnected startup and pending browser login. Both runtime probes
reported the OpenRC HTTP service package absent, zero httpd/OpenRC processes,
two native processes, and zero native processes mapping OpenSSL libraries.

| Finding | Installed / scanner fix | Preliminary applicability |
| --- | --- | --- |
| [CVE-2026-140044](https://bugzilla.redhat.com/show_bug.cgi?id=2588106) | BusyBox, busybox-binsh, ssl_client 1.37.0-r20 / 1.37.0-r21 | The reported OpenRC HTTP service configuration is absent in both smoke probes. The candidate uses containerboot, with no published ports. The observed vulnerable service path is not active. |
| [CVE-2026-107494](https://access.redhat.com/security/cve/cve-2026-107494) | libcrypto3, libssl3 3.5.9-r0 / 3.5.10-r0 | OpenSSL QUIC resource-exhaustion issue. Neither native process mapped the libraries in either pre-enrollment probe. No affected OpenSSL QUIC endpoint was demonstrated; enrolled operation remains unverified. |
| [CVE-2026-124709](https://openssl-library.org/news/secadv/20261117.txt) | libcrypto3, libssl3 3.5.9-r0 / 3.5.9-r2 | OpenSSL QUIC server memory-retention issue; upstream rates it Low, scanner HIGH. Same runtime observations and limitations as above. |

These observations reduce concern for the tested configuration but are not
a blanket vulnerability waiver. The probes do not establish static linkage,
later library loading, behavior after enrollment, or other architectures.
Repeat the existing applicability probe during connected routing and review
the exact release image/scan (including other findings) before publication.
The [Dec 8 rescan](https://github.com/ramseys1990/AfterGrid/actions/runs/48160372171/job/147810941877)
on `a837dcd` reported the same 7 HIGH occurrences, 11 MEDIUM and 10 LOW,
with no CRITICAL. Both [native probes](https://github.com/ramseys1990/AfterGrid/actions/runs/48160372171/job/147810940603)
again reported no OpenRC HTTP package/process and no native process mapping
OpenSSL. Connected routing applicability is still unverified.
Prefer an official patched image when available. Do not equate zero findings
with safety or a successful scan with release approval. No new runtime
service, scanner suppression, or production exposure is needed for this review.

## Required controlled acceptance before publication

Use a dedicated test appliance and isolated test tailnet, with no personal
data or credentials in evidence. Begin with dummy allowed and denied HTTP
listeners and an unrelated private address. Disable automatic route approval;
review all effective grants, not just newly added ones.

1. Install via the actual AfterGrid browser workflow. Confirm no remote
   reachability before enrollment. Sign in via the official link, without
   storing it in logs or browser persistent storage.
2. Restrict access to the test appliance's exact address and intended test
   TCP port, for a designated client. Use native policy tests for both
   allowed and denied clients/ports. Request the route in AfterGrid;
   confirm separate native approval is required.
3. From an authorized remote client, verify the allowed dummy listener.
   Verify the denied listener, unrelated private device and unauthorized
   client cannot connect. Do not expose real app services until this passes.
4. Verify the original portal LAN URL remotely, using actual admin login
   and CSRF checks; allow only explicitly shared test applications.
   Confirm unshared applications and other appliance ports remain denied.
5. Withdraw the route and verify traffic stops. Check module stop/start,
   removal/reinstall, native update, address changes and restart behavior;
   no stale route may expose another device. A failed withdrawal must
   result in a confirmed stop or explicit instruction to revoke in
   Tailscale before restarting. No changes to unrelated containers.
6. With the WAN unavailable, verify ordinary LAN portal and apps still work.
   Test in an unprivileged supported Proxmox guest and on Linux.
7. Test existing recovery capture with Tailscale installed; explicitly omit
   identity from the replacement package. Verify replacement does not
   activate a copied node, enroll as a new device online, revoke the retired
   identity and reapply restricted permissions. Verify original state is
   preserved across ordinary same-host lifecycle.

Keep the PR draft until these checks and release-specific vulnerability
review are recorded. A native status of connected or advertised is not a
successful remote connectivity test.

## Live smoke test — 2026-12-08

On an unprivileged Proxmox guest, AfterGrid installed and restarted the
module, showed the official sign-in link, and connected after enrollment.
AfterGrid advertised only the appliance's IPv4 host route. Tailscale required
a separate approval before the route became usable.

A Windows laptop away from the LAN loaded the allowed test listener.
A second listener on the same host remained reachable from the LAN and
timed out from the laptop. The previously allowed listener also timed out
after the route was revoked and withdrawn. The regular LAN portal stayed
healthy. The test services were stopped and the prior tailnet policy was
restored.

In a follow-up on the same candidate, the off-LAN laptop loaded the staged
portal and signed in with a disposable administrator account. A temporary
policy limited tailnet access to that laptop and the staged portal's TCP
port. After route approval was revoked and the advertisement withdrawn, the
laptop's portal health request timed out. The prior policy was restored,
the Tailscale container was stopped, and the staged portal returned to
loopback. Proxmox and the regular LAN portal remained reachable throughout
their respective checks.

Both runs used an existing tailnet and candidate `05a81e5`. A live
unauthorized-client test, explicit CSRF checks, and the remaining isolated
release acceptance checks are still open.

## Marketplace discovery

The development candidate exposes Tailscale in Marketplace Applications only
when the installed core reports the fixed native module as installable and
administrator-only. The listing opens the existing application setup and
management controls; it does not download executable Marketplace definitions
or enroll automatically. Discovery works from local module metadata, even
without a downloaded catalog. Installation and enrollment still need internet.

The [browser regression](https://github.com/ramseys1990/AfterGrid/actions/runs/48160372144/job/147810941010)
passed on `a837dcd`: an unavailable native module is not listed, setup opens
its existing install control without enrollment, and management opens the
running module. All seven workflows passed on that head. This is still a
fixture-backed browser test, not an actual Marketplace install on an enrolled
appliance. Complete release acceptance before publishing a compatible core.

## Disconnected lifecycle and shared updater

All eight workflows passed on `82535c7`. The [native smoke log](https://github.com/ramseys1990/AfterGrid/actions/runs/48187415548/job/147906025261)
confirms Compose removal and reinstall retained the state volume and marker,
with no enrolled node or advertised route. This does not establish enrolled
restart behavior. Shared updater regression coverage now also exercises the
fixed Tailscale publisher, pull and recreate failures, and refusal to capture
device identity through the optional backup control. These new updater tests
are pending and use fixtures, not a real upstream upgrade.

A native Marketplace acceptance step is now included in the existing disposable
Linux Compose smoke. It uses the real browser install control and worker,
checks subsequent management discovery, runs restart/stop/start/removal/reinstall,
and compares the core and Kiwix container identities. It never enrolls or
changes tailnet policy. Results are pending; this does not test connected
routing or simulate a WAN outage.

Both [PR](https://github.com/ramseys1990/AfterGrid/actions/runs/48200535550/job/147951418955)
and [push](https://github.com/ramseys1990/AfterGrid/actions/runs/48200528828/job/147951396634)
Linux smoke logs on `7e3f9c4` confirmed the native Marketplace and lifecycle
step passed. Both full jobs later failed at DokuWiki setup (#244).

The existing guided recovery and disconnected replacement drills now include
an unenrolled Tailscale instance with a disposable volume marker. They require
explicit omission acknowledgement, check source volume retention, and verify
no replacement identity volume or offline module activation. Results are
pending. These tests do not copy or enroll a real tailnet device.

## Identity and recovery

The module's private named volume is retained by normal Compose stop,
recreate and down. Do not include it in portable replacement-host recovery
or copy the node identity into a second live appliance. Remove retired
nodes in the Tailscale admin console; re-enroll a new appliance as a new node.
Local access does not depend on enrollment or Tailscale connectivity.
