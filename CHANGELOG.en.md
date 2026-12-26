# Changelog

[简体中文](CHANGELOG.md) | English

## 0.4.0-preview.1 — 2026-12-22

Preview: completed two consecutive rounds in the real Codex desktop app on macOS, one of them with a five-minute task; not rerun on Windows since these changes. The four roles, the fixed sequence, and the user's final decision are unchanged.

Fixed:

- Dispatches are recognized on newer Codex versions, which record them as delegated content instead of user messages. With that record format, v0.3.3 stops at the first window. Window tools work with or without a `codex_app` prefix.
- A role that is still working is waited for, instead of pausing after three minutes. If a window is waiting for approval or an answer, Sol stops at once and names the window.
- Braces, line breaks, or extra fields in a role's summary no longer make its conclusion unreadable.
- When something does not pass or is blocked, the user is told who, what conclusion, and why. Codex's own error message is passed on too.
- Stopping and technical failure have their own endings and are no longer recorded as product rejected or revision required. `停止` works at any time.
- A round that has ended can no longer be changed by a late receipt.
- A project opened through a symbolic link is no longer mistaken for a different project.

Added:

- The same project can run another round: send `立项：` again after a round has ended. The finished round is archived in full in the same ledger, and every round creates new windows.
- The driver compares project files before and after each stage and reports what was really added, modified, or deleted. Changes during acceptance are given to 03 to judge and are shown to the user.

Upgrading: v0.3.3 ledgers keep working. Do not reopen a ledger with v0.3.3 after the new version has used it.

## 0.3.3 — 2026-08-20

- Froze four visible roles: 00 controller, 01 execution, 02 independent acceptance, and 03 technical closeout.
- Established separate boundaries for completed execution, independent acceptance, technical closeout, and the user's final product decision.
- Stored state in a local SQLite ledger outside the project, with fail-closed behavior.
- Validated the same exact ZIP through the full product chain in fresh Windows Git and fresh macOS Git projects, each ending with the user's explicit product-acceptance decision.
- Fixed the package version at `0.3.3` and the release tree SHA-256 at `0cb9a029e29cd57af9609d4b6be88dfe63e5dd8dfc9c424afb9e90fedd5641ae`.

See [public provenance](provenance/PUBLIC_PROVENANCE.en.md) for evidence boundaries and the [coverage table](docs/DOCUMENTATION-COVERAGE.md) for documentation changes.
