# Tailscale — development acceptance

**Unreleased.** Do not use this draft on a production tailnet. The optional
module uses the official userspace container, its native browser enrollment
and a private state volume. There is no additional identity provider, public
Funnel, host networking, TUN device, exit node, imported route or DNS change.

The initial remote access design advertises only the private IPv4 address
already configured for the appliance's LAN portal (/32). Use the same LAN
IPv4 URL remotely; the initial pilot does not configure DNS or a second
portal origin. Reserve that address before enabling remote access. The draft sets native `TS_ROUTES` to an empty string so containerboot clears previously advertised routes after authentication on startup. Re-enable only after checking the current address and tailnet grants. This is not yet a verified fail-closed restart: the upstream daemon may load saved preferences before containerboot applies that reset. Revoke the old route in Tailscale before changing addresses, and test the entire restart window (including unexpected restart) with denied traffic before release. A /32
limits destination addresses, **not ports**. Tailnet grants are additive;
an existing broad allow rule may make a new narrow grant ineffective.
AfterGrid does not read or modify tailnet policy and cannot certify its
permissions. Native route approval and authorization are separate operations.

Official references:
- https://tailscale.com/docs/features/subnet-routers
- https://tailscale.com/docs/features/access-control/grants/grants-explained
- https://tailscale.com/docs/reference/syntax/policy-file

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

## Identity and recovery

The module's private named volume is retained by normal Compose stop,
recreate and down. Do not include it in portable replacement-host recovery
or copy the node identity into a second live appliance. Remove retired
nodes in the Tailscale admin console; re-enroll a new appliance as a new node.
Local access does not depend on enrollment or Tailscale connectivity.
