# Workpackage18: Personal runner protocol and restricted execution

## Purpose

Pair a restricted personal runner with DMW using outbound authenticated communication. Local provider sign-in and credentials remain on the user machine; results follow the same durable execution contract.

## Dependencies

[WP14](Workpackage14.md), [WP17](Workpackage17.md)

[5.1 GTA](refactor_plan.md#51-gta); [10.2 Personal runner (DMW Connect)](refactor_plan.md#102-personal-runner-dmw-connect); [10.3 Policy and terms](refactor_plan.md#103-policy-and-terms).

Code owners and verification: [connections](../src/datamodel_workflow/connections), [connect/src](../connect/src), [connect/tests](../connect/tests).

## Acceptance criteria

- **W18-AC1:** A paired device receives only its owner's work; stolen/expired/replayed pairing tokens fail.
- **W18-AC2:** Duplicate result delivery persists one completion; old dispatch results cannot overwrite cancelled/retried attempts.
- **W18-AC3:** Network loss during a call surfaces uncertainty and does not cause automatic duplicate execution.
- **W18-AC4:** Adversarial prompts requesting shell/file/network access cannot exercise those capabilities in the supported CLI configuration.
- **W18-AC5:** Reconnect and session fallback preserve the required transcript; provider credentials never traverse the gateway.

Use bounded, expiring pairing/dispatch identities and operation replay; stale or cancelled responses cannot replace newer work. Disconnection records uncertainty and does not duplicate a billable call. The runner is not a shell/file/network gateway: only approved provider capabilities are available. Installation, sign-in, update and observed recheck remain separate actions; local credentials and retained sessions do not transfer to the server.

Readiness requires an online owner/device, observed provider sign-in, exact advertised model, verified restricted capability and explicit deployment allowlist. GTA owns native probes/process controls; Connect owns transport and an OS lease, shared with sign-in/update until native processes stop and changed settings are restored. Dedicated profiles separate provider-owned credentials/session files from other work. A stock binary or successful probe is not research-workflow or product-terms approval. Verify actual supported versions/OS controls and deployment rights before enabling a provider; do not promise unattended subscription automation. Antigravity remains a separate integration requiring scope/rules/file-context isolation and deterministic native cancellation/cleanup proof, not an alias for Gemini CLI.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
