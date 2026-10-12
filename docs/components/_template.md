# <Component name>

Status: draft · Owner: · Container: · Language:

## Responsibility

*One sentence. If it needs "and", consider two components.*

## Satisfies

*Requirement IDs (FR-…, NFR-…) this component is accountable for.*

## Owns

*Data and decisions only this component may create or change. Anything not listed here
belongs elsewhere.*

## Provided interface

*Operations others call. For each: name, input → output, errors (rule codes),
idempotency, side effects. Link the machine-readable schema once it exists.*

| Operation | Input | Output | Errors | Idempotent |
|---|---|---|---|---|
| | | | | |

## Required interfaces (ports)

*What it needs from others, stated as the smallest interface it can use. Name the
provider component, or "external".*

## Invariants

*Statements that are always true, which tests can check.*

## States and lifecycle

*If it manages stateful entities: the state machine.*

## Configuration

*Every setting, its owner (who supplies it), default and valid range. No hidden
constants.*

## Quality

*How this component meets the NFRs it carries: performance budget, limits, failure
behaviour, security.*

## Testing

*Contract tests for the provided interface; what can run offline.*

## Open points

*Links to Q-… in [open-questions.md](../open-questions.md).*

## Carry-over

*Filled in phase 4: what v1 code, data or behaviour this component reuses, with
`legacy/…` paths and the matrix row.*
