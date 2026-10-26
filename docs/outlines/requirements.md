# 1 · Requirements specification

Outline for sorting notes into `docs/requirements.md`. Not filled in directly.

Structure follows ISO/IEC/IEEE 29148 (software requirements), condensed. The text in
*italics* says what belongs in each section.
Candidates from v1 are listed in
[carry-over/v1-requirements-digest.md](../carry-over/v1-requirements-digest.md). Pull them
in explicitly by ID, or leave them behind.

---

## 1. Purpose and vision

*Why DMW exists, in three to five sentences. What becomes possible that wasn't before.
Who is better off.*

## 2. Scope

### 2.1 In scope

*Capabilities the system provides, as a short list.*

### 2.2 Out of scope

*Things people might expect but that DMW deliberately won't do. Each with one line on
why or who does it instead.*

### 2.3 Domain neutrality

*What must work for any corpus and research question, and what may be configured per
project. RG is the first project, not the design centre.*

## 3. Stakeholders and users

| Role | Who (example) | Goals | Technical skill | Frequency |
|---|---|---|---|---|
| | | | | |

*Include operators (people who install and run an installation) and integrators
(external owners such as the ontology team, the triplestore and model providers).*

## 4. Operating context

*Where DMW runs and what surrounds it: deployment shape (one installation per
organisation?), external systems it depends on, data it receives and sends.*

## 5. Use cases

*The end-to-end journeys, each as a numbered scenario: trigger, actor, main flow,
outcome. These drive the functional requirements below. Start with the two
operating modes: building the data model, and extracting into it.*

| ID | Use case | Primary actor | Outcome |
|---|---|---|---|
| UC-1 | | | |

## 6. Functional requirements

*Grouped by area. One requirement per row. The acceptance criterion must be observable
from outside the component.*

| ID | Requirement | Priority (must/should/may) | Acceptance criterion | Source (UC / v1 ID) | Status |
|---|---|---|---|---|---|
| FR-CORPUS-1 | | | | | draft |

*Suggested areas (rename freely): CORPUS (documents, revisions, import), MODEL
(data model, snapshots, CQs, shapes), WORKFLOW (recipes, steps, runs, batches),
REVIEW (human steps, acceptance), PROV (provenance), PUB (publication, release, export),
ACCESS (users, projects, roles), CONN (model providers, usage), UI.*

## 7. Quality requirements (non-functional)

*Use ISO/IEC 25010 as a checklist. Each requirement needs a measurable scenario:
stimulus → environment → response → measure.*

| ID | Quality | Scenario | Measure | Status |
|---|---|---|---|---|
| NFR-1 | Reproducibility | | | draft |

*Checklist: reproducibility and provenance (FAIR), correctness of scientific output,
security (secrets, isolation, authn/authz), privacy, performance and cost (tokens, CPU),
scalability (corpus size, concurrent users), reliability and recovery, deployability
(one-command install, upgrade), portability (OS, cloud/on-prem), maintainability (size,
ownership, change cost), testability, observability, accessibility, i18n (EN/DE).*

## 8. Constraints

*Fixed conditions the design must accept: licences, hosting, existing systems that
cannot change, regulatory requirements, team size and skills.*

| ID | Constraint | Reason | Status |
|---|---|---|---|
| C-1 | | | draft |

## 9. Assumptions and dependencies

*What we assume to be true and what depends on others (ontology team, GTA, triplestore,
ResearchSpace). Each assumption names how it gets checked.*

## 10. Acceptance

*How we know v2 is done: the set of end-to-end scenarios that must pass, and who signs
them off (Johannes, historians, Patrick).*

---

## Change log

| Date | Change | By |
|---|---|---|
| 2026-10-12 | Skeleton created | Claude |
