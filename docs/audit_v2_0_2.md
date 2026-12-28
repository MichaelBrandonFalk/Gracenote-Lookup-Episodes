# v2.0.2 audit

Reviewed desktop state and worker signals, CSV and workbook resume, per-row saving, program search controls, season changes, pagination, matching, credential storage and release packaging. Changes use synthetic fixtures; no customer workbook or credentials are included.

## Correctness fixes

| Finding | Fixed behavior | Regression coverage |
| --- | --- | --- |
| A partially completed CSV group could repeat its successful rows on manual retry and overwrite an ID. | Retries process unfinished rows; progress counts each row once. | Partial retry changes the site's offered ID and confirms the original saved ID survives. |
| Blank CSV seasons defaulted to 1 and could reuse a season-1 resume result. | Blank seasons scan all seasons and have a distinct resume identity. | Cross-season search and unknown-season resume tests. |
| An empty loading table could be accepted as a completed catalog. | Initial and season-change scans require stable nonempty rows; page transitions wait through empty loading frames. | Initial loading, permanently empty, season-change and pagination transition tests. |
| Overlapping page contents could satisfy the total row count. | Repeated episode IDs cause a review error; the catalog is not cached. | Overlapping pages test. |
| Filter elements and search input could become stale after React updated the page. | Reacquire controls after each confirmed filter change and reacquire the input before typing. | A simulated React render invalidates all prior filter elements. |
| Checkpoint failures were handled as recoverable lookup failures. | A dedicated save error ends the run and preserves the previous atomic checkpoint. | CSV and XLSX disk-failure tests verify no manual retry begins. |
| Choosing a new input retained buttons pointing at the previous output. | Clear the old output actions, progress and log before loading the new file. | Offscreen Qt file-selection regression. |

## Performance changes

- Group UI snapshots at a 250 ms interval and always flush the final snapshot before completion, stop or error. Cheap row copies retain the last saved values between refreshes. The synthetic 3,000-row test sends 100 immediate updates and requires only two full snapshots; both remain immutable. An additional disk-failure case confirms that unsaved changes do not appear in the final snapshot. Disk saves are still per row.
- Reuse unchanged patched worksheets across saves while retaining the original workbook bytes for all other content.
- Cache the combined all-season catalog so later rows do not reopen the season picker or rebuild its tuple.
- Select the best fuzzy suggestion in one pass instead of sorting all candidates. Suggestions still never assign IDs.
- Suspend table painting while replacing visible rows.

## Verification and limits

The suite contains 59 tests, including 17 new regressions. The source app's offscreen check exercises the Qt event loop, CSV/XLSX workers, Clear, Settings and the native Keychain backend import using a synthetic credential store. The release workflow also runs the actual frozen app's self-test.

Browser regressions use deterministic driver fixtures. The authenticated site controls were last inspected on October 2, 2026; this audit does not claim a new complete authenticated lookup in the packaged Chrome window. A genuinely empty season is reported for review rather than cached as complete, because its empty table cannot be distinguished reliably from the site's loading frame.

The app remains Apple Silicon macOS only, ad-hoc signed and not notarized. Existing credential protections remain: only the app's macOS Keychain item is used, and credentials are filled only on the verified Gracenote Cognito sign-in form at the user's request.
