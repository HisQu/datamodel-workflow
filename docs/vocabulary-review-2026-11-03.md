# Vocabulary review (3 Nov 2026)

Requested by Johannes on 3 Nov, 16:16 (his words in
[sources](sources/johannes-intent-2026-10-27-frontend.md), section "A review of the vocabulary"):

> "Workflow for example is often ambigue and would be better named Process Schema, that way we also don't get anyone
> confused who wants to run that, because instead they run a Durchlauf or Run of a process schema which makes more sense"

A gpt-6.1-sol helper did the review read-only, at v2 `1c1251635`. The table below is its report, condensed by the
companion; every count and source comes from the report. Its decisions are put to Johannes in chat and recorded at
the end of this file.

**Basis.** 90 translation files, 4,236 keys per language, 38 help pages, 158 declared `dmwp` terms (10 with preferred
display labels). Counts are key pairs that show the term (exposure), not proven defects. Order is by expected user
impact, a judgement.

**The ontology already separates plan and execution.** `dmwp:Workflow` is a versioned plan (`p-plan:Plan`,
`wfdesc:Workflow`); `StepDefinition` is reusable; `WorkflowStep` is a placement. There is no `dmwp:Run` or
`dmwp:Thread` class: executions are PROV/P-Plan activities. A new display word is a new `skos:prefLabel`; IRIs and
stored identifiers stay (F129). "Process schema" is his wording; BPMN, P-Plan, PROV, wfdesc and CWL support the
plan/execution split but do not name it so. "Process definition / Prozessdefinition" is the standards-closer
alternative.

| # | Term EN / DE | Exposure | Ambiguity | Proposed EN / DE (alternative) | Already decided |
|---|---|---|---|---|---|
| 1 | Workflow / Workflow | 131 keys; 12–13 help pages | the schema and the work done with it | **Process schema / Prozessschema**; execution **Run / Durchlauf** (Process definition / Prozessdefinition) | his 3 Nov proposal; Run/Durchlauf is F129 |
| 2 | Review, check / Prüfung, Review | 153 keys | "Prüfung" is a person's assessment and an automated test | Review / Review for people; Check / Prüfung for automated tests (Assessment / Begutachtung) | F145 requires the split; words open |
| 3 | OK, approve, merge / OK, freigeben, übernehmen | 31 keys | a mark, an approval and applying the change all read as "yes" | Mark as reviewed / Als gesichtet markieren; Approve / Änderungssatz freigeben; Merge / Änderungssatz übernehmen (No objection / Kein Einwand) | F145 names the collision |
| 4 | Live, saved / Live, gespeichert | 7 keys | "saved" reads as persistence; every Run is saved | Runs on ‹PC› / Läuft auf ‹PC›; Not connected / Nicht verbunden | F55, IM |
| 5 | Host, take over / Host, übernehmen | 40 keys | person or computer; "übernehmen" also means merge | Runs on ‹person›'s PC / Läuft auf dem PC von ‹Person›; Run on my PC / Auf meinem PC ausführen | F55, IM |
| 6 | Route, connector, connection | 127 keys | where the agent runs, how an LLM is reached, a linked account | LLM route / LLM-Route; DMW Connector; GitHub connection / GitHub-Verbindung | LLM route decided (V) |
| 7 | Batch / Lauf, Läufe | 5 keys + help | "Lauf" next to "Durchlauf" | Batch / Stapelverarbeitung; each member a Run / Durchlauf (Run on many documents / Auf viele Dokumente anwenden) | open |
| 8 | Step / Schritt (definition, placement, execution) | 206 keys | three things called step | Step / Schritt on cards; Step definition / Schrittdefinition; Process-schema step / Prozessschemaschritt; Step execution / Schrittausführung | V, IM; only the compound changes |
| 9 | Statements, instance data, knowledge data | 59 keys | produced statements, their result, the store | Statements / Aussagen, Proposed / Accepted; Knowledge data / Wissensdaten for the collection | V23 |
| 10 | Release, publish, export | 55 keys | freezing, publishing online and downloading; "Anfrage" vs "Auftrag" | Data release / Datenveröffentlichung; Publish to ResearchSpace / In ResearchSpace veröffentlichen; Download / Herunterladen; Release request / Veröffentlichungsanfrage | meanings in glossary; words open |
| 11 | Workflow exports / Workflow-Exporte | 8 keys | sounds like downloading data | Outputs / Ausgaben des Prozessschemas (Exposed outputs / Bereitgestellte Ausgaben) | V1 (inputs/outputs) |
| 12 | Review unit, item / Einheit, Element | 21 keys | container vs content | Review section / Review-Abschnitt; Item / Element stays | F145 |
| 13 | Conversation / Gespräch (review overview) | 3 keys | not a conversation | Review overview / Review-Übersicht | F145 |
| 14 | Check as finding level / Prüfen | 17 keys | an operation and a severity | Needs inspection / Bitte ansehen; Check result / Prüfergebnis | F145, IM |
| 15 | IDs shown as names | 2 keys | partial user ID, project ID as a name | Unknown person / Unbekannte Person; Unavailable project / Nicht verfügbares Projekt; ID in details | IM P-F |
| 16 | Step keys, `key.part` addresses | 16 keys | internal keys instead of names | Step name → output label | IM P-F, V1, V22 |
| 17 | Internal kinds, untranslated kind labels | 5 confirmed | English category words in German | translated class labels | V23, IM |
| 18 | Run without a schema | 3 keys + help | free Runs exist | Run / Durchlauf; With / Without process schema (Free run / Freier Durchlauf) | F129 |
| 19 | Content version, source version, snapshot / Stand | 29 keys | "snapshot" unscoped | keep Inhaltsversion, Quellversion; Datenmodell-Snapshot only for the closure | D21 |
| 20 | Entry / Eintrag | 22 keys | source unit and Run log event | Document or segment; Run entry / Durchlauf-Eintrag | IM P-E |
| 21 | Role / Rolle | 13 keys | data role, step role, permissions, hosting | Project data role / Projektdatenrolle; Step role / Schrittrolle; Permissions / Berechtigungen | V3 |
| 22 | Slot, parameter, input | 12 keys | input connection and spare capacity | Input / Eingabe; Input source / Eingabequelle; Tool parameter / Werkzeugparameter; Available capacity / Freie Kapazität | V1, V2 |
| 23 | Pipeline, main, input / Ablauf, Hauptablauf | 5+ keys | EN/DE differ; "input" value vs step | Main sequence / Hauptablauf; Input preparation / Eingabevorbereitung | F59 (layout only) |
| 24 | Module / Modul | 17 keys | ontology file vs project/library | Ontology module / Ontologiemodul; Project or library / Projekt oder Bibliothek | ontology prefLabel, V23 |
| 25 | Capability overrides | 23 keys | three German nouns | Capability corrections / Fähigkeitskorrekturen (Fähigkeitsüberschreibungen) | F39; prefLabel deliberate |
| 26 | Head, main, base version | 16 keys | Git words leak ("nicht auf main") | Current version / Aktueller Stand; Base version / Ausgangsversion | IM P-F |
| 27 | Human / Mensch (step kind picker) | 4 keys | picker says Mensch, rest says Personenschritt | Person / Person; Person step / Personenschritt | F95, prefLabel |
| 28 | Selector, source scope | 11 keys | mechanism vs selection; two German names | Source selection / Quellenauswahl; Selection rule / Auswahlregel | glossary: proposed |
| 29 | Fork, derived Workflow / Fork, Abzweigung | 35 keys | Run fork vs derived definition; help says Abzweigung | Fork / Fork for Runs; Derived process schema / Abgeleitetes Prozessschema | F58, F33 |
| 30 | Turn / Zug, Turn | 38 keys | Zug vs Turn; unit vs step or Run | Agent turn / Agentenzug, consistently (Agentenaktion) | V6 |

**Knock-ons of row 1** (a semantic pass, not search-and-replace):
- Workflows → Prozessschemata.
- Workflow graph → Prozessschema-Graph, distinct from the Run graph (F131).
- Run this Workflow → Durchlauf starten.
- Sub-workflow → Teilprozessschema (Teilprozess).
- Workflow wechseln → Prozessschema wechseln.
- Als Workflow speichern → Prozessschema aus diesem Durchlauf erstellen / vorschlagen.
- Derived Workflow → Abgeleitetes Prozessschema, versus updating this one.
- Workflow step → Prozessschemaschritt only where the placement needs its full name.
- Execution notices describe the Run, not the schema.
- The ontology's Workflow class, its six purpose subclasses, WorkflowStep and bindsWorkflow get new labels.
- Help, glossary and the intent map follow. IRIs, routes and stored identifiers stay.

**Checked and fine, or minor:**
- Bare "model": 0 left (D21 holds).
- "Thread": 0 on screen.
- Shapes graph: kept (V23).
- Competency question: substantiated.
- Provenance: Herkunft vs Provenienz, choose one.
- Compaction: Kürzung vs Kontextverdichtung, check which mechanism each means.
- Memory modes: German help shows setting values.
- Major/Minor/Patch: English in both languages.
- `dmw_tools_only`, `convert_text_documents`: shown in help.
- 4 English fragments in German: "running…", "unchanged", "Before", "After".

**Contradiction to fix regardless.** Help (`frontend/src/features/help/content/en/reviews.md:37` and German) says a
failing check does not block. `dmwp:ReviewChangeSetResponse`'s scope note and the merge error say logically
inconsistent heads and new shape violations are refused. The help must separate advisory findings, checks that
could not run, and hard blockers. This is a documented-contract contradiction; the merge path was not executed.

## His decisions (3 Nov, 16:43)

Verbatim in the sources file.
- **Decided, as recommended:**
  1. Prozessschema / Process schema, with Durchlauf / Run, and its knock-ons.
  2. Review (people) vs Prüfung (automated checks).
  3. Als gesichtet markieren / Änderungssatz freigeben / Änderungssatz übernehmen.
  4. Stapelverarbeitung, whose members are Durchläufe.
  5. Datenveröffentlichung, In ResearchSpace veröffentlichen, Herunterladen, Veröffentlichungsanfrage.
  8. Rows 4–6 and 8–30 and the minor findings, as recommended.
- **Decided at 16:51:**
  - 6: "Workflow-Exporte" → **Ergebnisse des Prozessschemas / Ergebnis hinzufügen** (results a nested schema hands
    back to the one using it). "A is fine then".
  - 7: no change; the current Zug/Turn wording stays. "I think the current wording suffices no?"
- **Plain-English pass:** the help, glossary and onboarding texts go to Lotta's review and PR.

**Owner and level.** Johannes chooses the user vocabulary; the process ontology owns concept labels (prefLabel);
generic controls belong in i18n; help follows both, through the existing term-word service. No second terminology
dictionary.
