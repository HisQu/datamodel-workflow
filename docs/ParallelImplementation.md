# Parallel implementation and review

Updated 2026-09-28. The [completion plan](RefactorCompletionPlan.md) is the only
current delivery order and status ledger. This document defines how agents work
inside that order. Existing workpackage documents specify contracts; the
[continuation record](Workpackage26-29-Continuation.md) preserves evidence.

## Limit work in progress

Keep one primary user-facing delivery active, plus at most one independent delivery
or prerequisite lane. Parallel agents may implement different owners within that
delivery, prepare its tests, or review it. More agents must not mean more unrelated
unfinished features. Do not send an agent an entire open workpackage to complete
without a bounded input/output and a named consumer.

The immediate assignment is D1: prove the existing source → intent → modelling →
CQ revision → draft extraction → correction → modelling-handoff loop through the
maintained interface. Do not rebuild its implemented services. Finish and review
that journey before expanding the pipeline contract in D2. D5 provider packaging
or a concrete D3 source prerequisite may proceed independently when staffed.
The full D7 canvas remains last; current screens need enough controls to exercise
each earlier capability as it is implemented.

## Ownership and handoffs

| Lane | Owns | Must consume, not reimplement |
| --- | --- | --- |
| Recipe and computation | Typed stage artifacts, bindings, parsers and functional transformations | Existing PromptSet/resolver, run_stage, validation APIs and GTA transport |
| Durable research work | Attempt lifecycle, human pauses, decision/review commands, batch membership and recovery | Existing thread repository/queue and shared scheduler; no second run store |
| Source and integration | Corpus revisions, import manifests, scoped material access and mapping inputs | Existing corpus source service, project authorization and prospective checker |
| Providers | GTA capability/adapter work; DMW connection policy; Connect transport/distribution, each with its own owner | Existing encryption, per-connection guards, provider discovery and claim fencing |
| Frontend | Current conversation/workspace controls and exact input/output displays | Server-owned recipe catalogue, permissions, revisions and run commands; no browser execution authority |
| Independent review | Contract failures, reuse/deletion audit, meaningful regression and browser evidence | Existing fixtures and categorized suites; no duplicate collected-test setup |

Assign only the lanes needed by the current delivery. Shared schemas, runtime
composition, app/router registration and lockfiles each have one editor at a time.
The orchestrator agrees the API and migration first, integrates dependent changes
in order, and resolves cross-owner design issues. A frontend agent does not invent
backend policy; a backend agent does not fork the interface's state model.

Every handoff states:

1. User outcome and exact scope; repository/branch and files owned.
2. Existing module/API and callers to reuse; input/output identities and authority.
3. Replacement/deletion target, including obsolete tests/dependencies where relevant.
4. Dependency on other agents, explicit non-goals and configuration owner.
5. Acceptance cases, test commands and expected local interface behaviour.
6. Required report: changed paths, evidence, remaining gaps and any contract change.

Do not accept a workaround outside the assigned owner. Bring an upstream contract
problem back to the orchestrator before adding flags, wrappers or duplicated checks.
Independent agents can research/test against an agreed contract while its owner
implements it; they must not silently diverge from it.

## Integration gate

- Review the diff for a real current consumer, clear responsibility and demonstrated
  reuse. Generalise matching semantic operations, not merely similar syntax.
- Reject placeholder behaviour, competing stores/schedulers/checkers and hidden
  configuration defaults. Runtime must actually supply configurable policy.
- Verify the changed invariant and failure path, then real HTTP/storage/UI behaviour.
  Reuse support fixtures; remove obsolete tests with retired behaviour.
- Run relevant full regression/type/build checks after integration. Keep paid live
  provider evidence separate from deterministic tests and historian approval.
- Update the completion ledger, local walkthrough and short PR checklist together.
  Software done, live tested, domain accepted and production ready are different
  claims. No test count or package number proves the full research method.

Keep coherent changes in [DMW PR183](https://github.com/HisQu/datamodel-workflow/pull/183)
with logical commits. Use existing coordinated PRs for dependency repositories.
Do not create a PR per component or introduce another current roadmap here.
