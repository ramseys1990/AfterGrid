# Local network access

AfterGrid is a LAN-first appliance. The installer detects the private IPv4 source address of the default route and prints the portal URL. If it cannot detect one, it falls back to loopback; use AFTERGRID_BIND to choose the correct private address. No wildcard/public bind, router changes, public DNS or external identity provider is required.

## Configure once

Reserve the server address in your router, e.g. 192.168.10.4. Open http://192.168.10.4:8080 from any device on your LAN. Kiwix is available on port 8081 when installed. Homebox, Grocy and Kopia can all be explicitly shared from the admin dashboard, following native setup. No optional apps are installed automatically.

For stable DNS names, choose a local domain during installation, e.g. AFTERGRID_LAN_DOMAIN=aftergrid.home.arpa, and point the applicable local DNS records to the reserved server IP. Use the exact hostnames shown by the portal for installed modules:

| Name | Port |
|---|---|
| aftergrid.home.arpa | 8080 |
| homebox.aftergrid.home.arpa | 8082 |
| grocy.aftergrid.home.arpa | 8083 |
| kopia.aftergrid.home.arpa | 51515 |
| meshmonitor.aftergrid.home.arpa | 8085 |
| kolibri.aftergrid.home.arpa | 8086, 8087 |
| media.aftergrid.home.arpa | 8096 |
| notes.aftergrid.home.arpa | 8097 |

DNS records are not created automatically. If no domain is supplied, shared application URLs use the private IP directly. Reserve that IP before generating QR labels. A separate DNS name for each application is recommended: cookies are not isolated by port. Without separate DNS names, sign out of the portal before opening applications, especially untrusted content. Use a trusted HTTPS reverse proxy for administrative and backup credentials. HTTP mode is for a trusted private LAN only; never forward ports to the internet.

## Initial access and sharing

- Homebox: sign in to AfterGrid as administrator and choose Set up native account on its card. Create one native account for the shared collection, or verify an existing account. Save its local login email and password. Then return to the card and Share on LAN; registration closes and its native hostname option is set to the chosen stable URL.
- Grocy: choose Set up native account and replace the default admin/admin password, or verify an existing native administrator account. The bounded native API flow verifies the chosen login and refuses success unless the default password is rejected. It never resets an unknown existing password. Then return to the card and Share on LAN.
- Kopia: generated native UI credentials; authenticated administrator can reveal them on the configured portal origin after acknowledging HTTP risk. Share on LAN explicitly to enable the native UI; no default passwords. The portal only hides the link for family users; Kopia itself enforces its own credentials.
- Jellyfin: choose **Set up native account** to create a native administrator (or finish interrupted setup with the existing credentials), then explicitly **Share on LAN** on port 8096. Remote access is disabled by the setup form; local playback still uses native accounts and library permissions.
- Kolibri: choose **Set up native account** to provision the learning facility and administrator, then explicitly **Share on LAN** (ports 8086 and 8087). Guests can read imported content without an account; learners need accounts for progress, and administrators manage content. Self-registration and automatic/learner-requested downloads are disabled.
- DokuWiki (Notes): choose **Set up native account** while the application remains local-only. The portal enables Closed Wiki ACLs, disables registration, reporting and online update checks, and verifies anonymous access is denied. Then explicitly **Share on LAN** on port 8097. Create household accounts and assign permissions in DokuWiki; no shell or SSH forwarding is needed for normal setup.
- MeshMonitor: reveal and save its generated native administrator credentials in AfterGrid, explicitly Share on LAN, then Open application and sign in natively. Use the current password if it was changed. Native authentication remains required; the updated shared-origin first-login test and physical LAN/radio acceptance remain pending. Do not enable anonymous access merely to simplify setup.
- Kiwix and the shared offline map/route viewers do not require separate reader accounts; editing, downloads and administration remain protected.
- Return to local-only recreates the selected Compose project while retaining data. Homebox registration remains closed. Kopia may always be left local-only.

A root operator on an existing development installation can set AFTERGRID_BIND to the assigned private IPv4, AFTERGRID_ORIGIN to its full portal URL, and optionally AFTERGRID_LAN_DOMAIN in /opt/aftergrid/.env, then recreate core and worker with sudo docker compose up -d. Reapply any existing shared module configuration using its Start/Share action if changing the bind/domain. Do not change the address or name after printing labels without preserving the old URL.

Native setup keeps Homebox, Grocy, Jellyfin, Kolibri and DokuWiki loopback-only until the separate Share on LAN action. The AfterGrid administrator form sends credentials only to the fixed bundled application, with no proxy, SSH tunnel or external identity service. Credentials and native session tokens are transient and never enter worker jobs, activity output or portal storage. Native sessions used for verification are logged out on completion where the application is reachable. Use HTTP only on a trusted private LAN and acknowledge its unencrypted transport in the form. Native account setup is disabled in restricted recovery mode. If a change was submitted but verification fails, use Verify existing account with the same details before retrying creation or changing a password.

## Before printing permanent equipment labels

The simplest option is to reserve the server's current IP in the router. Use that address for Homebox and do not change it after printing labels. If you want labels to survive a change of IP, use a stable local DNS name from the start. No additional DNS service is installed by AfterGrid.

1. Reserve the server IP, or configure the chosen home.arpa name using your existing router/DNS. Install AfterGrid with the matching LAN domain for hostname-based labels.
2. Set up Homebox, share it on the LAN, and open the exact Homebox link shown by the portal. Do not print labels from a loopback or temporary URL.
3. Generate one test label using Homebox's native item/label functionality. On a physical phone connected to the LAN, scan it and sign in if prompted. Check the expected item and the actual URL, including hostname and port, before printing the rest.
4. For hostname-based continuity acceptance on a disposable deployment, retain the same item data, change the private IP, update the router DNS record and reconfigure the AfterGrid bind/origin as described above. Reapply the shared Homebox configuration. Scan the **original** label on a phone with fresh DNS resolution and verify the same item opens. Test again after reboot and with WAN disconnected.

Existing IP-based labels do not automatically become hostname-based labels. Preserve the old address if possible or reprint them. The configured Homebox hostname is already passed to its native container; a configuration-level test verifies the same name is retained across a private IP change. Actual printed-label continuity and physical DNS/WAN acceptance are not yet established. No router settings are changed automatically.

## Open AfterGrid from your home screen

You do not need a separate app or an app store. Open the normal AfterGrid LAN address (the address printed by the installer) on your device. Save the portal's main address, not a setup-token link, a native app's temporary URL or an administrator action.

- **Android (Chrome):** Open the browser menu, choose **Add to Home screen**, then **Create shortcut** if offered. Name it AfterGrid and add it. [Chrome instructions](https://support.google.com/chrome/answer/15085120).
- **iPhone/iPad (Safari):** Open the Share menu and choose **Add to Home Screen** if available. Name it AfterGrid. [Apple instructions](https://support.apple.com/guide/iphone/bookmark-a-website-iph42ab2f3a7/ios).
- **Desktop:** Bookmark the portal or use the browser's website-shortcut feature if available. A bookmark is sufficient; no installation is required.

Browser menu labels and available choices vary by version. If a shortcut is unavailable, use an ordinary bookmark. Keep the server address stable as described above. A shortcut opens the running local server; it does not copy your maps, archives, apps or credentials onto the phone. Internet is not required to read already-prepared LAN resources, but the server and local network must remain reachable. Do not port-forward the server to make a shortcut work remotely. Normal login and native application permissions still apply.

### U4 feasibility and acceptance

AfterGrid defaults to a private LAN HTTP origin. A private IP or local DNS name is not equivalent to a browser's own localhost. Standards-based PWA installation and service-worker APIs require a qualifying secure origin; trusted HTTPS is the relevant option for separate LAN clients. See [MDN installability](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable) and [secure contexts](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Secure_Contexts). Browser-created shortcuts can be useful independently of PWA installation.

**Decision:** use ordinary browser shortcuts as the default U4 path. Do not add a proxy, certificate authority, service worker, manifest or new setup step solely to produce an install prompt. Existing optional trusted HTTPS arrangements are unaffected. Revisit enhanced installability only if a concrete need and a simple supported secure-origin path are demonstrated.

| Client | Physical acceptance on actual LAN |
| --- | --- |
| Android Chrome | Pending: create shortcut, close browser, reopen from home screen |
| iOS/iPadOS Safari | Pending: add home-screen shortcut, close Safari, reopen |
| Desktop Chrome/Edge or another supported browser | Pending: save bookmark or shortcut, reopen |

For each client, record browser/OS version and HTTP or trusted HTTPS origin. With WAN disconnected but local network running, open the shortcut and a prepared shared resource; verify login/logout and that guest access cannot invoke admin actions. Temporarily disconnect the client from the LAN and verify the shortcut does not imply the server is reachable; reconnect and reopen. Confirm normal navigation after a server restart. Use a disposable or designated appliance, without changing router settings or unrelated workloads.

This is a documentation and feasibility decision, not physical device acceptance or a claim of an installed PWA. Hosted browser checks and prior phone LAN tests do not prove native home-screen behavior.

## Testing

Hosted CI tests Docker bindings with a disposable private address, not real Wi-Fi clients. Physical LAN, local DNS, QR scans, HTTPS trust and native account changes still require real-host testing.
