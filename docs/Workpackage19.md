# Workpackage19: Signed installers and guided runner setup

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): profile pairing/status and source-built Claude client exercised; signed installation and guided provider setup remain open. Updated 2026-09-28.
Owner: Runner release owner and frontend owner.
Original plan mapping: **distribution/UX portion of WP11**. Workpackage numbers intentionally differ from the draft's WP numbers.

Non-technical users can install, pair, sign in, test and recover their personal runner on supported Windows/macOS systems.

The guided setup follows [ProviderOwnership](workpackage3/ProviderOwnership.md) and the WP18 technical and release gates. Show provider-specific login only for a verified, enabled local provider path; a subscription login is not an API key. The official SDK plus stock Claude Code path has completed bounded local requests, while product deployment terms still need review. Present the observed technical path accurately without calling it one-click setup or release acceptance.

The existing profile can create a one-time pairing code, refresh owner-scoped device and provider status, and revoke a paired device. The shared model picker shows only online, server-ready local runner/model entries. A locally paired client is online/ready, and the shared catalogue returned five SDK-advertised Claude entries with `local` connection mode. A neutral website-to-Claude request succeeded with reported usage. One fictional saved-draft extraction reached Claude, but its fenced JSON failed live decoding; an offline replay passed after the decoder fix. No complete DMW modelling workflow or successful reviewed live pilot is established. **Install** and **Sign in** remain guidance: there is no signed installer, provider authentication action or one-click setup. A source checkout can be run using [DMW Connect's build commands](../connect/README.md). This bounded UI does not meet W19-AC1 or W19-AC3. See [local acceptance](archive/RefactorLocalAcceptance-2026-09-30.md#local-runner-and-personal-connection-check).

The target is a short guided flow, not a promise that every OS and provider can
be installed silently. The profile presents four distinct actions: **Install
DMW Connect**, **Sign in** to an enabled provider through its own CLI, **Update**
DMW Connect or an installed provider CLI, and **Recheck** the detected state.
Each action names the affected component and the local machine. Pairing a runner,
signing in to a CLI and entering an API key are separate operations.

## Dependencies and plan references

Prerequisites: [Workpackage18](Workpackage18.md).
Relevant findings: **R13, R14** in the [implementation review](archive/ImplementationReview-2026-09-22.md#critical-findings).

- [10.2 Personal runner (DMW Connect)](refactor_plan.md#102-personal-runner-dmw-connect)
- [10.4 Usage on the profile page](refactor_plan.md#104-usage-on-the-profile-page)

## Code and test entry points

Existing code links identify the profile slice; the packaging and release steps below are still proposed.

- [Profile.tsx](../frontend/src/components/auth/Profile.tsx) — Setup and connection status.
- [LocalRunnerPanel.tsx](../frontend/src/components/auth/LocalRunnerPanel.tsx) — Pair, status and revoke controls.
- [GenerationModelPicker.tsx](../frontend/src/components/threads/GenerationModelPicker.tsx) — Server-ready local model selection.
- [DMW Connect source build](../connect/README.md) — Current technical setup, not a signed installer.
- [StatusMessage.tsx](../frontend/src/components/ui/StatusMessage.tsx) — Existing plain-language feedback.
- [AppButton.tsx](../frontend/src/components/ui/AppButton.tsx) — Existing controls.
- [common.json](../frontend/src/i18n/locales/en/common.json) — English help/errors.
- [common.json](../frontend/src/i18n/locales/de/common.json) — German help/errors.
- [python-ci.yml](../.github/workflows/python-ci.yml) — Existing CI; add a separate runner release workflow.

## Implementation steps

1. Create proposed runner packaging and release jobs for Windows and macOS with code signing and macOS notarization as applicable. Keep release/signing secrets out of repository artifacts.
2. Implement install, start-at-login, upgrade and uninstall using OS-standard packaging. Define supported architectures/OS versions. For a missing approved provider CLI, offer its verified official package channel for that OS and record the channel selected during installation. For an existing CLI, detect its executable, version, authentication status and original installation channel before offering an automatic update. Use that channel's official updater and an exact supported version; when ownership cannot be proved, show the version gap and the provider's manual instructions instead of running a guessed package-manager command. A DMW Connect update uses DMW's signed release channel and never updates the provider CLI as a side effect.
3. Exchange the one-time account pairing token during setup without embedding long-lived credentials in installers, URLs, screenshots or logs.
4. Add an OS-appropriate download and live setup checklist to the profile, reusing connection status APIs. Use one visible state per component: absent, installing, installed but signed out, ready, update available, updating, recheck needed, or blocked with a reason. Show progress for download, verification, install, restart and reconnect. Open provider-owned login only for an approved local mode; run a bounded capability/auth test after sign-in. Recheck refreshes observed versions and status without reinstalling or spending a model request unless the user explicitly starts the test.
5. Provide short illustrated help for installation, sign-in expiry, offline state, reboot, revoke and uninstall. On failure, retain the completed steps and show the failed component, safe retry, original installer, and a copyable diagnostic code with secrets removed. Distinguish offline/download failure, signature failure, OS permission prompt, wrong machine, missing executable, unsupported version, expired pairing, signed-out CLI and provider test failure. Never instruct users to disable OS protections.
6. Implement signed update verification and an explicit release/rollback policy. Defer restart while a modelling run is active, explain possible interruption, and report either the verified new version or rollback/recovery after restart. Describe unavoidable OS prompts honestly: a signature does not guarantee every installation is warning-free.
7. Run observed usability sessions with two or three representative non-technical users, covering both supported OS families.

## Acceptance and verification

- **W19-AC1:** Clean-machine install, reboot/autostart, upgrade, revoke and uninstall succeed on the declared Windows/macOS matrix.
- **W19-AC2:** Tampered/unsigned updates fail verification; expired pairing links provide a renewal path.
- **W19-AC3:** Users complete connection and one thread without terminal commands or facilitator intervention; record completion rate, errors and help needed.
- **W19-AC4:** Network failure and expired provider login produce useful recovery guidance without losing queued work.
- **W19-AC5:** Install, Sign in, Update and Recheck each act on the named component. An unknown CLI installation channel stays manual; a detected channel uses its original official updater. A DMW Connect update cannot silently change a provider CLI or local login.
- **W19-AC6:** Failed download, verification, install, restart or reconnect remains visible with a bounded retry/recovery action. A recheck reports observed state without claiming that a sign-in or model request succeeded.

Use signed staging artifacts, OS smoke checklists and observed usability records. Mock browser tests cover checklist transitions, but cannot replace real installer verification.

## Scope, cleanup and rollout

Reuse profile and help components. Avoid a separate configuration application unless the OS requires a minimal status/uninstall surface.

Land the bounded steps in reviewable PRs. Keep existing consumers on their tested path until this package's acceptance checks pass; switch each consumer once, and never run both generation engines for one user action. Additive storage must remain readable if rollout is paused. Record the exact replacement and rollback boundary in the PR.

## Decisions and external dependencies

Signing identities, supported OS matrix and release responsibility are external prerequisites. Usability evidence is required before claiming the plan's one-click setup goal.

The interaction pattern draws on T3 Code's [installation and provider setup guide](https://github.com/pingdotgg/t3code/blob/main/docs/user/install.md), its [updating guide](https://github.com/pingdotgg/t3code/blob/main/docs/user/updating.md) and the [provider installer ownership rule](https://github.com/pingdotgg/t3code/blob/main/docs/internals/providers.md#provider-updates-run-only-through-the-owning-installer). These are design references, not proof that DMW supports the same installers or providers. DMW must verify its own supported OS/channel matrix and WP18 provider permissions before enabling a button.

## Architecture alignment (2026-09-24)

Setup installs/pairs verified capabilities; it does not silently enable corpus connectors or broader research skills. Pipeline and material permissions remain DMW-owned and visible to users.
See the [backward audit and assigned refactoring](ArchitectureAlignment.md) for current code, owners and required proof.

## Design requirements for this package

- **DRY:** keep one implementation of each rule; reuse existing routines and remove superseded code when its consumers have moved.
- **Industry-standard design:** use established library/protocol contracts, typed boundaries and explicit failure semantics; justify extra abstraction with a current consumer.
- **Full modularity:** organize modules hierarchically by concern. Keep routes thin, algorithms separate from I/O, and control flow shallow; use focused functions instead of deeply nested loops or generic orchestration frameworks.
- **Functional core:** prefer pure transformations with explicit inputs and outputs, and small I/O boundaries where applicable. Rewrite and trim to needed functionality; serve this infrastructure first, generalize through demonstrated reuse.
- **Separation of concerns comes first:** keep call paths short and persisted state minimal, with one authority for each fact. Reuse the existing frontend and UX routines; make user-visible changes deliberate and reviewable.
- **Verification:** apply the [shared completion gate](archive/ImplementationReview-2026-09-22.md#shared-completion-gate), including strict checks on new modules, focused behavioral tests, frontend compatibility where relevant, and a replacement/deletion inventory.

[Implementation map](archive/ImplementationReview-2026-09-22.md#implementation-order) · [Overall plan](refactor_plan.md)
