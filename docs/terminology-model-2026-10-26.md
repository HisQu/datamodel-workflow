# "Model" in the UI: data model or LLM (2026-10-26)

Johannes, on the capability overrides page (2026-10-26): "i also dislike the overuse of the
term model: Model of what. We have the datamodels, we have the LLMs we need to make those
distinct, else it gets very confusing very fast, each model text in the UI should be checked
for its semantics and context".

## Terms used

The orchestrator's default, then Johannes (D15, 2026-10-26): "Datenmodell, KI Modell is ok
but maybe better just LLM because its a term people know and there might be other AI
models ...". So LLMs are "LLM" in both languages, and the tool texts, whose models are
embedding models and never LLMs, say "embedding model" (Q-model-5). Where the thing is an
agent (Claude Code, Codex), the text says "agent".

| Meaning | English | German |
|---|---|---|
| The ontology, shapes, labels and questions DMW versions (model change, ontology module, its terms) | data model | Datenmodell |
| A version of all project content: data model, Workflows, steps, prompts, artifacts ("model version" before) | content version | Inhaltsversion |
| An LLM: what an agent or API route runs, its capabilities, context window, provider | LLM | LLM ("das LLM") |
| The model a tool uses: none, or an embedding model (a tool never writes text with an LLM) | embedding model | Embedding-Modell |

Where the text already makes the meaning plain, the short form stays. Examples are a label
under a field called "LLM", or "the agent's default model". A bare "model" whose
meaning has to be guessed is gone from the areas listed below. The provider of an LLM is
"LLM provider" / "LLM-Anbieter" in the two error texts that said "model provider".

"Content version" / "Inhaltsversion" was already the UI's word for the same thing (the
provenance panel, the capability overrides and step forms). Johannes accepted it (D21,
Q-model-1).

To swap a term later, search for "data model", "Datenmodell", "content version",
"Inhaltsversion", "LLM", "LLM provider", "LLM-Anbieter" and "embedding model". No i18n key, code identifier, API field, stored value or seed item was renamed.

## Counts

| Area | Data model: changed / kept | Content version: changed | LLM or agent: changed / kept | Embedding model (tools): changed / kept | Ambiguous (kept, question below) | Other (kept) |
|---|---|---|---|---|---|---|
| Web app locale keys (en + de) | 8 / 1 | 8 | 20 / 11 | 5 / 3 | 1 | 0 |
| Web app guide (`frontend/public/guide`) | 21 / 0 | 2 | 4 / 0 | 0 / 0 | 0 | 3 rows |
| Web app hard-coded strings | 0 / 0 | 0 | 0 / 1 | 0 / 0 | 0 | 1 row |
| Server messages users see | 9 / 0 | 7 | 5 / 2 | 0 / 3 | 0 | 6 |
| Connector CLI, consent page, turn errors | 0 / 0 | 0 | 2 / 11 | 5 / 3 | 0 | 0 |
| ResearchSpace pages | 3 / 3 | 0 | 0 / 0 | 0 / 0 | 0 | 0 |
| **Total** | **41 / 4** | **17** | **31 / 25** | **10 / 9** | **1** | |

Not changed, listed as proposals: 34 seed item names and descriptions (section 8), and 9
agent-facing texts plus the OpenAPI descriptions (section 7).

## 1. Web app locale keys

Old and new text per key, English first, German after "de:". "en kept" means the English
had no "model" in it and only the German changed. German texts I rewrote have their source
hash recorded (`npm run i18n:stale -- --accept <key>`), so they are not stale. The
`workflows.context.*` keys and `workflows.node.fromModelVersion` had no German translation
yet; their German copy follows the new English and they stay untranslated. Stale count
went from 58 to 56 (the two `ontologyViewer` keys), untranslated stays at 456.

| Key | Old | Class | New |
|---|---|---|---|
| `authoring.capabilities.entriesHint` | Each matches agents by their own name, or APIs by their host, and models by ID; * matches anything, and an agent's default model only with *.<br>de: Jede trifft Agenten über ihren eigenen Namen oder APIs über ihren Host und Modelle über die ID; * trifft alles, das Standardmodell eines Agenten nur mit *. | LLM | Each matches agents by their own name, or APIs by their host, and LLMs by ID; * matches anything, and an agent's default model only with *.<br>de: Jede trifft Agenten über ihren eigenen Namen oder APIs über ihren Host und LLMs über die ID; * trifft alles, das Standardmodell eines Agenten nur mit *. |
| `authoring.capabilities.intro` | What your team asserts about models: capabilities their providers do not report, or judgements such as "not good enough for reasoning steps here". Overrides come first when DMW matches a step to a model, and every Thread records the version it relied on.<br>de: Was Ihr Team über Modelle festhält: Fähigkeiten, die die Anbieter nicht melden, oder Urteile wie „für Reasoning-Schritte hier nicht gut genug“. Overrides gehen vor, wenn DMW einem Schritt ein Modell zuordnet, und jeder Thread hält die Version fest, auf die er sich stützte. | LLM | What your team asserts about LLMs: capabilities their providers do not report, or judgements such as "not good enough for reasoning steps here". Overrides come first when DMW matches a step to an LLM, and every Thread records the override version it relied on.<br>de: Was Ihr Team über LLMs festhält: Fähigkeiten, die die Anbieter nicht melden, oder Urteile wie „für Reasoning-Schritte hier nicht gut genug“. Overrides gehen vor, wenn DMW einem Schritt ein LLM zuordnet, und jeder Thread hält die Version der Overrides fest, auf die er sich stützte. |
| `authoring.capabilities.modelMatch` | Model ID (glob)<br>de: Modell-ID (Glob) | LLM | LLM ID (glob)<br>de: LLM-ID (Glob) |
| `authoring.step.agent.destinations.content_change_set` | to a content change set (modelling)<br>de: in ein Änderungspaket (Modellierung) | data model | to a content change set (data modelling)<br>de: in ein Änderungspaket (Datenmodellierung) |
| `batches.start.connectorHint` | Every model call runs on your connector. If it goes offline, the batch pauses and resumes when it is back; finished calls are never repeated.<br>de: Jeder Modellaufruf läuft auf deinem Connector. Geht er offline, pausiert der Lauf und setzt fort, sobald er zurück ist; fertige Aufrufe werden nie wiederholt. | LLM | Every LLM call runs on your connector. If it goes offline, the batch pauses and resumes when it is back; finished calls are never repeated.<br>de: Jeder LLM-Aufruf läuft auf deinem Connector. Geht er offline, pausiert der Lauf und setzt fort, sobald er zurück ist; fertige Aufrufe werden nie wiederholt. |
| `connectors.routes.models` | Models<br>de: Modelle | LLM | LLMs<br>de: LLMs |
| `data.provenance.recordedOnly` | Every value here was recorded by DMW when it happened; none comes from what the model wrote.<br>de: Jeder Wert hier wurde von DMW aufgezeichnet, als es geschah; keiner stammt aus dem Text des Modells. | LLM | Every value here was recorded by DMW when it happened; none comes from what the LLM wrote.<br>de: Jeder Wert hier wurde von DMW aufgezeichnet, als es geschah; keiner stammt aus dem Text des LLM. |
| `data.provenance.rows.model` | Model<br>de: Modell | LLM | LLM<br>de: LLM |
| `errors.problem.capability_mismatch.message` | The chosen model lacks what the step needs. Choose another agent or model for this Thread.<br>de: Dem gewählten Modell fehlt, was der Schritt braucht. Wählen Sie für diesen Thread einen anderen Agenten oder ein anderes Modell. | LLM | The chosen LLM lacks what the step needs. Choose another agent or LLM for this Thread.<br>de: Dem gewählten LLM fehlt, was der Schritt braucht. Wählen Sie für diesen Thread einen anderen Agenten oder ein anderes LLM. |
| `errors.problem.capability_mismatch.title` | The model cannot do this step<br>de: Das Modell kann diesen Schritt nicht | LLM | The LLM cannot do this step<br>de: Das LLM kann diesen Schritt nicht |
| `errors.problem.context_limit_exceeded.message` | The step's input is larger than the model can take. Narrow the step's input or choose a model with a larger context.<br>de: Die Eingabe des Schritts ist größer, als das Modell aufnehmen kann. Grenzen Sie die Eingabe ein oder wählen Sie ein Modell mit größerem Kontext. | LLM | The step's input is larger than the LLM can take. Narrow the step's input or choose an LLM with a larger context.<br>de: Die Eingabe des Schritts ist größer, als das LLM aufnehmen kann. Grenzen Sie die Eingabe ein oder wählen Sie ein LLM mit größerem Kontext. |
| `errors.problem.model_unavailable.message` | The agent or API on the host's PC does not offer the chosen model. The host can choose another.<br>de: Der Agent oder die API auf dem PC des Hosts bietet das gewählte Modell nicht an. Der Host kann ein anderes wählen. | LLM | The agent or API on the host's PC does not offer the chosen LLM. The host can choose another.<br>de: Der Agent oder die API auf dem PC des Hosts bietet das gewählte LLM nicht an. Der Host kann ein anderes wählen. |
| `errors.problem.model_unavailable.title` | Model not available<br>de: Modell nicht verfügbar | LLM | LLM not available<br>de: LLM nicht verfügbar |
| `errors.problem.provider_rate_limited.message` | The model provider asks to slow down. Try again in a moment.<br>de: Der Modellanbieter bittet, langsamer zu machen. Versuchen Sie es gleich noch einmal. | LLM | The LLM provider asks to slow down. Try again in a moment.<br>de: Der LLM-Anbieter bittet, langsamer zu machen. Versuchen Sie es gleich noch einmal. |
| `errors.problem.provider_request_failed.message` | The model provider answered with an error. The details say what it reported.<br>de: Der Modellanbieter hat mit einem Fehler geantwortet. Die Details sagen, was er gemeldet hat. | LLM | The LLM provider answered with an error. The details say what it reported.<br>de: Der LLM-Anbieter hat mit einem Fehler geantwortet. Die Details sagen, was er gemeldet hat. |
| `landing.features.items.2.title` | Model knowledge<br>de: Wissen modellieren | data model | Build a data model<br>de: Ein Datenmodell aufbauen |
| `landing.header.subtitle` | Model knowledge from your sources, together and step by step<br>de: Wissen aus Ihren Quellen modellieren, gemeinsam und Schritt für Schritt | ambiguous | kept |
| `landing.heroCard.modelTitle` | Knowledge model<br>de: Wissensmodell | data model | Data model<br>de: Datenmodell |
| `landing.workflow.steps.2.desc` | Model classes and relations, check them against competency questions, and review every change together.<br>de: Modellieren Sie Klassen und Relationen, prüfen Sie sie mit Kompetenzfragen und begutachten Sie jede Änderung gemeinsam. | data model | kept |
| `ontologyViewer.exactReference` | Copy the exact reference of this version<br>de: Genaue Referenz dieser Modellversion | data model | en kept<br>de: Genaue Referenz dieser Version kopieren |
| `ontologyViewer.versions` | Versions<br>de: Modellversionen | data model | en kept<br>de: Versionen |
| `serverKeys.keyDetails` | …{{hint}} · {{models}} models · added {{time}}<br>de: …{{hint}} · {{models}} Modelle · hinzugefügt {{time}} | LLM | …{{hint}} · {{models}} LLMs · added {{time}}<br>de: …{{hint}} · {{models}} LLMs · hinzugefügt {{time}} |
| `threads.fork.onNewest` | Run the fork on the newest versions of the model and this Workflow<br>de: Die Abzweigung mit den neuesten Versionen des Modells und dieses Workflows ausführen | content version | Run the fork on the newest content version and the newest version of this Workflow<br>de: Die Abzweigung mit der neuesten Inhaltsversion und der neuesten Version dieses Workflows ausführen |
| `threads.header.importedExample` | Example run, recorded {{date}} with {{model}}. Nothing here runs again.<br>de: Gespeicherter Beispiellauf, aufgezeichnet am {{date}} mit {{model}}. Seine Züge liefen bei der Aufzeichnung; hier wurde nichts erneut ausgeführt. | LLM | kept |
| `threads.hosting.capabilityHint` | DMW checks per step whether the model can do what the step needs, and says so in the Thread if not.<br>de: DMW prüft je Schritt, ob das Modell kann, was der Schritt braucht, und sagt es im Thread, wenn nicht. | LLM | DMW checks per step whether the LLM can do what the step needs, and says so in the Thread if not.<br>de: DMW prüft je Schritt, ob das LLM kann, was der Schritt braucht, und sagt es im Thread, wenn nicht. |
| `threads.hosting.facts.assertHint` | Nobody has said whether this model can do the following. If your team knows, assert it in a capability override; curators review it like any change.<br>de: Niemand hat gesagt, ob dieses Modell Folgendes kann. Wenn Ihr Team es weiß, halten Sie es in einem Capability-Override fest; Kuratoren prüfen ihn wie jede Änderung. | LLM | kept |
| `threads.hosting.facts.none` | Nothing yet: neither the agent nor the provider has said what this model can do.<br>de: Noch nichts: Weder der Agent noch der Anbieter hat gesagt, was dieses Modell kann. | LLM | kept |
| `threads.hosting.facts.title_one` | What DMW knows about this model ({{count}} fact)<br>de: Was DMW über dieses Modell weiß ({{count}} Fakt) | LLM | kept |
| `threads.hosting.facts.title_other` | What DMW knows about this model ({{count}} facts)<br>de: Was DMW über dieses Modell weiß ({{count}} Fakten) | LLM | kept |
| `threads.hosting.fallback.model` | Model of the fallback route<br>de: Modell der Ausweichroute | LLM | LLM of the fallback route<br>de: LLM der Ausweichroute |
| `threads.hosting.fit.fits` | This model has what every turn of this Thread requires.<br>de: Dieses Modell kann, was jeder Turn dieses Threads verlangt. | LLM | kept |
| `threads.hosting.fit.lacksTitle` | This model cannot run every turn of this Thread<br>de: Dieses Modell kann nicht jeden Turn dieses Threads ausführen | LLM | kept |
| `threads.hosting.fit.notChecked` | DMW could not check the models now; it checks each step when it runs.<br>de: DMW konnte die Modelle gerade nicht prüfen; es prüft jeden Schritt, wenn er läuft. | LLM | DMW could not check the LLMs now; it checks each step when it runs.<br>de: DMW konnte die LLMs gerade nicht prüfen; es prüft jeden Schritt, wenn er läuft. |
| `threads.hosting.fit.unknownExplained` | Unknown means no agent, provider listing, probe or turn has said so yet. DMW does not guess: assert it in a capability override, or probe it on your PC.<br>de: Unbekannt heißt: Weder Agent noch Modellliste des Anbieters, Test oder Turn hat es bisher gesagt. DMW rät nicht: Halten Sie es in einem Capability-Override fest oder testen Sie es auf Ihrem PC. | LLM | kept |
| `threads.hosting.model` | Model<br>de: Modell | LLM | LLM<br>de: LLM |
| `threads.output.instanceData_one` | {{count}} statement of instance data about {{document}} against the model {{model}}<br>de: {{count}} Aussage der Instanzdaten zu {{document}} nach dem Modell {{model}} | data model | {{count}} statement of instance data about {{document}} against the data model {{model}}<br>de: {{count}} Aussage der Instanzdaten zu {{document}} nach dem Datenmodell {{model}} |
| `threads.output.instanceData_other` | {{count}} statements of instance data about {{document}} against the model {{model}}<br>de: {{count}} Aussagen der Instanzdaten zu {{document}} nach dem Modell {{model}} | data model | {{count}} statements of instance data about {{document}} against the data model {{model}}<br>de: {{count}} Aussagen der Instanzdaten zu {{document}} nach dem Datenmodell {{model}} |
| `threads.start.loadingVersions` | Loading model versions…<br>de: Modellversionen werden geladen … | content version | Loading content versions…<br>de: Inhaltsversionen werden geladen … |
| `threads.start.modelVersion` | Model version<br>de: Modellversion | content version | Content version<br>de: Inhaltsversion |
| `threads.start.noVersionBody` | A Thread works on an exact version of the project's model. This project has none yet; one is made with the first change set.<br>de: Ein Thread arbeitet auf einer genauen Version des Projektmodells. Dieses Projekt hat noch keine; sie entsteht mit dem ersten Änderungssatz. | content version | A Thread works on an exact content version of the project. This project has none yet; one is made with the first change set.<br>de: Ein Thread arbeitet auf einer genauen Inhaltsversion des Projekts. Dieses Projekt hat noch keine; sie entsteht mit dem ersten Änderungssatz. |
| `threads.start.noVersionTitle` | No model version yet<br>de: Noch keine Modellversion | content version | No content version yet<br>de: Noch keine Inhaltsversion |
| `threads.start.noWorkflows` | This model version has no Workflows.<br>de: Diese Modellversion hat keine Workflows. | content version | This content version has no Workflows.<br>de: Diese Inhaltsversion hat keine Workflows. |
| `threads.toolTurn.modelUse` | Model use<br>de: Modellnutzung | embedding model (tool) | Embedding model use<br>de: Embedding-Modell-Nutzung |
| `threads.turn.agentRoute` | agent {{agent}}, {{model}}<br>de: Agent {{agent}}, {{model}} | LLM | kept |
| `threads.turn.apiRoute` | API {{route}}, {{model}}<br>de: API {{route}}, {{model}} | LLM | kept |
| `threads.turn.defaultModel` | the agent's default model<br>de: Standardmodell des Agenten | LLM | kept |
| `threads.versions.contentVersion` | Model version<br>de: Modellversion | content version | Content version<br>de: Inhaltsversion |
| `workflows.context.accessHelp.file` | The tool reads the file itself; nothing enters a model's context.<br>de: The tool reads the file itself; nothing enters a model's context. | LLM | The tool reads the file itself; nothing enters an LLM's context.<br>de: The tool reads the file itself; nothing enters an LLM's context. |
| `workflows.context.card.model.none` | no model<br>de: no model | embedding model (tool) | no embedding model<br>de: no embedding model |
| `workflows.context.card.model.unknown` | model use unknown<br>de: model use unknown | embedding model (tool) | embedding model use unknown<br>de: embedding model use unknown |
| `workflows.context.card.tool` | {{model}} · {{seconds}} s<br>de: {{model}} · {{seconds}} s | embedding model (tool) | kept |
| `workflows.context.card.toolNoTimeout` | {{model}}<br>de: {{model}} | embedding model (tool) | kept |
| `workflows.context.resources.model` | Model<br>de: Model | data model | Data model<br>de: Data model |
| `workflows.context.tool.model.embedding` | Local embedding model {{model}}.<br>de: Local embedding model {{model}}. | embedding model (tool) | kept |
| `workflows.context.tool.model.none` | No model.<br>de: No model. | embedding model (tool) | No embedding model.<br>de: No embedding model. |
| `workflows.context.tool.model.unknown` | Model use unknown.<br>de: Model use unknown. | embedding model (tool) | Embedding model use unknown.<br>de: Embedding model use unknown. |
| `workflows.node.fromModelVersion` | From the model version<br>de: From the model version | content version | From the content version<br>de: From the content version |

Notes:

- `authoring.capabilities.intro` also said "every Thread records the version it relied
  on" right after "model", which reads as a model version. It now says "override
  version".
- `ontologyViewer.exactReference` and `ontologyViewer.versions` had German "Modellversion"
  where the English says only "version". The German now says "Version" too.
- `threads.hosting.facts.*` and `threads.hosting.fit.fits`/`lacksTitle` sit right under the
  field now called "LLM" and keep "this model". `fit.notChecked` and `capabilityHint`
  do not, and say "LLM".
- `threads.turn.*`, `threads.header.importedExample` and `workflows.context.card.tool*`
  only insert a value such as "agent Codex, gpt-…"; nothing to change.

## 2. Web app guide (`frontend/public/guide`, English only)

| File | Old | Class | New |
|---|---|---|---|
| glossary.html (Agent) | An AI model, such as Claude Code or Codex, that works in a Thread. It reads documents and the model through DMW's tools | agent (Claude Code and Codex are agents, not models) and data model | An AI agent, such as Claude Code or Codex, … reads documents and the data model through DMW's tools |
| glossary.html (Change set) | a change to the model | data model | a change to the data model |
| glossary.html (Checks) | whether the model contradicts itself | data model | whether the data model contradicts itself |
| glossary.html (Possible duplicate) | one the model already has | data model | one the data model already has |
| glossary.html (term heading) | Datamodel, ontology, term | data model | Data model, ontology, term |
| glossary.html (Fork) | newer versions of the model and the Workflow | content version | with a newer content version and Workflow version |
| glossary.html (Capability override) | A fact your team states about a model | LLM | … about an LLM |
| glossary.html (Provenance) | which model and who reviewed it | LLM | which LLM and who reviewed it |
| glossary.html (Project) | its datamodel and the Workflows | data model | its data model and the Workflows |
| index.html | Propose a change to the model | data model | Propose a change to the data model |
| index.html | annotations, model changes, questions | data model | annotations, data model changes, questions |
| index.html | documents into a datamodel | data model | documents into a data model |
| lesson-1.html | Details shows the model, its usage and cost | LLM | Details shows the LLM, its usage and cost |
| lesson-1.html | datamodel and the team's Workflows | data model | data model and the team's Workflows |
| lesson-2.html | a new part of the model | data model | a new part of the data model |
| lesson-2.html | When an agent proposes model changes | data model | … proposes data model changes |
| lesson-2.html | whether the model contradicts itself | data model | whether the data model contradicts itself |
| lesson-2.html (caption) | the model has a gap | data model | the data model has a gap |
| lesson-2.html | one the model already has | data model | one the data model already has |
| lesson-2.html | the reasoning stays with the model | data model | … stays with the data model |
| lesson-2.html | browse the model as it was then | data model | browse the data model as it was then |
| lesson-3.html | reviewed like the model | data model | reviewed like the data model |
| lesson-3.html | looks up the terms of the model | data model | looks up the terms of the data model |
| lesson-3.html | which question the model cannot answer yet | data model | which question the data model cannot answer yet |
| lesson-3.html | the model or the data does not yet say | data model | the data model or the instance data does not yet say |
| lesson-3.html | Run the fork on the newest versions of the model and this Workflow | content version | Run the fork on the newest content version and the newest version of this Workflow (the UI label) |
| lesson-3.html (summary) | which ones the model cannot answer yet | data model | which ones the data model cannot answer yet |
| all pages | lesson title "Modelling and review" | other (the activity) | kept |
| lesson-3.html:39, 41 | "Modelling mode: annotate and model" | other (seed Workflow name) | kept until the seed name changes (section 8) |
| lesson-1.html:144, 162; lesson-3.html:41 (alt texts) | "model version", "model" | other (describe the screenshots as taken) | kept; refresh with the next screenshots |

## 3. Web app hard-coded strings

| Where | Old | Class | New |
|---|---|---|---|
| `frontend/src/features/threads/hosting/FallbackRoutesField.tsx:86` | `${title} · ${model}` (route title and LLM ID) | LLM | kept |
| `frontend/src/features/workflows/model/processFixtures.ts:60, 73, 74` | "Propose model change", "Annotate and model", "…propose the model change it needs." | other (test fixture mirroring the seed) | kept; follows section 8 |

## 4. Server messages users see

Problem details that the web app shows under its own text (`PROBLEM_CODES_WITH_HELPFUL_DETAIL`
in `frontend/src/errors/errorDescriptions.ts`), check summaries, MCP tool errors an agent
reads and acts on, and generated change set titles.

| Where | Old | Class | New |
|---|---|---|---|
| `server/src/dmw/kernel/errors.py:255` (and its copies `schema/error-codes.schema.json:154`, `connector/src/protocol/generated/problemSpecifications.ts:55`) | Model unavailable | LLM | LLM unavailable |
| `server/src/dmw/threads/services/turns/sessions.py:121` | The chosen model lacks a capability the step requires, or it is unknown. | LLM | The chosen LLM lacks … |
| `server/src/dmw/content/process/tools.py:370` | a tool that writes text with a model is an agent step | LLM | … with an LLM … |
| `server/src/dmw/threads/preparation/step_catalogue/batch_catalogue.py:95` | Plan extraction units from frozen source vitae without calling a model. | LLM | … without calling an LLM. |
| `server/src/dmw/seeding/saved_run_command.py:57` (CLI help) | without running any model | LLM | without running any LLM |
| `server/src/dmw/threads/services/output_checks/human.py:75` | The model checks could not run; nothing was recorded. Try again. | data model | The data model checks could not run; … |
| `server/src/dmw/content/services/change_sets/instance_data.py:160` | …, never model terms. | data model | …, never data model terms. |
| `…/instance_data.py:167` | … is no class of the bound model, so nothing can have this type. | data model | … of the bound data model, … |
| `…/instance_data.py:172` | … is no property of the bound model. | data model | … of the bound data model. |
| `server/src/dmw/content/services/reviews/reviews.py:367` | The model at this head is logically inconsistent; … | data model | The data model at this head … |
| `server/src/dmw/data/checks/check_graphs.py:283` | The model, data and context graphs hold more than … | data model | The data model, instance data and context graphs hold more than … |
| `server/src/dmw/data/checks/shapes.py:52` | The model conforms to the shapes. | data model (but not always) | The checked graphs conform to the shapes. Shapes also check instance data and the process graph, so "the model" was not always true. |
| `server/src/dmw/content/services/reviews/candidates.py:154` | The target is not a term of the model the change set is based on. | data model | … of the data model … |
| `server/src/dmw/api/companion_proposals.py:223` (change set title) | Model change from ResearchSpace: {label} | data model | Data model change from ResearchSpace: {label} (new change sets only; stored titles stay) |
| `server/src/dmw/content/services/process/item_resolution.py:76, 140` | The model version has no {kind} for this selector. / … no item with this ID. | content version | The content version has … |
| `server/src/dmw/content/services/project/ontology.py:193, 286` | The model version declares no term … / has no ontology module … | content version | The content version … |
| `server/src/dmw/seeding/change_set_history.py:179` (seed CLI) | more than N model versions to order | content version | … content versions … |
| `server/src/dmw/seeding/export_command.py:67, 87` (seed CLI) | commit ID of the model version; Exported N items of model version … | content version | … content version … |
| `server/src/dmw/threads/server_keys/service.py:145` | The provider did not list models with this key | LLM | kept (provider context) |
| `server/src/dmw/threads/services/tool_turns/tool_turn_results.py:387` | another embedding model than the run named | embedding model (tool) | kept ("embedding model") |
| `server/src/dmw/threads/preparation/tool_turns.py:316` | embedding tools that run a local model from the connector's model folder | embedding model (tool) | kept |
| `server/src/dmw/content/process/tools.py:209` | an embedding tool names its model in a [model] table | embedding model (tool) | kept (names the header table) |
| `server/src/dmw/seeding/saved_runs.py:360` | `{agent} {version}, model {model_id}` (the value of `{{model}}` in `threads.header.importedExample`) | LLM | kept; follows an agent name, and is stored in recorded runs |
| `server/src/dmw/api/companion_proposals.py:204, 207, 257` | A model edit names no single module. / A model graph … / A model opening … | other (`internal_error`, never shown) | kept |
| `server/src/dmw/data/knowledge/persistence/stored_values.py:26`, `server/src/dmw/seeding/api_client.py:382, 393` | `{model.__name__}` | other (Pydantic class names) | kept |

## 5. Connector CLI, consent page and turn errors

| Where | Old | Class | New |
|---|---|---|---|
| `connector/src/tools/consent/describeTool.ts:45` (consent page and terminal question) | Model use | embedding model (tool) | Embedding model |
| `connector/src/tools/consent/autoApproval.ts:61, 64` | model use {use} is not in the rule; …, model use {use} | embedding model (tool) | model_use {use} … (the rule's configuration key) |
| `connector/src/cli/commands/statusCommand.ts:80` | What each model can do: dmw-connector capabilities list | LLM | What each LLM can do: … |
| `connector/src/turns/toolTurnAdmission.ts:39` | A tool that uses no model names a model. | embedding model (tool) | A tool that uses no embedding model names one. |
| `connector/src/turns/toolTurnAdmission.ts:48` | The model {id}@{revision} is not in this PC's model folder. … | embedding model (tool) | The embedding model … |
| `connector/src/protocol/generated/problemSpecifications.ts:55` | Model unavailable | LLM | LLM unavailable (generated from section 4) |
| `connector/src/cli/commands/capabilitiesCommand.ts:16, 66, 90, 94, 102, 104` | usage `[model]`; (every model); The agent offers no model choice.; Models: …; reports the models …; the model listing of …; N model(s) listed. | LLM | kept: every line names its agent or API route |
| `connector/src/cli/commands/keysCommand.ts:55` | model listing only; nothing is billed | LLM | kept (provider check) |
| `connector/src/cli/commands/statusCommand.ts:112` | {route}: ready, N model(s) listed | LLM | kept (route line) |
| `connector/src/routes/acp/acpTurnRoute.ts:92`, `connector/src/turns/turnAdmission.ts:49` | The agent / API route does not offer the requested model. | LLM | kept |
| `connector/src/routes/acp/agentFailure.ts:20` | longer than the model's context | LLM | kept (follows "the agent's provider") |
| `connector/src/tools/consent/describeTool.ts:32`, `connector/src/turns/toolTurnAdmission.ts:43` | a local embedding model; with a local model only | embedding model (tool) | kept |
| `connector/src/config/generated/connectorConfiguration*.ts` (config docs) | Model use approved automatically: none, or a local embedding model … | embedding model (tool) | kept; generated from the configuration schema, change there with the next config edit |

## 6. ResearchSpace pages (`tools/researchspace-config`)

| Where | Old | Class | New |
|---|---|---|---|
| `dmw_researchspace/pages.py:159` (term page button) | Propose a model change in DMW | data model | Propose a data model change in DMW |
| `dmw_researchspace/finder.py:25` (search page) | Search model labels and mention surface forms. | data model | Search data model labels and mention surface forms. |
| `README.md:11` | quotes the button | data model | quotes the new button |
| `dmw_researchspace/generate.py:57, 68, 101` (operator CLI errors) | At least one model graph is required; Model graph is absent …; Configured model graph … | data model | kept: "model graph" is the release's graph kind and the `--model-graph` option |

## 7. Agent-facing texts, not changed

An AI agent reads these, not a person in the web app. "model version" is just as ambiguous
for an LLM. Proposal: the same rename ("content version", "against the data model") in a
follow-up, with the agent prompt tests.

| Where | Old | Class | Proposal |
|---|---|---|---|
| `server/src/dmw/threads/preparation/rendering.py:241` | Instance data about document {d} against model {m}: | data model | … against the data model {m}: |
| `server/src/dmw/api/mcp/tools/model.py:64, 205`, `term_reads.py:48`, `process_discovery.py:65, 137, 207`, `process_items.py:243` (MCP tool descriptions) | … at the Thread's model version … | content version | … at the Thread's content version … |
| `server/src/dmw/api/mcp/tools/outputs.py:364` | only terms of the project's model are used | data model | … of the project's data model … |
| OpenAPI summaries and field descriptions under `server/src/dmw/api/routes/` (about 25 lines) | model version | content version | content version, with `just api-generate` |

## 8. Seed items: proposals only

Seed items are versioned process data; none was edited. Proposed wording, for a seed
change set. Verbs ("Model the entry …"), "modelling" as the activity or tag, and embedding
models ("the pinned Embedding package and model") stay.

| Seed file (`server/seed/…`) | Field | Old | Proposed |
|---|---|---|---|
| `library/items/steps/propose-the-model-change.json`, `processes/items/steps/propose-model-change.json` | name | Propose the model change | Propose the data model change |
| `annual-reports/items/steps/propose-disclosure-model.json` | name | Propose the model change for the chapter | Propose the data model change for the chapter |
| `annual-reports/items/steps/propose-seed-model.json` | name | Propose the seed model | Propose the seed data model |
| `library/items/steps/plan-the-model-change.json` | name | Plan the model change | Plan the data model change |
| `library/items/steps/plan-the-model-change.json` | description | Plan the model change in text, … | Plan the data model change in text, … |
| `library/items/workflows/modelling-mode-annotate-and-model.json`, `processes/items/workflows/annotate-and-model.json` | name | Modelling mode: annotate and model | Modelling mode: annotate and extend the data model |
| `library/items/workflows/modelling-mode-annotate-and-model.json`, `processes/items/workflows/annotate-and-model.json`, `annual-reports/prepared/workflows/find-disclosures.json` | description | … propose the model change … | … propose the data model change … |
| `library/items/steps/assess-the-result.json` | description | Assess the proposed model change and check report … | Assess the proposed data model change and check report … |
| `annual-reports/items/workflows/start-model.json` | description | Say what the model should cover; … | Say what the data model should cover; … |
| `annual-reports/items/steps/draft-competency-questions.json`, `annual-reports/items/workflows/draft-competency-questions.json`, `library/items/workflows/draft-competency-questions.json`, `processes/items/steps/draft-competency-questions.json`, `processes/items/workflows/draft-competency-questions.json` | description | Turn what the expert wants the model to answer into … | Turn what the expert wants the data model to answer into … |
| `annual-reports/items/steps/decide-links.json` | description | … which of the gathered links go into the model, … | … go into the data model, … |
| `annual-reports/items/steps/propose-links.json` | description | Write the kept links between disclosures as model statements … | … as statements in the data model's terms … |
| `annual-reports/prepared/steps/extract-disclosures.json`, `processes/items/steps/extract-knowledge.json` | description | … that a released model version can express … | … that a released content version can express … |
| `library/items/steps/extract-knowledge-from-the-entry.json` | description | … that the released model can express … | … that the released data model can express … |
| `library/items/steps/extract-instance-data-from-the-entry.json` | description | … against the pinned model, … | … against the pinned data model, … |
| `library/items/workflows/extraction-extract-instance-data.json` | description | Apply the pinned model to one entry … never changing the model. | Apply the pinned data model … never changing the data model. |
| `annual-reports/prepared/steps/find-candidate-passages.json`, `annual-reports/prepared/workflows/select-candidate-passages.json` | description | … with no model and no cost … / by a tool with no model and no cost … | … with no LLM and no cost … |
| `library/items/steps/read-the-pinned-ontology-files.json` | description | … compute each file's pin, without a model. | … without an LLM. |
| `rg/rg-derived/items/artifacts/annotations-of-*.json` (4 files) | description | … kept as the evidence its model was built from. | … the evidence its data model was built from. |
| `rg/rg-derived/items/capability-overrides/context-sizes-the-host-checked.json` | description | Claude Code and Codex do not report their models' context size, … | … their LLMs' context size, … |
| `tools/researchspace-config/reviewed-tool.py:17` (tool item header) | inputs.model_graphs description | One release model graph IRI per line. Instance graphs are never model inputs. | … Instance graphs are never data model inputs. |

Kept as they are: "Annotate the entry for modelling", "… before modelling", "few-shot
examples tagged modelling", "modelling mode", "Model the entry/chapter …" (verbs), and the
embedding tools' "Embedding package and model" / "sentence-transformers model".

## 9. Questions and Johannes's decisions

- **Q-model-1, "model version": decided (D21): content version.** A model version is a
  version of all project content: the ontology, shapes, labels and questions, and also the Workflows, steps and prompts. "Data model version"
  undersold that ("This data model version has no Workflows"), and the UI already said
  "Content version" / "Inhaltsversion" for the same thing. Every "model version" in the
  areas above now says "content version"; "data model" stays where only the ontology,
  shapes, labels and questions are meant.
- **Q-model-2, landing tagline: decided (D21): keep the tagline.** "Model knowledge from
  your sources, together and step by step" (`landing.header.subtitle`) uses "model" as a verb and is kept. The feature title
  with the same words ("Model knowledge") was ambiguous on its own (a model's knowledge?)
  and is now "Build a data model". The tagline stays as it is.
- **Q-model-3, spelling: decided (D21): "data model" everywhere.** `docs/glossary.md` said
  "Datamodel"; it now says "data model" like the UI and the guide. German stays "Datenmodell".
- **Q-model-4, "AI provider": decided (D15, D21): "LLM provider" / "LLM-Anbieter".** The
  two provider error texts say so.
- **Q-model-5, tool texts: decided (D15, D21): the precise term.** A tool's model use is
  "none" or an embedding model; a tool that writes text with an LLM is refused (it is an
  agent step). So the tool texts say "embedding model" ("Embedding model use", "no
  embedding model"), the consent page's row is "Embedding model", and auto-approval
  reasons name the configuration key `model_use`. "LLM" stays where an LLM is meant.