# ADR-0041: A run of a Workflow is a "Run" ("Durchlauf"); "Workflow" names the template

- Status: Accepted by Johannes, 30 Oct 2026, about 20:20, answering WD-6 ("Workflow" and "Run" / "Lauf"): "But yes
  let's do that i believe its correct, i like Durchlauf in german more"
  ([his words](../sources/johannes-intent-2026-10-26.md), the 30 Oct 20:20 entry, recorded in `27b6e4047`).
  Before that, 14:20: "a thread is still a workflow run. It is then though derived from other workflows if you swap and
  change steps in the middle. And in the end a thread could still be saved as a workflow"; and he asked for
  "industry standard terms from establish vocabularies and ontologies".
- Amended by Johannes, 3 Nov 2026, 16:43, decision 1 of the vocabulary review
  ([the review](../vocabulary-review-2026-11-03.md), his words in
  [sources](../sources/johannes-intent-2026-10-27-frontend.md), "A review of the vocabulary"): on screen, in help and
  in the ontology's display words the template is a **process schema** ("Prozessschema"), not a "Workflow". Run and
  Durchlauf stay. Decision 1's third bullet and "Save as Workflow" in decision 2 are superseded; the API, code, stored
  data and IRIs still keep "workflow" (decision 3 applies to it too). The screen-wording check rejects "Workflow" as
  it rejects "Thread".
- Date: 2026-10-30
- Decider: Johannes
- Requirements: FR-THREAD-*, FR-WF-*; intent map IM-THREADS, IM-THREAD, IM-SHELL; WD-5's vocabulary audit
  (`.local/ux-review/vocabulary-audit/report.md`, "Naming Workflow and Thread", VA-03).

## Context

The UI calls a run of a Workflow a "Thread", and Johannes found that it doesn't signal that a Thread is a run of a
Workflow, nor that a Workflow is the template (11:35). The audit's option B ("Workflow-Vorlage", "Workflow-Lauf",
"Arbeitssitzung") was too long for him (14:20). Leading tools name the pair definition and run: GitHub's workflow and
workflow run, Airflow's DAG and DAG run, n8n's workflow and execution, Temporal's definition and execution. PROV-O
and P-Plan keep the plan (an entity) apart from its execution (an activity).

## Decision

1. **On screen, in help and in user-facing docs:**
   - a Thread is a **Run** in English and a **Durchlauf** in German, with plurals "Runs" and "Durchläufe";
   - "New Thread" becomes "New run" ("Neuer Durchlauf");
   - "Workflow" stays the name of the template in both languages.
2. **A Run may follow several Workflows.** Switching (ADR-0040) and editing steps mid-way are still one Run.
   "Save as Workflow" stays and names the result a Workflow.
3. **The API, code, stored data and IRIs keep "thread".** The routes `/threads`, `ThreadId`, the Mongo collections
   and `dmwp:ThreadSession` don't change. This is a wording decision, not a model change.
4. **The process ontology** changes labels, definitions and notes that say "Thread" to "run" and "Durchlauf". The
   IRIs and the semantics stay, so it is a patch release of `dmw-process.ttl`.
5. **One word per thing (P-E):** a person's screen never says "Thread" again. A check keeps it so: the screen-wording
   check gains the term, as a ratchet with no baseline.

## Consequences

- One label sweep: locales EN and DE, help articles and the glossary, the intent map's journeys, and user-facing docs.
  Historical records (`docs/sources`, ADRs before this one, research notes) keep their words.
- "Run" also appears in actions ("Run step", "Run all"). In German those stay "Ausführen", so "Durchlauf" names only
  the thing. In English, the action verb and the noun share a word, as in GitHub's "Re-run workflow".
- Tab titles, the sidebar heading, the pinned inbox (SH-1) and the new-tab menu use the new words.
