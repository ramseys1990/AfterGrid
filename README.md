<p align="center">
  <img src="docs/assets/aftergrid-banner.svg" alt="AfterGrid — Life beyond the grid." width="960">
</p>

<p align="center">
  <strong>Your essential information, tools and plans. On your network. Ready before the internet goes down.</strong>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-9ECB85" alt="MIT license"></a>
  <a href="https://github.com/ramseys1990/AfterGrid/releases/latest"><img src="https://img.shields.io/github/v/release/ramseys1990/AfterGrid" alt="Latest published release"></a>
  <a href="https://github.com/ramseys1990/AfterGrid/actions/workflows/ci.yml"><img src="https://github.com/ramseys1990/AfterGrid/actions/workflows/ci.yml/badge.svg?branch=main" alt="Core checks"></a>
  <a href="https://github.com/ramseys1990/AfterGrid/actions/workflows/production-ui.yml"><img src="https://github.com/ramseys1990/AfterGrid/actions/workflows/production-ui.yml/badge.svg?branch=main" alt="Production UI checks"></a>
</p>

<p align="center">
  <a href="#quick-start">Get started</a> ·
  <a href="#features">Features</a> ·
  <a href="#screenshots--themes">Screenshots</a> ·
  <a href="#roadmap">Roadmap</a> ·
  <a href="#documentation">Documentation</a>
</p>

## What is AfterGrid?

AfterGrid is a free, open-source, self-hosted preparedness platform for families, homesteads and small communities. It brings offline reference libraries, maps, communications planning, household supplies, education and other essential resources together in one local web portal.

Prepare while you have internet access, then use your downloaded resources from a phone, tablet or computer on your local network when connectivity is unreliable or unavailable. AfterGrid runs on your own Linux server, not in the cloud.

**Start small. Add only what you need.** AfterGrid installs the core portal first and lets you choose optional applications through the browser. It builds on established open-source tools rather than reinventing them.

> **Releases:** See the [latest published stable release](https://github.com/ramseys1990/AfterGrid/releases/latest), [changelog](CHANGELOG.md), and [roadmap and acceptance records](docs/ROADMAP.md). The source version on `main` is recorded in [`core/VERSION`](core/VERSION) and may be ahead of the published release. Test your actual hardware, downloaded resources and recovery plan before depending on the appliance.

## Screenshots & themes

### Overwatch — the default experience

<p align="center">
  <img src="docs/screenshots/desktop-overwatch-dark.png" alt="AfterGrid desktop household overview in Overwatch dark, with navigation and six resource categories" width="960">
</p>

One portal, two experiences: a household launcher for everyday resources, and an authenticated administration workspace for applications, downloads, updates and recovery.

### Built-in themes

Choose from four built-in designs. Each supports light, dark and system-following appearance modes. The portal also supports validated local custom theme imports; native applications retain their own appearance settings.

| Outpost — outdoors-inspired | Essential — clean and minimal |
| :---: | :---: |
| ![Outpost light desktop](docs/screenshots/desktop-outpost-light.png) | ![Essential light desktop](docs/screenshots/desktop-essential-light.png) |
| **Fortress — industrial and rugged** | **Overwatch — operations center** |
| ![Fortress dark desktop](docs/screenshots/desktop-fortress-dark.png) | ![Overwatch dark desktop](docs/screenshots/desktop-overwatch-dark.png) |

### Built for mobile, too

<table>
  <tr>
    <td align="center" width="33%"><strong>Household overview</strong><br><img src="docs/screenshots/mobile-overwatch-dark.png" alt="Mobile household dashboard with bottom navigation" width="245"></td>
    <td align="center" width="33%"><strong>Browser setup</strong><br><img src="docs/screenshots/mobile-core-only-selection.png" alt="Mobile optional application selection step" width="245"></td>
    <td align="center" width="33%"><strong>Backup management</strong><br><img src="docs/screenshots/mobile-backup-health.png" alt="Mobile administrator backup health screen" width="245"></td>
  </tr>
</table>

*Real Chromium screenshots from the [successful production UI checks on main](https://github.com/ramseys1990/AfterGrid/actions/runs/46182514999), commit `083a817`. These show a disposable development environment with an empty/core-only or limited fixture, not populated live household data or proof of physical offline operation. Images are stored in the repository so they do not depend on expiring CI artifacts.*

## Quick start

### 1. Prepare a Linux machine

| Requirement | Guidance |
| --- | --- |
| Host | Supported Debian or Ubuntu Linux; a suitable Proxmox VM/LXC guest or bare-metal Linux |
| Access | A user with sudo/root access, a terminal for initial bootstrap, and a browser on your trusted LAN |
| Network | Internet access for the initial installer, images and any resources you choose to download |
| Storage | Enough free space for selected apps, datasets, local media and backups |
| Docker | Docker Engine and Compose; the installer can install them on supported clean hosts |

Proxmox users should run the installer **inside a dedicated Linux guest**, not on the Proxmox hypervisor. Guest Docker compatibility matters. A selected small-dataset recovered deployment has been tested with 2 CPU cores and 1 GiB RAM; that is not a minimum or sizing recommendation for all apps. Maps, routing graph builds, media and large datasets can require substantially more resources. Bare-metal acceptance is deferred. See [system sizing and acceptance](docs/SYSTEM_REQUIREMENTS.md).

### 2. Run the installer

On the Linux machine, with `curl` available:

```sh
curl -fsSL https://raw.githubusercontent.com/ramseys1990/AfterGrid/main/install.sh -o /tmp/aftergrid-install.sh && sudo bash /tmp/aftergrid-install.sh
```

This installs the **core only**, builds the current development source locally, and prints the portal address and one-time setup token. Existing Docker installations are not replaced. As with any script run as root, review the [installer source](install.sh) before executing it. The command tracks the moving development branch, not a pinned stable release. [AfterGrid v2.0.0](https://github.com/ramseys1990/AfterGrid/releases/tag/v2.0.0) establishes a fresh-install baseline, not an in-place update for v1.x. For the published version, pin both the installer and the source ref:

```sh
curl -fsSL https://raw.githubusercontent.com/ramseys1990/AfterGrid/v2.0.0/install.sh -o /tmp/aftergrid-install.sh && sudo env AFTERGRID_REF=v2.0.0 bash /tmp/aftergrid-install.sh
```

 Use a separate test installation and keep existing data and recovery packages intact. See [update compatibility and recovery](docs/UPDATES.md).

Optional read-only preflight, if you have downloaded the script:

```sh
sudo bash /tmp/aftergrid-install.sh --check
```

### 3. Finish setup in the browser

1. Open the LAN URL printed by the installer on a device connected to the same trusted network.
2. Enter the one-time setup token and create your local administrator account.
3. Choose the optional applications you want, or select **Core only** to skip them.
4. Review the selection and follow the installation progress.
5. Complete any required native account setup, explicitly share private apps on the LAN where appropriate, and download or import your desired content.

No mandatory cloud account, identity provider, custom DNS or separate login service is required. Some optional applications have their own native accounts and permissions.

**Before going offline:** download the resources you need, test them on your actual devices, and create a verified recovery package. Save the server address and native credentials securely. Keep the server and local network powered.

## Features

### Core platform

| Capability | What it provides |
| --- | --- |
| Local web portal | Responsive household and administrator experiences, desktop sidebar and mobile bottom tabs |
| Personal dashboard | Arrange or hide resource cards in your browser, with accessible controls and reset |
| Activity and help | Recent administrator job and content results, local read status, and searchable bundled offline help |
| Application management | Optional app catalog, install/start/stop/restart/remove operations and persistent job progress |
| Local access | Shared read-only LAN resources with authenticated administration and native app security |
| Household organization | Household directory, ownership and storage locations, administrator inventory views |
| Preparedness planning | PACE (Primary, Alternate, Contingency, Emergency) communications plans and manually recorded device readiness |
| Appearance | Four bundled themes, light/dark/system modes and validated local custom theme imports |
| Backup and recovery | Kopia integration, reviewed application snapshots, isolated verification, recovery inventory and portable recovery tooling |
| Updates | Versioned core releases, automatic local status and logs; v2 candidate uses an on-demand independent system updater. Application updates use the shared Compose path with a backup choice. |

AfterGrid reports observed application state and recorded verification rather than inventing readiness, radio connectivity or inventory metrics. Installing an app does not automatically install its content or guarantee its offline operation.

### Optional applications

Install only the tools useful to your household. These are existing module definitions in the development repository, not a claim that all hardware, data, and recovery combinations have completed acceptance.

| Category | Application | What it does |
| --- | --- | --- |
| Knowledge | [Kiwix](modules/kiwix/README.md) | Browse downloaded Wikipedia, reference books, guides and other ZIM archives offline; import trusted local ZIM files from the Library. |
| Navigation | [Offline maps](modules/maps/README.md) | Choose regions for maps, routing or both; review storage and view downloaded maps locally. |
| Navigation | [Valhalla routing](modules/routing/README.md) | Build local road graphs, plan driving/walking/cycling routes, use saved waypoints and export GPX/KML. |
| Communications | [MeshMonitor](modules/meshmonitor/README.md) | Local interface for compatible Meshtastic and MeshCore devices; hardware connection and physical radio acceptance remain separate. |
| Remote access | [Tailscale](docs/TAILSCALE.md) | Optional Marketplace module for access to the LAN portal over an enrolled tailnet; internet and explicit route approval required. |
| Equipment | [Homebox](modules/homebox/README.md) | Track durable equipment, locations, maintenance and QR inventory labels. |
| Supplies & recipes | [Grocy](modules/grocy/README.md) | Manage food, water, consumables, expiration dates and recipes. |
| Education | [Kolibri](modules/kolibri/README.md) | Import educational content and use native lessons and learner progress on the LAN. |
| Media | [Jellyfin](modules/media/README.md) | Organize and play your own local instructional videos, audio and household media. |
| Notes & documents | [DokuWiki](modules/notes/README.md) | Maintain household procedures, checklists, notes and attachments with native access controls. |
| Backup | [Kopia](modules/kopia/README.md) | Encrypted snapshots, supported scheduling and retention, and restore workflows. |

The repository also contains an experimental [TAK integration](modules/tak/README.md). It is not part of the recommended baseline: physical client interoperability and consistent native data recovery are not established. No optional application is installed by default.

## Designed for life offline

AfterGrid follows a simple principle: **prepare online, operate locally.**

| While online | When disconnected |
| --- | --- |
| Install the core and selected modules | Access running, configured local tools from the LAN |
| Download reference archives, lessons and maps | Read previously downloaded content and use prepared local maps |
| Build regional routing and place-search data | Plan routes using the available local graph and indexes |
| Import media, documents and household plans | Read local files and use supported native applications |
| Capture reviewed images and verified data backups | Restore supported captured resources using the documented offline recovery process |

Offline does not mean independent of electricity, functioning hardware, your LAN, or prior preparation. Route data can be stale; emergency communications depend on compatible hardware, power and coverage. Not all upstream apps, formats or features have the same offline behavior.

### Privacy and security

- Local administrator login; no mandatory SSO or external identity provider.
- Shared resources on your trusted LAN; private data and administrative actions retain authentication.
- Optional modules use independent Compose projects, persistent storage and reviewed lifecycle actions.
- No default public exposure, cloud-account requirement or telemetry from the core.

Open AfterGrid’s normal LAN address from a browser bookmark or home-screen shortcut; no separate app is required. Physical shortcut acceptance remains open. A shortcut does not make the server accessible away from its network. The default LAN HTTP connection is unencrypted. Do not port-forward AfterGrid or native applications directly to the public internet. Use a trusted network and suitable secure access arrangements. For durable QR labels, plan a stable local address or hostname. See [LAN access and stable URLs](docs/LAN_ACCESS.md).

### Backup and recovery

A running server is not a backup. AfterGrid uses native Kopia snapshots, application-consistent capture or database export where supported, separate restore verification and recovery inventory. The portable package workflow preserves reviewed release assets, exact local Docker images and selected verified snapshots for replacement recovery.

Representative disconnected empty-daemon recovery and selected-module live guest recovery have passed. Coverage varies by module; a captured snapshot is not proof of a working restore. Keep an independent copy off the server, protect recovery secrets, and rehearse the documented process. See [backups](docs/BACKUPS.md) and [recovery](docs/RECOVERY.md).

## Roadmap

AfterGrid continues to improve its stable appliance releases and community ecosystem. The [roadmap](docs/ROADMAP.md) is the source for current implementation, acceptance and deferred work.

See the [release history](https://github.com/ramseys1990/AfterGrid/releases) for published versions and the [master roadmap](docs/ROADMAP.md) for current milestone status, including Marketplace and physical acceptance.

### Planned features

- **Marketplace expansion** — continue expanding the curated themes, content packs and reviewed modules available through the portal; see the roadmap for current coverage and validation.
- **Further usability acceptance** — validate native home-screen shortcuts on physical LAN devices and remaining upstream appearance behavior. Dashboard customization, Activity and offline help are already implemented on `main`; see the roadmap for release and acceptance status.
- **Opt-in per-app automatic updates** — available since v1.2.0 for supported running applications, disabled by default, with weekly scheduling, an explicit backup choice and failure pausing. See the [acceptance records](docs/ROADMAP.md).
- **Additional offline tools** — candidate file sharing, weather/power integrations, translation, local AI and further communications options.

See the [full roadmap](docs/ROADMAP.md), [UI overhaul](docs/UI_OVERHAUL.md) and [marketplace plan](docs/MARKETPLACE.md) for tracked scope and acceptance. Local AI and optional marketplace resources are not requirements to operate the core.

## How it works

AfterGrid is a lightweight portal and constrained worker over standard Docker Compose applications. The core handles local setup, shared navigation, authenticated administration and stored job status. The worker runs reviewed native application operations. Each optional application has its own Compose project and persistent data; core-only updates are designed to leave independent applications running. Kopia handles backup storage and native snapshot operations.

See [architecture](docs/ARCHITECTURE.md) for the design and [updates](docs/UPDATES.md) for the exact-release safeguards. No new third-party orchestrator or mandatory identity service is needed.

## Documentation

| Guide | Purpose |
| --- | --- |
| [System requirements](docs/SYSTEM_REQUIREMENTS.md) | Tested configurations, sizing limits and deferred hardware acceptance |
| [LAN access](docs/LAN_ACCESS.md) | Network sharing, native accounts, stable QR URLs and HTTP risks |
| [Households](docs/HOUSEHOLDS.md) | Ownership, storage and inventory organization |
| [Application modules](modules/) | Individual app setup and limitations |
| [Native appearance](docs/NATIVE_APPEARANCE.md) | Supported upstream theme preferences and verified limitations |
| [Backups](docs/BACKUPS.md) · [Recovery](docs/RECOVERY.md) | Backup coverage, verification, portable packages and replacement recovery |
| [Updates](docs/UPDATES.md) · [Maintenance](docs/APPLIANCE_MAINTENANCE.md) | Reviewed updates and appliance maintenance |
| [Architecture](docs/ARCHITECTURE.md) · [Development rules](AGENTS.md) | How the project is built and maintained |
| [Roadmap](docs/ROADMAP.md) · [Changelog](CHANGELOG.md) | Milestones, evidence and development history |

If installation fails after publishing the initial installation directory, keep the existing data and setup token. The documented `sudo bash /opt/aftergrid/install.sh --resume` path applies only to an unfinished initial installation. Do not delete the installation directory or repeat a fresh install over existing data.

## Contributing

AfterGrid is being developed in the open. Bug reports, practical feedback from real-world installations, documentation improvements, accessibility testing and focused contributions are welcome.

- [Report a bug or suggest a feature](https://github.com/ramseys1990/AfterGrid/issues)
- [Browse pull requests](https://github.com/ramseys1990/AfterGrid/pulls)
- Read [AGENTS.md](AGENTS.md) before proposing code changes.

When reporting installation or offline issues, include the revision, OS/guest type, selected modules, expected behavior and actual result. Remove passwords, tokens, private addresses, household data and other sensitive details from logs and screenshots.

## License

AfterGrid is released under the [MIT License](LICENSE). Optional applications, maps, media, educational resources and other content retain their own upstream licenses and usage terms.

---

<p align="center"><strong>AfterGrid</strong> · Life beyond the grid.</p>
