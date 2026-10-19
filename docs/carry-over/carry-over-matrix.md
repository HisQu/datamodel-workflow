# Carry-over matrix

Nothing from v1 enters v2 by default. Each row records one explicit decision by Johannes.

| ID | v1 source | Enters v2 as | How | Decided | Source |
|---|---|---|---|---|---|
| CO-1 | `legacy/dmw/datamodel-workflow/frontend` (Patrick's frontend, `dev` branch, commit `847dbd44`) | `v2/frontend` | Copied, then broken parts removed, wired to the v2 backend, and restructured (routes per item, data layer, error model, EN/DE) while the look stays. Unused dependencies removed. Candidates for keeping as they are: themes, shared components, ontology viewer, annotation span editor, login screens ([UX review §5](../ux-review.md)). | 2026-10-19 | FR-UI-1, FR-UI-5; [answer to Q-28](../sources/johannes-intent-2026-10-19.md#answer-to-q-28-frontend-changes-in-the-mvp-and-code-organisation-same-day-verbatim) |
