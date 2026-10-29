# Texts for Johannes to accept: his documents follow his decisions (2026-10-29)

Owner: the W-16 package, for Johannes. Each row follows a decision he already made or established
practice; none is an open choice. His rules say he accepts changes to the requirements, the
architecture and the MVP 3 scope, so these texts wait here until he does. Answer by ID ("AM-1 to
AM-10 accepted", or one by one); the accepted texts then replace the rows, and his answer is recorded
verbatim in `docs/sources/`. Every cited line was re-read at `wt/integrate-17` `3405c82e8`.

Source: the consolidation of 29 Oct (`.local/ux-review/2026-10-29-consolidated.md`, §5 J-04 and §4
W-16), the spec sweeps behind it, and tonight's accepted decisions
([his words](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening)).

## Requirements (`requirements.md`)

| ID | Row | Proposed text | Why, and the source |
|---|---|---|---|
| AM-1 | FR-THREAD-7 (`:199`), now "The agent answers only when addressed or when a step is due by default" | Accept the proposed amendment already below the table (`:225`): "Every chat message is a request to the agent and runs as one turn on its sender's route (FR-THREAD-4). Answering a person step never starts a model call. '@' inserts context … people are reached through person steps assigned to curators or groups." | His F70, 28 Oct: "we don't chat with people here … its for communicating with the agent" ([decisions-frontend.md F70](decisions-frontend.md)). The code follows F70: the composer's recipient switch is gone. |
| AM-2 | FR-THREAD-4 (`:196`), now "offline, it is saved and can only be picked up as a fork" | Accept the proposed amendment below the table (`:214`): a saved Thread continues in the same Thread after an accepted hand-off (FR-THREAD-6), or as a fork; each participant's turns run on their own connector (Q-101). | Q-101 (b), 20 Oct; F55, 27 Oct (asking for the host role); the shared-Thread decisions of 26 Oct ([decisions-pending-2026-10-26.md](decisions-pending-2026-10-26.md)). The code follows the amendment. |
| AM-3 | FR-CONN-6 (`:254`), acceptance now "A model without tool use cannot be picked for a step that uses tools" | Requirement: "Offer only models with the capabilities a step needs (reasoning, text, tools/MCP, skills): a known shortfall blocks, an unknown capability shows a warning and runs; later, add scores from reviewed outputs." Acceptance: "A model known to lack tool use cannot be picked for a step that uses tools; a model whose tool use is unknown can be picked, with a warning." | D17 ([decisions-pending-2026-10-26.md](decisions-pending-2026-10-26.md), "Unknown AI-model facts warn instead of block"); his answer of 26 Oct: "How can we properly fetch the llms capabilities … So get that going!" ([his words](sources/johannes-intent-2026-10-26.md), `:138`). The row is stricter than D17. |
| AM-4 | FR-MODEL-4 (`:143`), acceptance now "reports pass, fail or cannot-run" | Acceptance: "Each question reports pass, fail, cannot-run or not-checked per model version: not-checked when it has no query, or when its query ran and it has no expected answer to compare; cannot-run when its query does not parse or exceeds a limit." | [checks.md H-01](components/checks.md) already defines `not_checked` (`:69`), and a merge needs no acknowledgement for it. Test runners call the same state "skipped". |

## Architecture (`architecture.md`)

| ID | Where | Proposed text | Why, and the source |
|---|---|---|---|
| AM-5 | §4.2, a new row after the four modules (`:96`–`:103`) | "**Composition** · no data · Wires the modules, adapts each module's ports to the others, and holds the use cases that span modules. Doors (HTTP, MCP, WebSocket) call it; it uses no web framework." | Design review DR-A-03: about 2,200 lines of non-HTTP code live in the HTTP package. This is the application layer of hexagonal architecture. W-26 builds the move provisionally. |
| AM-6 | §7 *Security* row (`:199`), and the proposed amendment below it (`:204`), which still names "approved grants" | One text for both: "Passwords hashed with Argon2. Keys the server holds are stored encrypted, with a key kept outside the database, and are never readable back nor shown in logs, Threads or exports (NFR-6): administrator-held server keys, used only for the groups that administrators approve and projects name (ADR-0023), and the tokens of GitHub connections (ADR-0035). Users' own keys stay on their PCs; the optional account keychain, after the MVP, would store only client-side-encrypted blobs. MCP tokens are scoped to one Thread and expire." | NFR-6 as amended and ADR-0023 as accepted, 28 Oct (night): "3. accept" (`:1307`). ADR-0023's revision replaced grants with project groups (MA-C4). The keychain is postponed (AM-8). |
| AM-7 | §8 quality table, *NFR-6 Security* (`:223`), now "No readable keys on the server" | "Keys the server holds are encrypted at rest and never readable back; scoped MCP tokens." | NFR-6 as amended, 28 Oct (night). |
| AM-8 | §9, the paragraph after the milestone table (`:243`–`:247`), now "the optional end-to-end encrypted account keychain (FR-CONN-4) is built in M4" | "The split stands. The optional end-to-end encrypted account keychain (FR-CONN-4) is after the MVP: Johannes postponed it. M3 needs only keys on the PC. The order inside M3 is in [threads.md](components/threads.md#implementation-plan-for-m3)." | His words, 28 Oct (night): "keychain postpone i will pick it up myself when it is time" (`:1345`); requirements §11 and connector.md CN-10 already say so. |

## MVP 3 scope (`mvp3/scope.md`)

| ID | Row | Proposed text | Why, and the source |
|---|---|---|---|
| AM-9 | A3-4 (`:253`), now "… and none anchored only to unchanged ones; the bulk decision carries the unchanged and moved ones forward" | "The change set lists documents and segments with a text diff; unchanged documents keep their `ID @ version`. For each changed document the impact report lists all its results, those anchored to unchanged segments too, so the bulk decision can carry them forward; a document the change leaves untouched lists none. Each changed or removed one ends in a recorded decision." | The row contradicts itself and M3-3 (S3-3, `:221`: unchanged and moved anchors are carried forward by one bulk decision). The code and its test do what the proposal says (`server/tests/mvp3/content_steps.py:361`). J-04 also cites RT-6; no RT-6 exists in the repository. |
| AM-10 | A3-10 (`:259`), now "Nothing in the server, connector or web app names RG or ResearchSpace" | "Nothing in the server, connector or web app names RG; it lives in seeds and configuration. ResearchSpace is an optional integration behind module D's one adapter, switched on per project in its settings." | His F5, 26 Oct: one ResearchSpace per installation, a project switches publishing on ([decisions-frontend.md F5](decisions-frontend.md)). That puts ResearchSpace publishing into the product. |
