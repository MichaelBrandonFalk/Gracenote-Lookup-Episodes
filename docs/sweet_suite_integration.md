# Sweet Suite integration

| Identity | Value |
| --- | --- |
| Stable Sweet Suite app ID | `gracenote-episode-lookup` |
| Display name | `Gracenote Episode Lookup` |
| Fresh-install bundle, from 2.0.3 | `Gracenote Episode Lookup.app` |
| macOS bundle ID | `com.michaelbrandonfalk.gracenote-episode-lookup` |
| Manifest | https://michaelbrandonfalk.github.io/Gracenote-Lookup-Episodes/sweet-suite-release.json |
| Requirements | Apple Silicon, macOS 13+, Chrome and a Gracenote account |

The existing Alpha Testing directory card already uses this app ID and landing page. No card rename or second listing is required. **Sweet Suite Desktop 1.4.13 or newer is required**: 1.4.12 predates the bundled Gracenote card, and the original website-only card was not enrolled in desktop release checks. Version 1.4.13 includes the card, required manifest, release-scan configuration and strict bundle ID. Update Sweet Suite, then use **Check for updates** to expose Gracenote's Install or Update action on Apple Silicon macOS.

Sweet Suite reads the schema-version-1 feed from the landing page directory. Its download record uses a numeric version without `v`, `macos`, `arm64`, `zip`, the immutable versioned GitHub asset URL and that ZIP's SHA-256.

The release and Pages workflows generate the manifest from `release_vVERSION.json` only after verifying the actual public package. See [release process](release_process.md). Older releases remain downloadable without modification.

## Upgrade and settings identity

The app retains its original bundle ID and Keychain service `com.michaelbrandonfalk.gracenote-episode-lookup`, account `gracenote-view-sign-in`. No application data migration, preferences deletion, credential export or automatic login change is introduced. macOS may still request normal Keychain access approval for a new ad-hoc-signed build.

The ZIP's bundle filename was versioned through 2.0.2. Sweet Suite 1.4.13 discovers those names and reads the real bundle version. Its upgrade installer retains the detected installation path; an upgrade can therefore remain at `Gracenote Episode Lookup v2.0.2.app` while containing version 2.0.3 and the stable display name. Fresh installs use `Gracenote Episode Lookup.app`. Bundle ID and `CFBundleShortVersionString` identify the installed app/version independently of that filename.

## macOS approval and verification

The app remains ad-hoc signed and unnotarized. Sweet Suite verifies the archive and code signature and applies the normal internet-download quarantine marker. No quarantine removal, trust-database change, Gatekeeper disablement or automatic approval is part of this integration.

Package self-tests exercise the real frozen executable offscreen with synthetic CSV/XLSX inputs and a synthetic credential store. They do not demonstrate Finder launch approval, native Keychain access after an upgrade, or a signed-in Gracenote/Chrome lookup. Those require a person to complete macOS and Gracenote approval steps.

To exercise the actual Suite reader/installer on macOS without changing real installations: `node scripts/check_sweet_suite_install.cjs /path/to/Mikeys-Sweet-Suite output/sweet-suite-release.json /path/to/new.zip /path/to/previous.zip`. It uses temporary Applications folders, checks fresh installation and legacy-path replacement, confirms quarantine is retained, emits a JSON report and removes the test bundles. It never launches a quarantined app or reads actual user credentials.
