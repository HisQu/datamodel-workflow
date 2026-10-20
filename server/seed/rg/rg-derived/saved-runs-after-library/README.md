# Saved runs of the RG campaign, waiting for the library

The RG campaign's example runs of 2026-10-20 ([docs/demo/rg/campaign.md](../../../../../docs/demo/rg/campaign.md)),
recorded on a local stack with Codex (`gpt-6.1-sol` through codex-acp 2.2.2) on the reviewed
corpus update to HisQu/RG_data `335bd2dc`. Like `../saved-runs/`, each file is a whole
Thread with the change sets it made (`dmw-saved-run-export`); they contain RG text, so they
live here in `rg-derived/`.

**The seed does not load them yet.** `seed.json` names `rg-derived/saved-runs`, not this
folder. Each run ran on generic process items that the campaign authored in the app (the
Workflow with the term-candidates step, the binding-driven prompts and steps, the
reuse-first skill). Importing a run needs those exact versions, and the RG seed must not
hold copies of generic items (ADR-0021: a library, with RG keeping only its bindings). So
these files wait until the library (lane B) brings the generic versions; then they move
into `../saved-runs/`, with the replays listed below.

| File | Thread | Change sets it carries |
|---|---|---|
| `03-modelling-rg3-10300058.json` | annotate, review, term candidates, model RG 3 10300058 | the merged modelling change set (ProvisionMandate, Petition, Death, Dispensation, NobleOrigin, Vacancy, `stringInRG`, `hasDatingEvidence`) |
| `04-modelling-rg5-10500240.json` | the same for RG 5 10500240 | a scrapped first proposal (same base as 03, finding RGC-19) and the merged one (AcademicQualification, BeneficeHolding, BeneficeIncompatibility, BirthImpediment, Concession) |
| `05-modelling-rg7-10700441.json` | RG 7 10700441 | scrapped first proposal; merged (Litigation, Resignation, DeceasedStatus, ProspectiveVacancy, UnlawfulBeneficeHolding, RenewedProvision as `RenewedProvisionMatter`) |
| `06-modelling-rg9-10905046.json` | RG 9 10905046 | scrapped first proposal; merged (BeneficeAcceptance, ExpectativeEntitlement, LetterExpedition, ProvisionSiNeutri as `ProvisionSiNeutriMatter`) |
| `07-extraction-rg8-10801796.json` | Extraction mode on RG 8 10801796 | none (knowledge data) |
| `08-competency-questions.json` | Draft competency questions | the merged question on dating fragments |

Scrapped proposals replay as scrapped, with their reason (`ReplayedChangeSet.scrapped`).

**Not in these files, to replay in this order with them** (curator change sets made
outside a Thread, or by a turn's completion):

1. After 06: the curator's rename `RenewedProvisionMatter` → `RenewedProvision` and
   `ProvisionSiNeutriMatter` → `ProvisionSiNeutri` (recorded change set
   `01a1597f-765e-73a1-9b0e-563eb99c05b0`), which also re-pins the starter set.
2. The four reviewed annotation sets (`Annotations of <key>, from step annotate`) and the
   starter example set "Starter examples: modelling".

The withdrawal of the historical run on RG 6 10600302 is not needed on a fresh load: that
run is no longer in the seed.

**Authoring runs, not exported** (their change sets are generic items, so a saved run of them
would copy generic items into the RG seed): Task 0 (reuse-first `dmw-authoring`, Process
modelling conventions), the first task (binding-driven prompts and steps, Corpus
description, Term properties, guideline renderer and coverage check), the importer
("Update the corpus from document records") and the matcher ("Find term candidates").
They belong in the library's history when lane B exports the generic items.
