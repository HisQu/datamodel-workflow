# Workpackage17: Personal API connections, policy and usage

## Purpose

Manage owner-bound personal API connections, explicit credential routing, budget policy and usage. Keep secrets private and provider billing separate from application review authority.

## Dependencies

[WP3](Workpackage3.md), [WP9](Workpackage9.md), [WP16](Workpackage16.md)

[10.1 Connection types](refactor_plan.md#101-connection-types); [10.3 Policy and terms](refactor_plan.md#103-policy-and-terms); [10.4 Usage on the profile page](refactor_plan.md#104-usage-on-the-profile-page); [14.1 Decided](refactor_plan.md#141-decided).

Code owners and verification: [connections](../src/datamodel_workflow/connections), [routes/connections.py](../src/datamodel_workflow/routes/connections.py), [tests/providers](../tests/providers).

## Acceptance criteria

- **W17-AC1:** User B cannot read, use, revoke or request usage for user A's connection; logs and API errors contain no secret material.
- **W17-AC2:** Concurrent calls with distinct credentials remain isolated without process environment changes.
- **W17-AC3:** Revoked connections cannot receive newly claimed work. Unauthorized fallback fails with an actionable needs_input state.
- **W17-AC4:** Usage with unavailable quota reports unavailable; expired/unknown values never appear as zero remaining or unlimited.
- **W17-AC5:** Encryption rotation and backup/restore preserve access under the documented key policy.

Encrypt credentials under explicit installation key ownership; return metadata only. Validate connection ownership and current revocation before claim and sensitive I/O. Authorized fallback identifies its billing party; never silently substitute a shared key. Reservations and observed settlement use one policy owner; unknown usage or expiry is not zero or unlimited. Key rotation and backup/restore preserve recovery.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
