# Workpackage19: Signed installers and guided runner setup

## Purpose

Distribute signed Windows/macOS runners with guided installation, provider setup, update and recheck. Real native installation, signing, licensing and usability require separate human evidence.

## Dependencies

[WP18](Workpackage18.md)

[10.2 Personal runner (DMW Connect)](refactor_plan.md#102-personal-runner-dmw-connect); [10.4 Usage on the profile page](refactor_plan.md#104-usage-on-the-profile-page).

Code owners and verification: [connect](../connect), [.github/workflows/connect-release.yml](../.github/workflows/connect-release.yml), [connect/tests](../connect/tests).

## Acceptance criteria

- **W19-AC1:** Clean-machine install, reboot/autostart, upgrade, revoke and uninstall succeed on the declared Windows/macOS matrix.
- **W19-AC2:** Tampered/unsigned updates fail verification; expired pairing links provide a renewal path.
- **W19-AC3:** Users complete connection and one thread without terminal commands or facilitator intervention; record completion rate, errors and help needed.
- **W19-AC4:** Network failure and expired provider login produce useful recovery guidance without losing queued work.
- **W19-AC5:** Install, Sign in, Update and Recheck each act on the named component. An unknown CLI installation channel stays manual; a detected channel uses its original official updater. A DMW Connect update cannot silently change a provider CLI or local login.
- **W19-AC6:** Failed download, verification, install, restart or reconnect remains visible with a bounded retry/recovery action. A recheck reports observed state without claiming that a sign-in or model request succeeded.

Use named official component/update channels and explicitly report unknown versions; do not guess provider CLI login or update success. Signature/tamper verification, clean-machine reboot/upgrade/uninstall, Windows/macOS native handles and actual provider-profile checks are separate gates. Johannes supplies signing identity/licence and authorizes release; 2–3 representative users assess setup without a terminal or helper.

Use OS-standard current-user lifecycle, code signing and macOS notarization as applicable, with secrets excluded from installers, URLs, diagnostics and screenshots. Verify the selected update's hash, trusted publisher and product/version under the shared run/sign-in/update lease; do not replace a running native process without an explicit interruption/recovery outcome. Keep completed setup steps and queued work on failure, report the failed component and safe recovery/rollback, and never ask users to disable OS protections. Recheck only observes readiness; any model test is a separate explicit action. A detected executable/version does not prove its owning installer, and development packaging grants no redistribution rights.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
