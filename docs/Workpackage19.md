# Workpackage19: Signed installers and guided runner setup

Status: implementation specification; not implemented. Reviewed 2026-09-22.
Owner: Runner release owner and frontend owner.
Original plan mapping: **distribution/UX portion of WP11**. Workpackage numbers intentionally differ from the draft's WP numbers.

Non-technical users can install, pair, sign in, test and recover their personal runner on supported Windows/macOS systems.

The guided setup follows the approved provider modes in [ProviderOwnership](workpackage3/ProviderOwnership.md) and the WP18 release gate. Show provider-specific login only for a verified, enabled local CLI; do not imply a subscription login is interchangeable with an API key. Keep Claude subscription setup absent while its third-party routing path is unresolved. Keep installer and GUI work in this package, after the transport and capability boundary is proven.

## Dependencies and plan references

Prerequisites: [Workpackage18](Workpackage18.md).
Relevant findings: **R13, R14** in the [implementation review](ImplementationReview.md#critical-findings).

- [10.2 Personal runner (DMW Connect)](refactor_plan.md#102-personal-runner-dmw-connect)
- [10.4 Usage on the profile page](refactor_plan.md#104-usage-on-the-profile-page)

## Code and test entry points

Links identify existing files; proposed modules named below do not exist yet. Sibling-repository links refer to the local workspace layout and must be checked against the eventual dependency pin.

- [Profile.tsx](../frontend/src/components/auth/Profile.tsx) — Setup and connection status.
- [StatusMessage.tsx](../frontend/src/components/ui/StatusMessage.tsx) — Existing plain-language feedback.
- [AppButton.tsx](../frontend/src/components/ui/AppButton.tsx) — Existing controls.
- [common.json](../frontend/src/i18n/locales/en/common.json) — English help/errors.
- [common.json](../frontend/src/i18n/locales/de/common.json) — German help/errors.
- [python-ci.yml](../.github/workflows/python-ci.yml) — Existing CI; add a separate runner release workflow.

## Implementation steps

1. Create proposed runner packaging and release jobs for Windows and macOS with code signing and macOS notarization as applicable. Keep release/signing secrets out of repository artifacts.
2. Implement install, start-at-login, upgrade and uninstall using OS-standard packaging. Define supported architectures/OS versions and verify provider prerequisites using official distribution mechanisms.
3. Exchange the one-time account pairing token during setup without embedding long-lived credentials in installers, URLs, screenshots or logs.
4. Add an OS-appropriate download and live setup checklist to the profile, reusing connection status APIs. Open provider-owned login; show a test request and actionable failure recovery.
5. Provide short illustrated help for installation, sign-in expiry, offline state, reboot, revoke and uninstall. Never instruct users to disable OS protections.
6. Implement signed update verification and an explicit release/rollback policy. Describe unavoidable OS prompts honestly: a signature does not guarantee every installation is warning-free.
7. Run observed usability sessions with two or three representative non-technical users, covering both supported OS families.

## Acceptance and verification

- **W19-AC1:** Clean-machine install, reboot/autostart, upgrade, revoke and uninstall succeed on the declared Windows/macOS matrix.
- **W19-AC2:** Tampered/unsigned updates fail verification; expired pairing links provide a renewal path.
- **W19-AC3:** Users complete connection and one thread without terminal commands or facilitator intervention; record completion rate, errors and help needed.
- **W19-AC4:** Network failure and expired provider login produce useful recovery guidance without losing queued work.

Use signed staging artifacts, OS smoke checklists and observed usability records. Mock browser tests cover checklist transitions, but cannot replace real installer verification.

## Scope, cleanup and rollout

Reuse profile and help components. Avoid a separate configuration application unless the OS requires a minimal status/uninstall surface.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

Signing identities, supported OS matrix and release responsibility are external prerequisites. Usability evidence is required before claiming the plan's one-click setup goal.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](ImplementationReview.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](ImplementationReview.md#implementation-order) · [Overall plan](refactor_plan.md)
