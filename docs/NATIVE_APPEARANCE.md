# Native application appearance (U5)

AfterGrid themes style the portal and its own tools. Optional applications retain their upstream interfaces, authentication, licenses and update mechanisms. A household can choose a similar appearance in each native application without installing another service.

## Recommended approach

Use native appearance preferences where they exist. Make changes manually in the application's own UI after normal native sign-in; do not change accounts, network settings, QR origins, map sources, data or permissions just to match a theme. Prefer native built-in themes over custom CSS or new templates. Keep the original selection so it can be restored. Per-user settings may not apply to other family members or clients. A portal theme change does not automatically change native applications.

For light/dark matching, choose the native light, dark or system-following option if offered. For Overwatch, start with a dark native theme; for Essential, start with a light or system theme. These are visual suggestions, not exact palette mappings. Outpost and Fortress can likewise use the nearest available native appearance. Prioritize readable contrast, keyboard focus and touch controls over exact brand colors.

## Initial inventory

Versions below are the initial image references read from the repository's module Compose definitions, not a claim about installed versions after an update. The cited upstream documents may describe a later release. Confirm the exact installed version and available settings before changing anything.

| Module / baseline image | Supported upstream mechanism or research finding | Proposed disposition |
| --- | --- | --- |
| Homebox 0.27.1 | Native theme preferences; upstream release history reports theme support and fixes. [Releases](https://github.com/sysadminsmedia/homebox/releases). | First manual candidate: choose an existing appearance in native profile settings if present. Verify the exact pinned version, persistence and scope. No CSS injection or QR URL changes. |
| Grocy v4.7.1-ls352 | Upstream user settings support night mode; [upstream config](https://github.com/grocy/grocy/blob/v4.7.1/config-dist.php). Upstream also documents custom CSS/JS files. | Use native night-mode preference only. Do not install custom HTML/JS or change feature flags for theming. |
| MeshMonitor 4.18.0 | [Native settings](https://meshmonitor.org/features/settings.html) and [theme gallery](https://meshmonitor.org/THEME_GALLERY.html) describe built-in themes. | Choose an existing native theme after sign-in. Keep existing map tileset/source choices; verify whether a theme change indirectly changes tileset or affects other clients. Do not add external tile sources or custom theme imports as part of this work. |
| Jellyfin 12.4 | [Native branding settings](https://jellyfin.org/docs/general/clients/css-customization/) support custom CSS on supported web clients; native display options may vary by client. | Prefer existing client display/theme settings if present. Leave server-wide CSS, remote assets, custom links and logo changes disabled. Preserve [upstream branding rules](https://jellyfin.org/docs/general/contributing/branding/). |
| DokuWiki 2026-07-14c | Native [title](https://www.dokuwiki.org/config:title), [template](https://www.dokuwiki.org/config:template) and template styling configuration. | Keep default template and ACLs; a native title change is an optional administrator choice. Do not install plugins/templates or replace PHP/CSS files. |
| Kiwix 3.8.2 | [kiwix-serve documentation](https://kiwix-tools.readthedocs.io/en/latest/kiwix-serve.html) describes custom index HTML. | Keep upstream index and reader; do not replace search, article navigation or attribution with a custom page. |
| Kolibri 0.19.5 | [Native facility settings](https://kolibri.readthedocs.io/en/latest/manage/facility.html) are documented, but no safe color-theme control established for this pin. | Keep upstream learning UI; no branding change to facility identity or learner records. |
| Kopia 0.23.1 | No supported, version-specific native appearance mechanism confirmed in this review. | Keep upstream backup UI unchanged. |
| TileServer GL Light 5.7.0 | [Native style configuration](https://tileserver-gl.readthedocs.io/en/latest/config.html) is for map styles and data, not general application chrome. | Keep native preview and core styled viewer. Preserve local assets, readable cartography and attribution; do not alter downloaded tiles or add remote sources to match portal colors. |
| Valhalla 3.9.3 | Routing backend has no separate user-facing native application UI in AfterGrid. | Core viewer uses existing AfterGrid theme; no new work. |
| Experimental TAK 0.18.1 | Not part of the recommended baseline; no appearance review performed. | Leave unchanged and outside U5. |

Do not remove upstream attribution or notices, reuse upstream logos as AfterGrid branding, or redistribute third-party theme assets without checking their licenses and trademark terms. Manual selection of built-in settings requires no new bundled assets. This initial review authorizes no new image, code or Marketplace module.

## Acceptance for each manual candidate

Use the exact installed version in a designated disposable appliance. Record image reference, native setting selected, scope (user/browser/server), original value and screenshot with no private data. Keep the application on its existing network exposure and native authentication configuration.

1. Sign in normally and open the existing native settings. Confirm the option exists without installing an extension or modifying image files.
2. Choose a built-in theme or appearance option, verify readable controls and keyboard focus at desktop and phone-sized widths, and verify native guest/admin permissions are unchanged.
3. Reload, sign out and back in, then stop/start the selected module through AfterGrid. Record whether the preference survives and whether another browser or user is affected.
4. On a disposable instance, verify the configured application works with WAN blocked. Watch for external font/image/style/map requests. If appearance causes new network requests or unreadable content, reset it.
5. Where the preference is server-side and the application has supported managed backups, verify its configuration in an isolated restore. For browser-local preferences document that server backup cannot preserve them. Do not modify the production repository to test this.
6. Reset the original selection, verify normal functionality, and retain the native version evidence. Recheck following an upstream update rather than promise cross-version compatibility.

| Candidate | Pin-specific appearance test | Restart/offline | Restore/reset |
| --- | --- | --- | --- |
| Homebox | Exact v0.27.1 profile picker and authenticated preference sync reviewed; native browser test added, pending | Fresh-session and restart assertions added; off-origin browser requests blocked (not server WAN isolation) | Native reset assertion added; isolated restore pending |
| Grocy | Exact v4.7.1 native API test passed | Preference persisted after restart and fresh login; visual/no-WAN test pending | Reset passed; isolated restore of preference pending |
| MeshMonitor | Exact v4.18.0 global appearance keys and built-in palettes reviewed; native API test added, pending | Restart and unchanged map settings assertions added; visual/offline acceptance pending | Original effective dark palette reset assertion added; appearance restore pending |
| Jellyfin | Pending | Pending | Pending |
| DokuWiki title (optional) | Pending | Pending | Pending |

Grocy's pinned [configuration](https://github.com/grocy/grocy/blob/v4.7.1/config-dist.php) and [OpenAPI contract](https://github.com/grocy/grocy/blob/v4.7.1/grocy.openapi.json) confirm per-user night mode (`on`, `off`, `follow-system`) and its native setting endpoint. The disposable lifecycle test changes the preference, restarts Grocy, reads it with a fresh session and restores the original setting. No production theme integration or extra dependency was added. Exact-head Core runs 47125592937 and 47125607848 passed; job 144321023510 explicitly recorded the native preference change, restart persistence and reset. #211 merged as a203925c10232a9f562684e3474b8b4b8d4f0440; this test does not establish visual contrast, full offline browser operation or isolated restore. For MeshMonitor, upstream [global settings](https://meshmonitor.org/features/global-settings) and [map documentation](https://meshmonitor.org/features/maps) indicate installation-wide theme behavior from 4.17 and separate light/dark tileset preferences from 4.13. Treat the theme as a shared administrator choice, and verify both map preferences before switching.

Homebox's exact [profile](https://github.com/sysadminsmedia/homebox/blob/v0.27.1/frontend/pages/profile.vue), [theme picker](https://github.com/sysadminsmedia/homebox/blob/v0.27.1/frontend/components/App/ThemePicker.vue) and [preferences synchronization](https://github.com/sysadminsmedia/homebox/blob/v0.27.1/frontend/composables/use-preferences.ts) show native theme selection with browser-local storage and authenticated account sync. The new disposable test creates a local-only native test account, selects Night in the profile, checks successful settings persistence, restarts the module, signs in using a fresh browser context, verifies the theme and resets to Homebox. No runtime result yet. The upstream picker uses click handlers on non-button elements; do not claim keyboard accessibility until independently demonstrated. Existing lifecycle checks alone do not prove visual contrast, physical offline use or appearance restoration. U5 remains open until supported options are exercised and unsupported options are explicitly recorded; defer automatic theme synchronization, forks, reverse-proxy rewriting, arbitrary CSS/JS and new services.

## MeshMonitor exact-pin acceptance

The v4.18.0 [settings route](https://github.com/Yeraze/meshmonitor/blob/v4.18.0/src/server/routes/settingsRoutes.ts), [allowed settings keys](https://github.com/Yeraze/meshmonitor/blob/v4.18.0/src/server/constants/settings.ts) and [appearance context](https://github.com/Yeraze/meshmonitor/blob/v4.18.0/src/contexts/SettingsContext.tsx) confirm separate global `darkTheme`, `lightTheme`, `appearanceMode` and map tileset values. The new disposable native test changes only the built-in dark palette through the authenticated, CSRF-protected settings endpoint after returning the test application to loopback-only access. It verifies persistence after restart and fresh login, resets the original effective palette, and compares the other appearance and map settings throughout. If no dark palette was stored, reset explicitly restores the upstream effective default (`mocha`), not byte-identical absence of the key. No broad settings reset is performed. This checks native setting persistence, not rendered appearance, radio interoperability or physical WAN isolation. The runtime result is pending.
