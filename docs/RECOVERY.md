# Recovery preparation (development)

The initial installation may be online. Complete offline reinstallation is not yet supported. Keep the exact release, repository copy and recovery password separately from the server.

This workflow prepares core and worker files on a replacement Linux machine using Python 3 and the matching reviewed AfterGrid checkout. It does not install, start or modify Docker, overwrite existing data, or restore applications. Keep the machine offline if desired; no network is used by the tool.

## Prerequisites

- A readable, independently stored native Kopia repository, with its password retained separately.
- A successful core export snapshot and successful worker export snapshot with the recorded full envelope SHA-256. Record both source job IDs, native snapshot IDs, worker envelope digest and AfterGrid release in your recovery records off-server. Older worker snapshots without a digest must be recaptured.
- Restore each exact native snapshot into a separate private directory using native Kopia. The core directory contains core.sqlite3 and job-id; the worker directory contains worker-recovery.json and job-id. Do not restore over an existing installation. If the original portal is available, its isolated verification jobs produce these directories.
- Use an owner-only parent directory on a trusted Linux filesystem. Do not place the restored inputs or prepared output on a public share.

From the matching checkout, run with your actual paths, job IDs and recorded digest:

```sh
python3 recovery_prepare.py \
  --core-dir /secure/recovered/core/data \
  --worker-dir /secure/recovered/worker/data \
  --core-job 101 --worker-job 102 \
  --worker-sha256 YOUR_RECORDED_64_HEX_DIGEST \
  --destination /secure/aftergrid-prepared
```

The destination must not already exist. It will contain core/core.sqlite3, worker-state/jobs.sqlite3, worker-state/secrets/*.json and recovery-metadata.json. Files are mode 0600 and directories 0700; ownership belongs to the account running the tool. Verify expected application selection, matching release and host configuration separately. The core database contains no live sessions, and the worker database contains no queued or running jobs. Recovered secrets are not regenerated.

All prepared data and native restores contain sensitive plaintext. Keep access restricted, and remove unneeded copies after review.

## Not yet automated or accepted

- Apply the prepared files to a new AfterGrid installation or worker volume with appropriate ownership.
- Coordinate core and worker capture points; these exports may be from different times.
- Capture missing core download state, application data, host configuration, exact release and Docker images.
- Reconnect the native repository on a replacement machine, restore all application data, start services and validate login, native authentication, LAN sharing, offline content and data integrity.
- Perform complete recovery while disconnected, including Docker image import and installer acceptance.

Do not use this tool as evidence that the entire server can be rebuilt. It validates and reconstructs only the primary core and worker exports into an isolated staging directory.

## Recovery inventory

Generate and download the administrator recovery inventory after all intended snapshots and verification jobs finish. It lists the exact snapshot IDs, source jobs and worker envelope digest for the preparation command above, plus explicit missing sources. Preserve it off-server together with the repository password and independent repository copy. Do not infer that an uninstalled or missing source is safe to omit without reviewing the original application selection. The report does not pin snapshots or establish a coordinated system capture.

New core exports also contain content-metadata.json. Preparation validates and reconstructs downloads.sqlite3 and reviewed regional records into the private core staging tree. Existing estimated downloads are reset to failed in the copy; new estimates are required. Rebuild place indexes after restoring routing content. Legacy core exports may lack metadata; recovery-metadata.json reports its inclusion. Capture points remain independent.


## Independent updater recovery assets (development)

The independent updater is mandatory but on demand, not an application.
When an independent installation has a valid external updater selection,
the existing asset capture records the private installed launcher, the
exact selected updater image and its retained predecessor (if present).
Those images are included in the same native Docker image archive, but
are not part of the Compose service inventory. Capture holds the updater
selection lock and refuses active or ambiguous update evidence; normal
sealed recovery maintenance is allowed. Older packages without updater
metadata remain readable.

On an empty replacement daemon the existing image import verifies the
expected complete image set and updater labels, then retains the exact
updater images by ID. Canonical replacement staging at /opt/aftergrid
recreates /opt/aftergrid-updates from the verified package without network
access, builds, or starting any updater service. Existing staging is
never overwritten. Interrupted staging requires inspection. Alternate
recovery roots retain the package but do not populate the canonical
host launcher directory. The recovered portal's existing offline
restrictions remain in effect; this does not enable online upgrades on
a recovered appliance or authorize an in-place upgrade from v1.x.
Full package save/load and disconnected replacement acceptance with the
new updater assets is still required.

## Offline installation assets (host command)

During an exclusive administration window, with all installs/updates and external Docker changes paused, run from the installed release (Linux, Python 3.11+, local Docker Engine/Compose). Use an existing private destination parent on encrypted/off-server storage. The destination itself must not exist and must be outside the installed root:

```sh
sudo python3 /opt/aftergrid/recovery_assets.py capture \
  --root /opt/aftergrid --destination /secure/aftergrid-assets
sudo python3 /opt/aftergrid/recovery_assets.py verify /secure/aftergrid-assets
```

The export copies reviewed installed release source, module definitions, and raw .env (never evaluated), and uses native docker image save for the exact locally installed image IDs of the core and currently existing reviewed module containers (running or stopped). It records original references and state, platform, and SHA-256/size for each asset. No image pulls, builds, tag changes, or service restarts occur. Uninstalled apps without containers are not included; review the inventory before relying on it. The release copy is the current on-disk reviewed source, not proof of the Git commit or that a manually modified source matches the built images. The archive can be large; check space in advance. Capture is not a coordinated system snapshot and does not include the Kopia repository or data.

The asset tree contains sensitive plaintext host configuration; private permissions are not encryption. Store securely and keep the data repository/password and recovery inventory separately. Verification checks the file set and checksums against the recorded manifest, not authenticity against a malicious replacement. Image restoration into a disposable Docker daemon and a no-pull Compose recovery launcher are next; do not load into a production daemon without reviewing tag conflicts. The target must already have compatible Linux, Python, Docker Engine and Compose; offline installation of Docker itself is not included.


## Import saved images (replacement host only)

The replacement Linux host must already have local Docker and the matching architecture. The daemon must have no containers or images; the command deliberately refuses nonempty daemons because native Docker load can restore tags. Use the trusted matching recovery utility and verified private asset directory:

```sh
sudo python3 recovery_assets.py import-images /secure/aftergrid-assets --confirm-empty-daemon
sudo python3 recovery_assets.py prepare-overrides /secure/aftergrid-assets \
  --destination /secure/aftergrid-overrides
```

Import verifies the entire asset file set first, loads images natively, checks the exact set of image IDs and adds deterministic recovery-only tags. Overrides reference those tags with pull_policy: never. Future Compose startup must additionally specify --no-build --pull never; this step does not start any service, alter live data, or reconnect Kopia. Failed imports may leave images on the replacement daemon; inspect manually, never automatically prune. The eventual recovery launcher must reconcile worker-managed module actions and digest-pinned references with recovered images. Use only trusted archives; checksums are integrity evidence, not signatures.


## Stage and start the recovered core (development)

After verifying and importing installation assets, use the original native core/worker restore directories, their job IDs and recorded worker envelope digest. Run the trusted matching recovery_install.py on a replacement Linux host as root. Use a new root outside the asset directory, e.g. /opt/aftergrid, and keep all data private:

```sh
sudo python3 recovery_install.py stage \
  --assets /secure/aftergrid-assets \
  --core-dir /secure/recovered/core/data --worker-dir /secure/recovered/worker/data \
  --core-job 101 --worker-job 102 --worker-sha256 YOUR_64_HEX_DIGEST \
  --destination /opt/aftergrid
sudo python3 recovery_install.py start-core \
  --assets /secure/aftergrid-assets --root /opt/aftergrid --confirm-core-only
```

Staging reconstructs validated databases, reviewed secrets and available metadata, assigns core UID/GID 10001, binds private recovered worker state, and preserves original host settings in recovery-original.env. Initial recovered access is loopback-only on port 8080; use a trusted SSH tunnel. LAN configuration must be reviewed before re-enabling it. Core startup refuses existing containers and AfterGrid networks/volumes, checks exact imported IDs, uses --no-build --pull never, waits for health and checks running IDs. No application data is restored or optional services started. Empty content folders and the initial Kiwix library are placeholders only; do not mistake them for original data. Do not start optional modules from the portal before their data and offline image mappings are restored. A failed start can leave containers; inspect rather than retry blindly. This is a development core-only recovery path; native clean-host startup acceptance is pending, as is recovery package coordination and full application restoration.

Core-only recovery now requires captured core and worker images advertising recovery write-guard support (0.8.19 onward). Both services receive AFTERGRID_RECOVERY_CORE_ONLY=1; login/logout remain available, other portal writes and worker POST/queued execution are disabled. The mode is deliberately not normal operation. A separate disposable hosted CI step exercises actual core export, worker export, asset capture, new root, no-build/no-pull startup, original account and household, session exclusion, and recovered worker secrets/sharing. It uses existing locally built exact IDs to avoid deleting unrelated runner images; native Docker archive import is tested separately. This is not a network-disconnected or full application recovery test. CI pending.


## Restore optional application data before core startup

After importing images and staging the replacement root, but BEFORE starting any containers, run the matching recovery utility once for each captured module:

```sh
sudo python3 recovery_data.py --root /opt/aftergrid \
  --assets /secure/aftergrid-assets --repository /secure/kopia-repository \
  --inventory /secure/recovery-inventory.json --module kiwix --confirm-replacement
```

Supported sources are Grocy, Homebox, MeshMonitor, MicroTAK, Kolibri, notes, Kiwix, maps, routing and Jellyfin (both configuration and media). A verified inventory entry and matching captured image are required; MicroTAK remains blocked until its consistent snapshot passes. The downloaded inventory must match staged core/worker job IDs and worker digest. A locally imported Kopia container runs with no network and read-only repository mount, connects read-only using the recovered password, locates the exact native manifest by ID and source, checks completeness and restores into a new private directory on the replacement filesystem. Restored ownership is retained; symlinks and special files are refused. Only known empty placeholders are replaced. A per-module receipt records snapshot IDs and inventory checksum. Re-run only after inspecting any failed partial restoration. Kopia repository connection and optional app startup are separate. This workflow does not claim atomic multi-source capture or application startup acceptance. CI pending.


## Start a restored optional module

After all selected data has been restored and the guarded core started, explicitly start each desired restored module:

```sh
sudo python3 recovery_data.py --root /opt/aftergrid \
  --assets /secure/aftergrid-assets --inventory /secure/recovery-inventory.json \
  --module kiwix --start --confirm-replacement
```

The host command requires a matching unused restoration receipt and exact imported image, verifies the guarded core containers, preserves existing generated credentials, checks reviewed Compose mounts and loopback-only ports, and starts with --no-build --pull never. It checks the running image ID and existing worker readiness probe, then records readiness in the receipt. This is not full native login/content acceptance. The core-only guard remains active; do not disable it manually. Optional worker lifecycle mapping, Kopia repository reconnection, and reviewed recovery completion still need development. A failed start may leave a replacement container; inspect manually. MicroTAK remains blocked rather than silently skipped in the recovery inventory.

## Prepare offline worker lifecycle policy (not activation)

After optional module startup, `recovery_data.py --root /opt/aftergrid --assets /secure/aftergrid-assets --inventory /secure/recovery-inventory.json --prepare-offline-module kiwix --prepare-offline-module maps --confirm-replacement` stages exact per-module image mappings for the selected started modules. It does not change the core-only guard or restart anything. A future explicit completion command will enable AFTERGRID_RECOVERY_OFFLINE=1 only with the reviewed policy. In that mode the worker admits only start/stop/restart/uninstall/share/unshare of mapped modules, checks imported IDs and existing credentials, and adds no-build/no-pull Compose settings. Registry checks, new installs, updates, routing changes and backup jobs are blocked until separately reviewed. Do not enable the environment flag manually. Kopia reconnection and recovery completion remain outstanding. CI pending.


## Guided replacement recovery (0.8.23 development)

The preferred entry point is now recover.py from a trusted matching release. Use an empty replacement Docker daemon, a new installation root, the independently copied quiescent filesystem Kopia repository, verified assets and downloaded recovery inventory. Select only modules with captured images and verified snapshots. Omitted captured modules are explicitly reported; this is not a complete recovery assertion. The original repository password is prompted without echo.

```sh
sudo python3 recover.py restore --root /opt/aftergrid \
  --assets /secure/aftergrid-assets --repository /secure/kopia-repository \
  --inventory /secure/recovery-inventory.json \
  --module kiwix --module maps --confirm-empty-replacement
```

The command imports images, restores the exact core and worker exports directly through native Kopia, stages the replacement, restores selected app data, creates an independent working repository copy (cp -a --reflink=auto; allow enough disk space), configures native Kopia read-only, starts the guarded core and selected modules, and prepares offline mappings. The input repository is never mounted writable. A failed operation can leave imported images or a partial root; inspect receipts and logs before continuing, do not automatically delete or rerun. Use the lower-level tools for diagnosis. The native copy and reconnection require CI acceptance.

After checking original native accounts, content and repository access, explicitly enable restricted lifecycle mode:

```sh
sudo python3 recover.py activate-offline --root /opt/aftergrid \
  --assets /secure/aftergrid-assets --inventory /secure/recovery-inventory.json \
  --confirm-native-checks
```

This verifies the selected started-module receipts and exact image mappings and recreates only the recovered core and worker without builds or pulls. The portal allows authentication, local route requests, native credential retrieval and mapped lifecycle actions; downloads, external catalog, installs, updates and other configuration writes remain blocked. Kopia is initially connected read-only; normal writable backup scheduling, LAN changes, native full application acceptance, and coordinated capture are separate. This is not an air-gap firewall: third-party applications may attempt network access if the host is online. MicroTAK consistent capture remains blocked (SIGTERM exit 143). Do not claim full recovery until disconnected acceptance is completed.

### Guided recovery acceptance gate

A dedicated disposable CI step now runs before broad lifecycle smoke. It creates real managed core, worker and Kiwix snapshots and inventory, quiesces the original installation, executes guided recovery, checks original login/household and byte-identical ZIM plus live reader catalog, reconnects native Kopia, activates restricted offline administration, exercises Kiwix stop/start, and checks that source repository file hashes are unchanged. The test reuses exact local image IDs rather than emptying the runner daemon; native Docker image archive save/load remains a separate gate. Network connectivity is still available to the runner; this is not disconnected acceptance. CI pending.

### Optional writable backup reconnection

After guided restore and native account/content checks, but **before** activation, an administrator can run `sudo python3 recover.py enable-backups --root /opt/aftergrid --assets /secure/aftergrid-assets --inventory /secure/recovery-inventory.json --confirm-working-copy-writes`. This is a separate explicit choice: the original repository remains untouched, while native Kopia connects its independent copy writable. Existing repository policies may resume native maintenance or scheduling on that copy; inspect policies and retention before opting in. The guarded core remains active. After activation, the worker permits reviewed managed snapshot/verification/inventory jobs only for mapped modules and only when the opt-in marker and native writable status agree. Registry downloads and new installations remain blocked. A failed switch restores the previous config where possible; inspect before retrying. The guided fixture now requires a new core snapshot and isolated restore on the working copy and compares original repository hashes. CI pending.


## Portable recovery package

After generating the latest verified recovery inventory and completing all intended snapshots, enter an exclusive maintenance window. Stop all AfterGrid containers (do not uninstall; retained container IDs identify exact images), pause external repository writers, and keep the repository quiescent throughout the operation. The host command refuses running AfterGrid projects and does not stop services itself:

```sh
sudo python3 recover.py pack --root /opt/aftergrid \
  --inventory /secure/recovery-inventory.json \
  --destination /secure/aftergrid-package \
  --module kiwix --module maps --confirm-quiescent
sudo python3 recover.py verify-package --package /secure/aftergrid-package
```

The new private package contains assets/, inventory.json, repository/, and package.json. It captures exact stopped-container image IDs, copies the repository natively (reflink when available), compares deterministic path/size/content digests of original and copy, checks selected exact native manifests in the copy with an offline read-only helper, and records omitted captured modules. It is an independent snapshot set assembled during a maintenance window, NOT a simultaneous/atomic capture, retention pin, or proof of every application restoration. Native reads may be expensive for large repositories; reserve space and time. The host does not stop or restart services. Store on encrypted/off-host media and keep the password separately.

Keep the matching recovery utilities in a separate trusted checkout outside the package. Retain its worker/ directory, including __init__.py, recovery_assets.py and core_update_tools.py: the top-level CLI entry points delegate to those implementations. Do not copy only individual top-level Python files. Running Python tools inside assets/release can create __pycache__ files and change the verified file set; use python3 -B when inspecting supplied Python source. Do not remove manifest checks or ignore unexpected files. If an inspection changes a copy, preserve it for diagnosis and start again from the independently verified archive.

On an empty replacement daemon:

```sh
sudo python3 recover.py restore-package --root /opt/aftergrid \
  --package /secure/aftergrid-package --confirm-empty-replacement
```

This verifies package files and uses the selected snapshot set recorded in package.json. After native account/content checks, use enable-backups and activate-offline with the package's assets/ and inventory.json if desired. Do not modify the package's repository. The working copy is separate. Checksums do not authenticate a maliciously substituted package. Full disconnected acceptance and MicroTAK consistent backup remain outstanding. CI pending.


## Recovery closeout acceptance (0.8.26 development)

The supported package path deliberately preserves independent source snapshots. The pack command pins the exact inventory bytes it validates, checks source and copied repository digests after native manifest inspection, and refuses replacement roots inside the portable package. These are integrity safeguards, not a lock against external writers or proof of simultaneous capture.

| Gate | Evidence required | Current status |
| --- | --- | --- |
| Guided recovery baseline | Real core/worker/Kiwix snapshots, recovered original login and content, exact local images and read-only Kopia reconnect | Passed in Core checks run 45503443558 |
| Writable working copy | Explicit opt-in, native writable status, fresh managed snapshot and isolated restore, unchanged original repository | New fixture; result must be verified |
| Portable package | Successful pack, checksum verification, actual package restore entry point, tamper refusal, unchanged package after activation and fresh backup | New regression and native fixture coverage; result must be verified |
| Coordinated capture | Defined maintenance boundary covering source changes, all selected snapshot jobs and verification, explicit omissions, final inventory and asset capture | Open; existing snapshots remain independent |
| MicroTAK | Native supported consistent capture and certificate/data verification after restoration | Blocked on clean shutdown (exit 143); do not waive consistency |
| Disconnected replacement | Clean same-architecture Linux host with preinstalled Docker/Compose and Python, WAN absent, actual archive import, restore, native login/content, local lifecycle and fresh backup on working copy | Not accepted |
| Target-host acceptance | Disposable Proxmox guest and/or bare Linux with trusted LAN client; confirm host networking, approved LAN access and recovery from separate media | Not accepted |

### Disconnected replacement drill

Use a disposable host with no production mounts or Docker socket access to other hosts. Prepare its compatible OS, Python and Docker/Compose beforehand; packaging the OS or Docker installer is outside the current scope. Keep a second independent copy of the package and original password. Disconnect WAN at the lab network or virtual NIC boundary while preserving a private test LAN if needed; do not merely block browser requests. Record a failed external connectivity probe and successful local access before and after recovery. Use the trusted matching recovery utilities and a completely empty replacement Docker daemon. Verify the package, perform the actual native archive import via restore-package (no image-reuse shortcut), check original accounts and selected native data, optionally enable backups, activate restricted offline administration, exercise a mapped module restart and verify a fresh snapshot on the independent copy. Verify package checksums again. Review loopback/LAN restrictions rather than exposing old addresses or altering production networking. Record exact versions, selected and omitted applications, observed checks, failures and source/package digests without recording credentials.

Do not mark complete recovery or all-application consistency as passed based on a no-pull Compose run, separate archive fixture, checksum-only verification, or a subset of restored modules. Keep MicroTAK excluded from a supported recovery claim until its separate acceptance gate passes.


## Fresh capture coordinator (development)

Use this before creating a portable package, instead of manually submitting each snapshot and verification. Start an exclusive maintenance window: finish all downloads and worker jobs, stop external writers, pause native scheduled snapshots/maintenance that could modify the repository, and prevent other administrators or clients from changing source data. Keep Kopia, the core and worker available. Selected applications must already be installed. Existing managed application jobs handle their own clean stop and prior-state restart.

```sh
python3 recover.py capture-inventory --url http://127.0.0.1:8080 \
  --destination /secure/recovery-inventory.json \
  --module kiwix --module maps --confirm-maintenance
```

Use a new inventory filename under an existing private directory. Select modules explicitly, or use `--core-only` with no modules. The administrator password is prompted, never passed in arguments. The client accepts loopback HTTP (including an SSH tunnel) or certificate-validated HTTPS, does not use proxies or follow redirects, and accepts `--origin` for the exact configured portal origin if different from the tunnel URL. A LAN-bound HTTP-only portal may require a tunnel or trusted HTTPS setup; this is not a new remote management interface.

The coordinator runs each selected source's existing native snapshot/verification pair, including both Jellyfin sources, then core and worker exports and a fresh inventory. It binds the final inventory to the exact successful job IDs from this run, refuses observed unrelated worker jobs and rejects MicroTAK before submitting anything. It does not cancel jobs, retry failed operations, overwrite an old inventory or publish a stale inventory. Session expiry, interruption or timeout requires inspecting the existing jobs before retrying. It is not a global write lock: native app writes, external Docker changes and external repository writers are not automatically prevented. Snapshots remain independent, not simultaneous.

Keep the exclusive maintenance window active after this command, then stop source services without uninstalling them and run the existing `pack` command with the **same** module selection and new inventory. Stop/restart remains explicitly operator-controlled so a failure does not automatically restart or delete services. Inspect omitted captured modules before relying on the package. The guarded capture and sealed handoff below provide portal admission protection; native application quiescence and host shutdown remain operator responsibilities. The guided disposable fixture now uses this coordinator; CI pending.


## Guarded capture and sealed package handoff (development)

The fresh capture command now enters persistent portal maintenance before submitting any backup job. Existing queued/running worker jobs, active downloads, regional operations, and place-index builds must finish first. The normal single-process portal serializes write admission: only the authenticated capture session can submit reviewed backup requests during capture; other application/configuration writes are refused. Once the final fresh inventory is sealed, all backup submissions are refused too. Login/logout and read-only requests remain available. The marker persists across source portal restarts and is deliberately not copied into recovered core data.

After a successful capture, stop source containers through the host's reviewed Compose/Docker administration path (do not uninstall). The portal lifecycle actions are blocked while sealed. Keep native app clients, external writers and native scheduled repository changes quiescent throughout. Create the package with the same selected modules and require the seal:

```sh
sudo python3 recover.py pack --root /opt/aftergrid \
  --inventory /secure/recovery-inventory.json --destination /secure/aftergrid-package \
  --module kiwix --module maps --confirm-quiescent --require-sealed
```

The package command checks the canonical inventory digest, final manifest job ID, selected modules, and unchanged seal before publishing. An existing unsealed or mismatched marker refuses packaging even without the flag. Legacy manually prepared inventories may still be packaged without a marker when explicitly confirming quiescence; they do not have guarded capture evidence.

After inspecting the package and source state, restart the original services using the existing host administration workflow, then explicitly release maintenance:

```sh
python3 recover.py release-maintenance --url http://127.0.0.1:8080 --confirm-release
```

The release requires authenticated administrator confirmation and idle worker/content operations. If capture fails or the client disconnects, maintenance intentionally remains active; inspect the existing jobs and source state before release and retry. Do not delete the marker as normal recovery practice. A malformed marker requires host inspection. This is portal admission protection, not a global system-wide write lock, native application freeze, or atomic capture. It does not automatically stop/restart services, manage other Docker projects, or change native Kopia policy. Native fixture and regression tests are pending CI verification.


## MicroTAK 0.18.1 recovery disposition

MicroTAK remains usable as an optional application but is excluded from supported data recovery. Review of the pinned upstream [daemon](https://github.com/microtak/microtak-server/blob/v0.18.1/src/main.rs), [event log](https://github.com/microtak/microtak-server/blob/v0.18.1/src/eventlog.rs), and [native backup](https://github.com/microtak/microtak-server/blob/v0.18.1/src/backup.rs) explains the observed exit 143: the daemon awaits its server loop without a graceful signal handler. Its append-only event log syncs completed records, but an interruption during a write can leave a malformed record that replay rejects. Its native incremental mirror does not establish a simultaneous, independently validated capture of every persisted file. Neither an exit-code exception nor a CA certificate presence check is sufficient.

The supported guided capture, package and data restore paths refuse MicroTAK selection even if a historical inventory reports a verified snapshot. A captured MicroTAK container image may remain in the installation archive, but the package explicitly lists the module as omitted and records the blocker. When packing a host with that captured module, explicitly add `--acknowledge-blocked` to the pack command; it acknowledges missing coverage, not acceptance. Do not treat the archive or the Kopia repository as a supported MicroTAK data recovery path. Preserve its sensitive state separately under a reviewed native procedure; no new backup schedule is enabled. Normal installation/lifecycle is unchanged. The existing diagnostic snapshot continues to require clean exit, and the inventory reports the blocked reason.

Reopen support only after a reviewed upstream version or supported native quiescence/export path is available and a disposable native fixture restores original CA, enrolled identities, mission/event state and uploaded content, validates client authentication and rejects interrupted/corrupt captures. Do not bypass certificate verification or modify upstream exit codes. The rest of the recovery milestone can proceed with an explicitly restricted module set; full all-application recovery remains unaccepted.

## Single-command source package creation and restart

Run on the original installation host, with external writers and native scheduled
repository maintenance paused and the repository password retained separately.
Use the local portal via loopback or a trusted HTTPS endpoint associated with
this installation. Explicitly select recovery modules or use `--core-only`.

```sh
sudo python3 recover.py create-package --root /opt/aftergrid \
  --url http://127.0.0.1:8080 --destination /secure/aftergrid-package \
  --module kiwix --module maps --confirm-maintenance-downtime
```

If MicroTAK is installed, add `--acknowledge-blocked` to acknowledge that its
data is excluded. The command creates fresh verified snapshots, seals the
inventory, records exact original container identities and running states,
stops reviewed source containers, verifies the package, and restarts only
previously running containers by ID. It does not uninstall, recreate, pull or
touch unrelated Compose projects. All reviewed source services may experience
downtime even when not selected for recovery. The local source root must match
the container bind mounts. The new package must be outside the source root.

Maintenance remains sealed after restart. Inspect native service readiness
and package verification, then use `release-maintenance`. If the process is
interrupted and a private `recovery-source-restart.json` remains, inspect it
and the host state and run `sudo python3 recover.py resume-source --root
/opt/aftergrid --confirm-resume`. This refuses replaced or missing containers
and leaves the journal on failure. On ordinary packaging failure the same
restart path attempts to restore the original running set; a partial package
or seal requires inspection. Do not manually delete the journal or release
maintenance before checking source state. Native writes and external Docker
changes are still outside the portal lock. This is not a simultaneous snapshot.

The lower-level `capture-inventory`, `pack-and-resume`, `pack` and
`verify-package` commands remain available. The combined path is exercised
by the native guided CI fixture. A separate hosted CI step prepares an empty
nested Docker daemon with its outer network set to none, mounts the private
fixture read-only, imports the real archive, restores core/worker/Kiwix,
checks original login and reader data, opts into a writable Kopia working
copy, verifies a new snapshot, and checks the package again. The fixture
contains disposable credentials and is deleted on the runner, never uploaded.
The disconnected gate **passed** on commit `d5d2572` in [Core checks run 45513492158](https://github.com/ramseys1990/AfterGrid/actions/runs/45513492158), as did the guided native recovery, recovered-core startup, Docker archive fixture and regression steps. The overall workflow's final lifecycle smoke was still running when this evidence was recorded. This is representative core/worker/Kopia/Kiwix acceptance, not every optional application or physical LAN/Proxmox behavior.

### Recovery acceptance disposition

- Automated representative recovery acceptance: passed. Native source capture, seal, package, original container restart, actual image archive import on an empty network-isolated replacement daemon, original login and household, Kiwix bytes and reader, native read-only repository reconnect, restricted offline activation, writable working-copy backup and unchanged package all passed in run 45513492158.
- Earlier full maintenance workflow: passed in [run 45509589268](https://github.com/ramseys1990/AfterGrid/actions/runs/45509589268). The intermediate failing test run 45512499540 was a missing Docker inventory fixture mock, corrected in 9c83dd1; later regression steps passed.
- Remaining acceptance: final full lifecycle result on the tested commit, broader application-specific native restore drills, and a physical clean installation/replacement on the intended Proxmox or bare Linux host with LAN clients and offline prerequisites.
- Explicitly excluded: MicroTAK data recovery. No claim of all-application or simultaneous atomic recovery, no release of maintenance without native readiness inspection, and no claim of production deployment.
- Next engineering milestone after recovery closeout: native Kopia scheduling and retention, preserving reviewed consistency boundaries and the original portable recovery package.

### Explicit recovery point protection

Kopia v0.23.1 supports `snapshot create --pin aftergrid-recovery`. AfterGrid
offers this as an explicitly confirmed protected capture of a reviewed source
(normal mode only), with native creation output and exact-ID readback checks.
The snapshot is not automatically verified; use the existing verification
action and generate a fresh recovery inventory. The inventory reports the
native pin independently from verification. Routine schedules are not pinned.

Do not add or remove a pin on an existing recorded manifest without reconciling
all dependent inventory and verification evidence. Kopia's pinned version
rewrites the manifest on such an update, potentially replacing its ID.
AfterGrid does not expose post-capture pin edits or automatic unpinning.
Protected snapshots consume storage and remain until deliberately managed
in Kopia. Always retain an independent portable package; a native pin is not
an off-server backup. Source-specific retention writes require a fresh verified protected capture and native policy readback; native acceptance is pending. Full representative
recovery CI run 45513492158 passed, including the final general lifecycle smoke.

### Guarded source retention

The administrator can read effective policy and queue changes to the six native
retention counts of one reviewed source only. Keep at least three latest
snapshots; each tier is bounded to 3650. The worker refuses stale settings,
native automatic raw schedules or enabled ignore-identical settings, unverified
or unpinned latest managed snapshots, and recovery-mode changes. It checks the
native pin before and after the policy write and verifies effective retention
and scheduling readback. It never calls expiration, deletes snapshots, changes
global policy or edits existing pins. Subsequent Kopia maintenance/captures can
expire unpinned snapshots, including older recovery inventories; preserve
independent packages. A failed or uncertain policy write requires inspection,
not automatic rollback or retry. Native UI/CLI changes by outside administrators
are outside AfterGrid's admission guarantees.

### Backup health overview

The administrator backup health view reads native repository connectivity,
durable worker job history and managed schedule state. Latest successful
captures, latest attempted operations, verification of the exact latest
capture and latest recorded protected capture are distinct. Submitted times
are job creation times, not completion times. The last generated recovery
inventory supplies historical presence and pin observations only when exact
snapshot and job identities match. A newer capture is not marked present
from older evidence. Refresh does not run a full native read or restore;
generate a new inventory for current manifest presence checks and run
verification separately. Due schedules may be deferred; no notification
delivery or full recovery readiness is implied. Optional sources without
snapshots are not necessarily installed. MicroTAK remains excluded.


## 1.0 clean-target rehearsal

Use the trusted recovery tools from the same release as the source. Use a separate Proxmox guest with an empty Docker daemon and no production mounts. Install compatible Linux, Python 3, Docker Engine and Compose before disconnecting WAN. Keep the target on a private test LAN with its own address. Preserve the existing recovery guest and the source installation.

### Capture and protect the package

1. In **System → Backup health**, check that Kopia is connected. Review the latest successful snapshot, matching verification, and inventory observations for core, worker, and each intended recovery source. Start with Kiwix and its content. List other apps and data as omissions unless they have verified snapshots and are selected for the package. MicroTAK recovery remains excluded.
2. Use the [single-command capture above](#single-command-source-package-creation-and-restart) during a maintenance window. Supply the actual trusted source portal URL and use `--module kiwix` for the representative drill. Capture needs the administrator login and repository password at its prompts. Packing briefly stops the reviewed source services, including running apps outside the selected restore set.
3. Verify the package with `recover.py verify-package`. Confirm the original portal and apps are ready, then release source maintenance. Keep an encrypted copy off the source and store the repository password separately. Leave the source online during the replacement test.

### Restore and collect evidence

1. Confirm an external connectivity probe fails on the replacement while a LAN client can reach it. Run `recover.py restore-package` with the verified package, a new installation root, and `--confirm-empty-replacement`. Use the gated local access described above to check the recovered administrator account, selected data, and the Kiwix article. Review the replacement bind and origin before allowing private LAN access.
2. If testing continued backups, use `enable-backups` on the independent Kopia working copy before `activate-offline`. Verify a fresh core snapshot and isolated restore, then reverify the original package. Confirm a desktop and phone on the test LAN can open the recovered portal and Kiwix while the target WAN remains unavailable.
3. Record the release, guest OS, package checksum, selected and omitted sources, reachability probes, actual restore and backup results, and any deviations. Keep credentials and private package contents out of release evidence.

### Evidence carried forward

[Core checks 46208397492](https://github.com/ramseys1990/AfterGrid/actions/runs/46208397492) passed guided native recovery and the lifecycle smoke on the closeout PR. Its disconnected step was skipped. [Core checks 45513492158](https://github.com/ramseys1990/AfterGrid/actions/runs/45513492158) passed the older representative disconnected archive import and the full workflow. The Phase 3 CT116 restore and Phase 4 phone and desktop offline LAN checks remain valid for their recorded scopes. The live rehearsal below supplies the fresh CT115 package and clean Proxmox evidence. Bare-metal verification was subsequently confirmed by the operator, as recorded below.

The [Phase 4 closeout main-branch run 46210204496](https://github.com/ramseys1990/AfterGrid/actions/runs/46210204496) also passed the disconnected replacement archive step. This run used the deployed closeout runtime with subsequent documentation changes. The tested source package was generated from disposable fixtures. The live rehearsal below records the fresh CT115 capture and replacement restore.


### Live clean Proxmox rehearsal — 2026-11-28

- CT115 ran Phase 4 closeout `df8be575d4fdeedd508c48dfdcb86f062a8b634b`. Kopia was connected. Source jobs 102–108 captured and verified Kiwix content, core and worker and generated the sealed inventory. [PR #38](https://github.com/ramseys1990/AfterGrid/pull/38) fixed preflight for retained stopped and isolated candidate smoke fixtures. The rehearsal used a checksum-verified copy of that host utility outside the installed tree.
- The package verified, all ten original containers resumed, core and worker were healthy, Kiwix responded, and source maintenance was released before restoring the target. Package manifest SHA-256 was `dddb06f1073dc5e2e17357189c93e49867f43b1dc35da59c8b78b1d926ecc219`. Transfer was private between guests on the Proxmox host.
- An empty Ubuntu 24.04 guest with 2 cores, 1 GiB RAM and a 40 GiB thin disk imported the package. Docker and Compose were provisioned before limiting guest and forwarded egress to the private IPv4 LAN. Public-IP HTTPS failed before and after recovery. The target restored core, worker, Kopia and Kiwix from exact local images. Both Kiwix archives matched source SHA-256 values.
- Original administrator login, writable independent Kopia copy, restricted offline activation, a new core snapshot and isolated verification (target jobs 107 and 108), and Kiwix stop/start (109 and 110) passed. A desktop LAN browser opened the recovered portal and rendered the recovered Medicine LibreTexts article. The original package copy reverified with the same manifest checksum after the new backup.
- Omitted captured modules were Grocy, Homebox, Kolibri, Jellyfin, MeshMonitor and Notes. MicroTAK was outside the selected scope. The operator confirmed that the recovered AfterGrid portal and Kiwix worked on a physical phone over the LAN. The operator also confirmed WAN isolation across a reboot and successful bare-metal recovery. Hardware details, commands, and logs were not supplied for those operator checks.
