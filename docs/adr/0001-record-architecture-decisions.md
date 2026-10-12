# ADR-0001: Record architecture decisions

- Status: accepted
- Date: 2026-10-12
- Deciders: Johannes

## Context

In v1, binding decisions were scattered over chat threads, steering prompts and at least
six documents that each declared themselves to replace all earlier ones (refactor plan,
review summary, Contracts, WorkOrder, steering prompts, design brief). Agents and people
could not tell which decision was current.

## Decision

Every hard-to-reverse decision is one ADR in `docs/adr/`. ADRs are never edited after
acceptance. A new ADR supersedes an old one. The requirements and architecture
documents cite ADRs instead of repeating the decisions.

## Consequences

One place to look up a decision and its reasons. Small overhead per decision.
