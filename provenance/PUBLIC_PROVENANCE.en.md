# Public provenance

[简体中文](PUBLIC_PROVENANCE.md) | English

This document records public technical identity only. It excludes local paths, locations of private acceptance material, task IDs, and account information.

## Formal release identity

- Version: `0.3.3`
- Formal ZIP: `sol-project-orchestrator-0.3.3.zip`
- Formal ZIP bytes: `31633`
- Formal ZIP SHA-256: `92a62af2641e027390c8bbfe2d64d710bc2fb5f267cf470cb75d5dc31d3c0b84`
- Release tree SHA-256: `0cb9a029e29cd57af9609d4b6be88dfe63e5dd8dfc9c424afb9e90fedd5641ae`

According to the release record, the seven regular files in the formal ZIP match the release tree at the `v0.3.3` tag byte for byte. Later versions change that directory, so it no longer matches this ZIP. Private development Git object identities remain in internal frozen records and are not published here.

The [published v0.3.3 release](https://github.com/janiezhang52-lab/sol-project-orchestrator/releases/tag/v0.3.3) supplies the formal ZIP and its checksum. Documentation updates do not rebuild that ZIP or change its identity.

## 0.4.0-preview.1 (preview)

- Version: `0.4.0-preview.1`
- Package ZIP: `sol-project-orchestrator-0.4.0-preview.1.zip`
- Package ZIP bytes: `38213`
- Package ZIP SHA-256: `bc2e2973aa4a43944d4e3d8db01e731709b7d344905682edf0731cd3f37a1023`
- Release tree SHA-256: `94ac017842f4a5c1110405eba405b15cb1e1abb7a6bcd7ee8cfbcc5c70c9260f`

This version changes `SKILL.md`, `scripts/sol_driver.py`, and `manifest.json`; the other four package files are unchanged. The public-layout suite recorded `85/85 PASS`, and 28 of those tests use a simulated Codex host. Its response shapes and waiting rules follow the window tools in the public openai/codex source at `254fb63` (2026-12-23). The desktop app itself is not open source, so real behavior is decided by a real run.

Real runs: on 2026-12-26, the author ran two consecutive rounds in one project in the Codex desktop app on macOS. In both rounds 01, 02, and 03 finished and the chain reached the user's final decision.

- Round one: turned four source files into one event plan. The driver's comparison showed that only the target file was added.
- Round two: 01 ran `sleep 300` once and recorded the start and end times, 300 seconds apart. The chain did not pause.

The ledger and screenshots are not public. This version has not been rerun on Windows since these changes, and failed work, waiting for approval, and recovery after an interruption have not been covered by a real run. v0.3.3's acceptance on Windows and macOS does not extend to this version.

## Public repository history

The public repository has its own history, separate from the private development history. The published `v0.3.3` tag identifies the public release snapshot. See the tag in the repository for its public commit identity; it must not be represented as private development history.

[source-manifest.json](source-manifest.json) and the root [SHA256SUMS.txt](../SHA256SUMS.txt) are retained frozen-snapshot records. Their pre-publication status fields and file hashes describe that recorded snapshot, not every later README edit or translation. They are not a current-branch completeness claim. They describe v0.3.3 only and later versions do not rewrite them; Git records the new documentation files and revisions.

## Platform validation boundary

The same exact formal ZIP completed the full product chain in fresh Windows Git and fresh macOS Git projects. Each reached `PRODUCT_ACCEPTED` only after the user's explicit final product decision. These results apply to that exact ZIP and cannot be extrapolated to later modifications or repackaged artifacts.

## Static-suite boundary

The v0.3.3 frozen source passed the original full suite, `59/59`, in the formal product repository. This public snapshot excludes private `CURRENT/GAPS` state documents. Its public-layout suite recorded `57/57 PASS`; the two omitted checks concern only those private state documents, not runtime code.

The source manifest records per-file source classification, size, and SHA-256 for the frozen snapshot. For checks performed during the English documentation update, see the [documentation coverage and validation record](../docs/DOCUMENTATION-COVERAGE.md).
