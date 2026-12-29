# Changelog

## 2.0.3 — 2026-12-29

- Add Sweet Suite's schema-version-1 feed at `sweet-suite-release.json` beside the download page, with stable app ID `gracenote-episode-lookup`.
- Generate the feed from public release metadata after downloading the exact versioned ZIP and verifying SHA-256, published size/digest, packaged version, bundle identity, macOS minimum, arm64 executable and code signature. Verification failures preserve the previous Pages deployment.
- Extend release automation to publish the verified manifest after each successful GitHub Release. Normal Pages deployments regenerate it too, so documentation changes cannot erase it.
- Use the stable fresh-install bundle filename and display name `Gracenote Episode Lookup.app` / `Gracenote Episode Lookup`. Preserve `com.michaelbrandonfalk.gracenote-episode-lookup`, the existing Keychain service/account, app behavior, macOS 13+ Apple Silicon and Chrome requirements. Older published ZIPs are retained.
- Preserve macOS quarantine and normal user approval; no signing trust or Gatekeeper bypass is added.

## 2.0.2 — 2026-12-28

- Preserve completed CSV IDs when a partially processed series needs a manual retry. Count each row once in progress, including skipped rows and rows with empty series titles.
- Search all available seasons for CSV rows with a blank season. Resume no longer treats unknown seasons as season 1.
- Wait through empty loading frames during initial table loads, page transitions and season changes. Reject overlapping pagination rows with repeated episode IDs instead of accepting an incomplete catalog.
- Reacquire program-type filters after each React update and confirm their state before continuing. Reacquire the search input after changing filters.
- Stop immediately on a failed workbook or CSV checkpoint and report a save error; do not reinterpret it as a browser error or start a manual retry.
- Limit UI result snapshots to four per second, always flushing the final state on completion, stop or error. Retain per-row disk checkpoints and immutable snapshots.
- Cache combined season catalogs and unchanged worksheet patches. Find fuzzy suggestions without sorting the full catalog.
- Reset old output buttons, progress and activity when a new input file is selected.
- Add 17 regression tests for the above cases, including real Qt worker signals, saved snapshot isolation and file selection state.

## 2.0.1 — 2026-10-02

- Detect successful Chrome sign-in automatically and click the Programs sidebar link, including when Gracenote lands on Schedules. Remove the desktop login Continue requirement.
- Add Settings to save username/password locally in macOS Keychain, fill the verified Gracenote sign-in form on request, copy details for browser sign-in, or remove them. No credentials are written to files, logs, exports or releases.
- Explicitly select Program Title mode, clear previous type filters and stale suggestions, and retain both Film and TV Movie results for movie searches.
- Add Clear to reset selected files, results, filters and activity without closing the app. During a lookup, Clear stops and saves before resetting; saved files are retained.
- Give all checkboxes larger, explicit indicators: white with a dark outline when unchecked, green with a white checkmark when checked. Keep checked states visible when controls are disabled.
- Verify Clear in the packaged-app startup check and include the checkmark asset in every app build.

## 2.0.0 — 2026-10-02

- Add a desktop UI with XLSX/CSV pickers, progress, results, review filtering, and Continue/Skip buttons.
- Fill blank Movie RetailerID1 and TV RetailerSeriesID/RetailerEpisodeID1 fields in avails workbooks.
- Preserve existing workbook values and native formatting by patching only target cells; add a separate review CSV.
- Match movies by title and year, reuse unambiguous existing series IDs, and verify workbook content before resuming.
- Preserve the two-pass workflow, manual mode, and search across available seasons.
- Replace guessed pagination clicks with table-scoped arrow identification and verified row transitions.
- Scan and cache complete season catalogs, returning to page 1 before collection.
- Flag fuzzy and duplicate title matches for review; support episode and part numbers.
- Validate CSV headers and preserve BOMs, extra columns, input order, and supplied IDs.
- Save checkpoints atomically, back up previous output, and preserve progress on cancellation.
- Separate found IDs, skipped rows, and rows needing review in the summary.
- Add versioned macOS app bundles, release ZIPs, checksums, manifests, and GitHub release automation.
- Add a public download page that lists releases and their original versioned assets.

## Earlier scripts

The original terminal scripts were not distributed as numbered GitHub Releases. They remain available in Git history and the historical script copies.
