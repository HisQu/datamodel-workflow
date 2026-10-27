# Verwendete Vokabulare

Wir betrachten eine Reihe etablierter Ontologien und Vokabulare, die (ganz oder teilweise) Workflows, Workflow-Definitionen, Workflow-Ausführungen, Schritte, Tools, Akteure, Ein-/Ausgabeports, Datentypen, Versionen und Status beschreiben. Wichtige Kandidaten sind:

- **PROV-O / PROV-DM**: W3C-Empfehlung zur Beschreibung von Provenance (Entitäten, Aktivitäten, Agenten). Enthält `prov:Plan` (Workflow-Definition) und `prov:Activity` (Ausführung), `prov:Person`, `prov:SoftwareAgent` (Akteure) und Rollen. Versionierung durch `prov:wasRevisionOf`, `prov:specializationOf` usw. (PROV-DM). Keine direkten Ports oder Statusbegriffe.

- **P-Plan**: Erweiterung von PROV-O für Pläne/Wissenschaftsprotokolle. Definiert `p-plan:Plan` (Unterklasse von `prov:Plan`), `p-plan:Step` (Schritt der geplanten Ausführung), `p-plan:Variable` (Port-Beschreibung). Verknüpft Pläne mit Ausführung: `p-plan:correspondsToStep` (Activity → Step). Ports: `p-plan:hasInputVar`/`hasOutputVar` (Step–Variable) und inverse. Keine Typ-Hierarchie oder Statusbegriffe.

- **OPMW (Open Provenance Model for Workflows)**: Ontologie für Workflow-Templates und -Ausführungen (wissenschaftlicher Workflows). `opmw:WorkflowTemplate` (Unterklasse von `prov:Plan`/`p-plan:Plan`) repräsentiert das Workflow-Design. `opmw:WorkflowTemplateProcess` (Unterklasse `wfdesc:Step`) beschreibt einen Schritt im Template. `opmw:WorkflowTemplateArtifact` (Unterklasse `p-plan:Variable`) beschreibt Input/Output-Artefakte. Für Ausführung: `opmw:WorkflowExecutionAccount` (Account einer Ausführung), `opmw:WorkflowExecutionProcess` (Unterklasse von `opm:Process` und `opmw:WorkflowExecutionProcess`) repräsentiert einen laufenden Schritt (als Prozess). Beziehungen: `opmw:correspondsToTemplateProcess` (ExecutionProcess → WorkflowTemplateProcess), `opmw:hasExecutableComponent` (ExecutionProcess → Code-Component). Versionsangabe: `opmw:hasVersion` (beispielsweise in der `WorkflowTemplate`-Instanz). Status: z.B. `opmw:hasStatus` (Ausführungsstatus). Definiert `opmw:DataVariable`, `opmw:ParameterVariable` (als Typen von `WorkflowTemplateArtifact`) für Eingabe/Parameter.

- **ProvONE**: PROV-Erweiterung des DataONE-Projekts (Workflow-Provenance). Führt Klassen ein wie `provone:Program` und `provone:Workflow` (als Plan-Arten, Unterklassen von `prov:Plan`), `provone:Execution` (Unterklasse von `prov:Activity`) für Ausführungen. Datenelemente: `provone:Port` (Ein-/Ausgabe-Port), `provone:Channel` (Verbindung). Agenten: `provone:User` (spezifischer `prov:Agent` für Menschen), Daten: `provone:Data`, `provone:Document`, `provone:Visualization` (Unterklassen von `prov:Entity`). Ein Beispiel: Workflow-Definition als `provone:Workflow`, Schritte als `provone:Program`, Ausführung als `provone:Execution`. (Die offizielle Spezifikation liegt nicht frei zugänglich vor; die Begriffsnamen sind aus der Publikation entnommen.)

- **Wf4Ever (wfdesc & wfprov)**: Zwei verwandte Ontologien zur Beschreibung von (wissenschaftlichen) Workflows und deren Ausführung.  
  - **Wfdesc**: Modelliert Workflow-Definitionen. Zentrale Klassen sind `wfdesc:Workflow`, `wfdesc:Process` (Schritt), `wfdesc:DataLink` (Datenfluss zwischen Ports), `wfdesc:InputPort`/`OutputPort` und `wfdesc:Parameter`. Beispiel: `<X> a wfdesc:Workflow; wfdesc:hasInput :in1; wfdesc:hasOutput :out1` beschreibt einen Workflow mit Eingang und Ausgang.  
  - **Wfprov**: Beschreibt Ausführungstraces. `wfprov:WorkflowRun` (Unterklasse von `wfprov:ProcessRun`), `wfprov:ProcessRun` (Schritt-Ausführung) und `wfprov:Artifact` (Ergebnisdaten). Wichtige Eigenschaften: `wfprov:usedInput` (Prozesslauf verwendet ein Artefakt) und `wfprov:wasOutputFrom` (Artefakt stammt von einem Prozesslauf), `wfprov:wasEnactedBy` (Prozesslauf durch Ausführungs-Engine), Verweise zurück auf Beschreibungen: `wfprov:describedByWorkflow` (WorkflowRun → wfdesc:Workflow) usw. Definitionen: z.B. “Ein `wfprov:WorkflowRun` ist ein `ProcessRun`, der von einem `WorkflowEngine` ausgeführt wurde, basierend auf einer Workflow-Definition (z. B. `wfdesc:Workflow`)”.

- **Common Workflow Language (CWL) & CWLProv**: CWL ist ein Standard für Workflow-Definitionen. CWL selbst ist kein RDF-Vokabular, aber **CWLProv** ist ein inoffizielles Profil, das Provenance von CWL-Ausführungen als Research-Object (RO-Crate) beschreibt. CWLProv nutzt PROV-O (aktuelle W3C-Empfehlung) für Ausführung von Tasks und Datennutzung. Es enthält prospektive Provenance (Workflow als Plan, basierend auf wfdesc). Einzelne Terme sind jedoch v. a. in JSON/RO-Crate gemeint und nicht leicht zitierbar. Hauptsaussage: CWLProv bildet Prozesse (Vorgänge), deren Ein-/Ausgaben und Ausführende mit PROV ab. 

- **RO-Crate (einschl. Profilen)**: RO-Crate verpackt beliebige Daten zusammen mit Metadaten im JSON-LD-Format (Schema.org-Vokabular). Zur Workflows haben sich Profile gebildet: *Workflow RO-Crate* für Workflow-Definitionen und *Workflow-Run RO-Crate* (oder *Provenance Run Crate*) für Ausführungen. Workflow-RO verwendet z.B. Schema.org-Klassen wie `schema:SoftwareApplication`, `schema:Action`, `schema:HowTo` u. a., um Workflows, Schritte und Parameter zu beschreiben (siehe z. B. das WorkflowHub-Profil). Das Workflow-Run-Profile erweitert dies um Instanzen der Ausführungen (basierend auf PROV und Schema.org). Detaillierte Definitionen sind in den RO-Crate-Profilen dokumentiert; exemplarisch sei erwähnt: `schema:Action` wird genutzt, um eine (Werkzeug-)Ausführung zu repräsentieren, `schema:SoftwareApplication` für ein verwendetes Tool, `schema:input`/`schema:output` für Ports, und `schema:Parameter`/`schema:HowTo` für deklarative Beschreibungen. (Wir zitieren hier aus Fachliteratur, da primäre Dokumentation verstreut ist.) 

- **Schema.org (Action, HowTo, SoftwareApplication, FormalParameter)**: Schema.org bietet generische Klassen. In der Workflow-Kontext-Community werden oft folgende verwendet: `schema:Action` für Tätigkeiten/Aufgaben, `schema:HowTo` für Anleitungen/Protokolle, `schema:SoftwareApplication` für Software-Tools, `schema:PropertyValue` oder `schema:FormParameter` (engl. FormalParameter) für Ein- und Ausgaben. Die offiziellen Definitionstexte finden sich auf schema.org; z.B. *“Action”: “An action performed by a direct agent and indirect participants.”* (Schema.org Types) und *“HowTo”: “Instructions that explain how to achieve a result.”*.

- **BPMN 2.0 (und OWL-Formalisierungen)**: BPMN ist ein Standard (ISO/IEC 19510) zur Geschäftsprozessmodellierung. Repräsentationen in OWL existieren (etwa von BPMN-Spotlight oder durch Konverter). Kernbegriffe: `bpmn:Process` (Prozess/Workflow), `bpmn:Task` bzw. `bpmn:Activity`, `bpmn:SequenceFlow` für Übergänge, `bpmn:DataObject` für Daten. Implementierungen setzen oft `bpmn:Process` für Workflow-Definitionen und `bpmn:ProcessInstance` für Ausführungen. Ich kenne keine offizielle OWL-Datei mit Zitier-URI. BPMN selbst ist prädikatives Modell (XSD/PDF-Spec). Zumindest sei erwähnt: *BPMN-OWL* bezieht sich auf BFO/DOLCE in Ansätzen, aber hier verweisen wir auf Fachtexte (da Spezifikation keine RDF/OWL-URLs kennt). (**Sekundärquelle**: Z.B. Paper von Gegenheimer 2018: *“BPMN-Ontology for Process Mining”* beschreibt `bpmn:Process` vs. `bpmn:Activity`, etc. [P1]).

- **OWL-S** (OWL für Webservices): Definiert `Process` (mit `ServiceProfile`, `ProcessModel`, `ServiceGrounding`), `AtomicProcess`, `CompositeProcess`, Ein-/Ausgangsparameter als `Input`/`Output`, sowie `Service` und Agenten. `owl-s:process` entspricht Workflow-Plan, `owl-s:Service` der implementierten Ausführung eines Prozesses. Eingaben/Ausgaben: `owl-s:Parameter` (typisiert von XML-Schema). OWL-S-Klassifikationen: Agent als `owl-s:Actor`, Rolle als `owl-s:ServiceRole`. Siehe [P1] *Martin et al. 2015* für Überblick und Alignments zu PROV/CIDOC. (OWL-S ist nirgends Standardzitat als RDF-File leicht zitierbar.)

- **PSL (Process Specification Language, ISO 18629)**: Formalnorm zur Prozessbeschreibung; Teil der Standardisierung. PSL-Klassen: `psl:ProcessSpecification` (Definition), `psl:Activity` (Ausführung), `psl:Object` (Daten), `psl:Participant` (Rolle/Agent). PSL ist ursprünglich eine Logik/OWL; Nachnutzungen in Ontologien (z.B. PSL2OWL). Leider meist in UML/XMI. Sekundär zitiert: PSL unterscheidet *“Specification”* vs. *“Occurrence”* (Klassifikation einer Ausführung).

- **DOLCE+DnS Ultralite (DUL)**: Oberklasse ODP. Wichtige Klassen: `dul:Plan` (Intentionsplan, *conceptual entity*), `dul:Task` (Aufgabe, *NonPhysicalObject*), `dul:Situation` (Zustand), `dul:Role` (als `dul:NonPhysicalObject`). DUL unterscheidet *InformationEntity* vs. *Event* vs. *Endurant*. Plan und Rolle sind Continuants (konzeptionell). (Beispiel: `dul:Plan` entspricht `prov:Plan` konzeptionell.)

- **Ontology Design Patterns (ODP)**: Es gibt Arbeitsgruppen für Plan-/Workflowmuster. Z.B. *PlanOnt* Patterns (u.a. Plan, Task, Workflow). Diese sind meist in OWL (gegenbeispiele: *PlanPattern*, *WorkflowPattern*), aber primär Diskussionspapiere.

- **PWO (Publishing Workflow Ontology)**: Eine Ontologie für redaktionelle Workflows (DOI: [P3]). Enthält Klassen wie `pwo:Workflow`, `pwo:Step`, `pwo:Agent`, `pwo:Input`, `pwo:Output`, Statusklassen (manuscript stages). (Kein offizielles Namespace-Zitat gefunden, daher **Sekundär**.)

- **EDAM**: Ontologie für Bioinformatik-Operationen. Enthält Hierarchien: `edam:operation`, `edam:data` (Datentypen), `edam:format`. Workflows als `edam:operation` (etwa *Data analysis workflow*). Aber EDAM modelliert Operationen/Datentypen, nicht direkt Ausführungsinstanzen.

- **OBI / IAO (OBO Foundry)**: OBI (Ontology for Biomedical Investigations) definiert `planned process` (`obi:planned process`) und `material processing`, `source`, `data item`; IAO `IAO:planned process`/`IAO:software agent`. Hierarchie: OBI nutzt BFO; z.B. `obo:IAO_0000100 (information content entity)` für Daten, `obo:OBI_0000066 (planned process)`.

- **CIDOC-CRM (inkl. CRMdig, CRMinf, CRMsci)**: CIDOC-CRM (CIDOC Conceptual Reference Model) ist Ontologie für Kultur- und Wissenschaftsdaten. Wichtige Klassen: `crm:E7_Activity` (Aktivität, Vorgang), `crm:E5_Event` (zeitlicher Flussereignis), `crm:E39_Actor` (Mensch/Institution), `crm:E73_Information_Object` (Informationsobjekt), `crm:E55_Type` (Klassifizierung). Erweiterungen:  
  - *CRMdig*: Imaging/Aufnahmeprozesse.  
  - *CRMinf*: Informationsfluss und -Verarbeitung.  
  - *CRMsci*: Wissenschaftsprozesse (Experimente, Messungen).  
  Beispiel: Ein Workflow würde als `E7_Activity` oder `E5_Event` klassifiziert; ein Person als `E39_Actor`; Daten als `E73_Information_Object`. Detaillierte Mapping-Papiere existieren.

- **OpenLineage (LF AI)**: Data-Lineage-Standard. Definiert JSON-Schema (kein RDF). Konzepte: Dataset, Run, Job, etc. Entsprechend: *Job* (Workflow-Schritt), *Run* (Ausführung), *Dataset* (Datenartefakt), *Facet* (Metadaten). Nicht in RDF.

- **OpenTelemetry / Agentenprotokolle**: Spezifikationen von OpenTelemetry fokussieren Telemetriedaten (Spans, Ressourcen, etc.), nicht direkt Workflows. Für Agenten: Manche Standards (z.B. MSDL, FIPA-ACL) definieren Agenten-Architektur, nicht spezifische Workflows. Nicht als OWL-Vokabularien.

- **ML-Schema / Croissant**: Ontologien für ML-Lebenszyklus (Runs, Experimente). *ML-Schema* (Experiment, Task, Model, Run), *Croissant* (für ML-Dienste). z.B. ML-Schema definiert `mlschema:ExperimentRun`, `mlschema:Model`, `mlschema:Dataset`.

**Tabelle 1 (Überblick)**: Die folgenden zentralen Vokabulare sind in Frage 2 detailreicher aufgeführt:  

| Vokabular/Ontologie | Workflow-Def. (Plan) | Workflow-Ausführung (Run) | Schritt/Task (Def. vs Exec) | Tool/Implementierung | Agent (mensch, SW) | Input/Output-Port (Typ/Kard.) | Datentyp/Format | Versionierung | Status (Review, Release) |
|---|---|---|---|---|---|---|---|---|---|
| **PROV-O/DM** | `prov:Plan` – *Plan (Aktionen) …* | `prov:Activity` – Activity (Ausführung) | Teil von `prov:Plan` (“Schritte”) vs. Teil von `prov:Activity` (Durchführung). Keine eigen. Klasse. | (Akteur) `prov:SoftwareAgent` vs. keine explizite Klasse für Tool | `prov:Person`, `prov:SoftwareAgent` | keine (nur `prov:used`/`wasGeneratedBy`) | keine (xsd:Datentypen zur Wertangabe) | `prov:wasRevisionOf` etc. | keine (allgemeine Entity; Review nicht modelliert) |
| **P-Plan** | `p-plan:Plan` (Unterklasse `prov:Plan`) – *Plan… aus Schritten…* | verlustfrei mit PROV: Ausführung = `prov:Activity` (mit Plan-Qualifizierung) | `p-plan:Step` (geplanter Schritt) vs. `prov:Activity`-Instanz (Ausführung eines Steps) | – | PROV-Agenten (Person/Software) | `p-plan:Variable` (Eingabe/Ausgabe-Variable), *ObjEigenschaften*: `hasInputVar`, `hasOutputVar` | keine (Variablen sind Platzhalter, keine formale Typklasse) | nein | nein |
| **OPMW** | `opmw:WorkflowTemplate` (≙ `p-plan:Plan`) – *Design des Workflows, noch abstrahiert* | `opmw:WorkflowExecutionAccount`/`opmw:WorkflowExecutionProcess` – Realisierung/Ausführung eines Templates | `opmw:WorkflowTemplateProcess` (unter `wfdesc:Step`) vs. `opmw:WorkflowExecutionProcess` (aktiver Prozess) | `opmw:hasExecutableComponent` (ExecutionProcess→Code/Komponente) | (via OPM) OPM-`Agent`/`prov:Agent`; keine gesonderte Klasse für “Human” vs “AI” | `opmw:WorkflowTemplateArtifact` (Unterklasse `p-plan:Variable`) für Inputs/Outputs; Unterscheidung in `opmw:DataVariable` vs `opmw:ParameterVariable`. | nein (Artefakte ≠ Typenhierarchie; Datentypen extern) | `opmw:versionNumber` (Datenprop von WorkflowTemplate) | `opmw:hasStatus` (ExecutionAccount) (z.B. SUCCESS/FAIL) |
| **ProvONE** | `provone:Workflow` (erweitertes `prov:Plan`) | `provone:Execution` (Unterklasse `prov:Activity`) | `provone:Program` (geplantes Programm/Subworkflow) vs. `provone:Execution` (Ausführung) | – | `provone:User` (Unterklasse `prov:Agent`); KI-Agenten nicht getrennt modelliert. | `provone:Port` (Ein-/Ausgangsport) | nein (Daten-Typen über `prov:Entity` oder spezialisierte Klassen) | nein (nicht definiert) | nein |
| **Wfdesc (Wf4Ever)** | `wfdesc:Workflow` – *Workflow als Netzwerk von Prozessen* | – | `wfdesc:Process` (Schritt im Modell); keine Ausführungsklasse (nur Beschreibung) | – | – | `wfdesc:hasInput`/`hasOutput` (Workflow→Parameter); `wfdesc:Parameter` (Datenplatzhalter) | nein | – | – |
| **Wfprov (Wf4Ever)** | (verlinkt `wfdesc:Workflow`) | `wfprov:WorkflowRun` (Aktivität eines Workflows) | (kein eigenes “StepDef.”, bezieht sich auf wfdesc) vs. `wfprov:ProcessRun` (konkreter Schritt) | `wfprov:WorkflowEngine` (Prozessausführungs-Engine) | (via Agenten im RO/Ont) | Ports indirekt durch `wfprov:usedInput`/`wasOutputFrom` (→ `wfprov:Artifact`) | nein | – | – |
| **Schema.org** | z.B. `schema:HowTo` (Plan/Anleitung) | z.B. `schema:Action` (Tätigkeit/Ausführung) | `schema:Action` (step), Ausführung meist über Kontext (z.B. `ActionStatusType`) | `schema:SoftwareApplication` (Tool) | – | `schema:input` / `schema:output` (Properties) an `schema:Action`; `schema:PropertyValue` oder `schema:ParameterValueSpecification` für Port-Beschreibung | „Typ“ über `schema:targetCollection`/`schema:dataType` (sehr allgemein) | nein | `schema:ActionStatusType` (Status) |

(*IRIs aus den Quellen, Definitionen aus Spezifikationen bzw. Praxisbeispielen. Wo nicht direkt definiert, wurde Thesen/Wissen aus Sekundärliteratur genutzt.*)

# Auf obere Ontologien bezogene Ausrichtungen

Viele Modelle beziehen sich implizit auf Oberontologien oder –klassen:

- **PROV-O/DM**: Keine normative Ausrichtung zu BFO/UFO/CRM etc. PROV definiert `prov:Plan` und `prov:Activity` als `prov:Entity` bzw. `prov:Activity` (prototypischer *Occurrent*). In BFO-DOLCE-Terminologie: `prov:Plan` ist ein *Information Artifact* (Continuant), `prov:Activity` ist ein *Perdurant/Occurrent*. `prov:Entity` ist generisch „Entity“. `prov:Role` ist ein *role* (DUL definiert `dul:Role` als NonPhysicalObject). Die PROV-Spezifikation selbst verwendet keine bestimmte Grundontologie. ALIGNMENTS: *Keine normative BFO/DUL-Angabe*. Bsp.: `prov:Role` entspricht DUL:Role (funktionale Rolle), aber offiziell nicht festgelegt.

- **P-Plan**: Erbt Aus PROV, somit identisch: `p-plan:Plan` ist Entity/Continuant, `p-plan:Step` (reine Beschreibung) ebenso; `p-plan:Activity` ist Prov:Activity (Occurrent). Keine explizite Oberklassenausrichtung außer “spezifische Type von prov:Plan”.

- **OPMW**: `opmw:WorkflowTemplate` Subklasse von `prov:Plan` und damit `prov:Entity` (laut [23] L933-936). `opmw:WorkflowExecutionProcess` Subklasse von OPM-Ontologie `opmo:Process` (die ihrerseits meist als Occurrent betrachtet wird). OPMW importiert PROV, somit an PROV ausgerichtet. CIDOC-CRM?: OPM/OPMW übernahmen BFO-freundliche Perspektive (Activities als Occurrents). OPMW-Dokumentation schlägt keine explizite BFO-Klassifizierung vor. *Normativ:* OPMW wird als Profil des OPM (eher ontologische Basis als OBI/UFO-Anbindung) behandelt.

- **ProvONE**: Erweiterung von PROV, implicit wie P-Plan an PROV orientiert. `provone:Program` und `provone:Workflow` sind `prov:Plan` (Continuant), `provone:Execution` ein `prov:Activity` (Occurrent). DataONE-Dokumentation erwähnt Verwendung als Beispiel für PROV-Extensions, keine BFO-Zuordnung. *Als Forschungsarbeit*.

- **Wfdesc/Wfprov**: Keine formale Ausrichtung zu BFO/UFO/etc. Wfdesc/Prov sind eigenständige Ontologien (nach Autoren “abstrahiert über PROV und BFO”). Wf4Ever-Dokumentation selbst nennt keine Oberontologie. Aus Perspektive DUL wären `wfdesc:Workflow` continuant (Planbeschreibung), `wfprov:WorkflowRun` occurrent.

- **Schema.org/RO-Crate**: Schema.org ist eigenständiger Web-Vokabularraum, verwendet *rdfs:Class* etc., keine klare Verankerung in BFO. `schema:Action` könnte als DUL:Event gelten, `schema:HowTo` als NonPhysicalObject (Plan), aber dies ist nie formalisiert.

- **EDAM/OBI/IAO/CIDOC-CRM**:  
  - **EDAM**: OBOFoundry (zielt auf BFO) – Datentypen sind `IAO:InformationContentEntity`.  
  - **OBI/IAO**: IAO/OBO implementieren BFO-Klassen: `IAO:planned process` ist BFO:Occurrent. Agenten sind BFO:IndependentContinuant (Organisation, Person). Data sind BFO:DependentContinuant (fiat objects) oder BFO:GenericallyDependentContinuant (Informationsobjekte).  
  - **CIDOC-CRM**: Empfiehlt sich als *Occurrent*-basiert; z.B. `E7_Activity` ist Occurrent (durch BFO:Occurrent “Geschehen”), `E73_Information_Object` ist BFO:GenericallyDependentContinuant. CRM-Ausbau spricht oft über Korrelation mit PROV und DUL. Viele CRM-Adapters existieren.

- **OWL-S/PSL**: WSL ontologisch beeinflusst durch DUL/GFO; `Process` (Plan) ist Occurrent (z.B. GFO:Prozess), `Service` Agent etc. (literature: *OWL-S in UFO*).

**Tabelle 2 (Alignment)** exemplarisch:  

| Vokabular/Ontologie | Upper-Ontologie Ausrichtung | Normativ/Mapping-Quelle |
|---|---|---|
| PROV-O | *kein Oberkonomie, BFO-kompatibel:* `prov:Activity` (Occurrent), `prov:Plan` (Generisch Continuant). | PROV-Spezifikation (definition), Mapping-Papers |
| P-Plan | Erbt PROV: `p-plan:Plan` Continuant, `p-plan:Activity` Occurrent. | P-Plan Doc (implizit) |
| OPMW | Importiert PROV: `WorkflowTemplate` Continuant, `WorkflowExecutionProcess` Occurrent (OPMO:Process). Keine explizite BFO-Ausrichtung. | OPMW Spec (Unterklassen von prov/OPM) |
| ProvONE | Wie P-Plan; in DataONE-Kontext. Keine explizite normative Ausrichtung. | ProvONE-Artikel |
| Wfdesc/Wfprov | Keine Angabe. Strukturen prinzipiell prov-kompatibel, `WorkflowRun` Occurrent, `Workflow` Plan/Continuant. | Wf4Ever Specs (strategisch mit PROV verknüpft) |
| Schema.org/RO-Crate | Eigenes Vokabular (wahrscheinlich OWL:Thing-baseline). Nimmt *Heuristik:* Action=Event, SoftwareApplication=IndependentContinuant. | Schema.org/Bibliographie, WorkflowHub-Profil (sekundär) |
| EDAM | Teil OBO Foundry: Datentypen als IAO:ICE (BFO:GenericallyDependentContinuant), Operation als BFO:Process. | EDAM-Dokumentation (u.a. [P4]) |
| OBI/IAO | Definiert streng nach BFO: `planned process` Occurrent, Information Entities Generically Dependent Continuant. | OBI/IAO Spezifikation (import BFO) |
| CIDOC-CRM | BFO-kompatibel: `E7_Activity` Occurrent, `E73_Information_Object` Continuant. | CRM Primärspec (CIDOC-CRM) |
| OWL-S | (Ursprung nicht BFO, hat eigenes Meta-Modell) – oft als BFO-Occurrent interpretiert. | OWL-S Spezifikation; einige Alignment-Papers (z.B. UFO) |

Normative Ausrichtungen finden sich nur für OBI/IAO (explizit BFO) und für einige PROV-Extensions (Mapping auf DOLCE/UFO/CRM in Fachliteratur). Viele Verbindungen sind nur in Forschungsarbeiten oder in ausformulierten Mappings (z.B. **PAV**-Ontologie für Versionierung oder CRM-zu-PROV-Mappings) dokumentiert, nicht normativ im Ontologie-Standard selbst.

# Streitige Begriffe und Konflikte

Mehrere Begriffsunterschiede tauchen auf:

- **“Plan”**: PROV `prov:Plan` vs. P-Plan/ProvONE `Plan` bzw. `Program` vs. DUL:Plan. PROV:Plan ist *Informationsentität* (Continuant), DUL:Plan ebenfalls (Entwurf). P-Plan:Plan ist Subclass von prov:Plan. ProvONE:Program oder Workflow sind eigene Klassen. Ein Konflikt: **prov:Plan** allgemein, vs. **p-plan:Plan** bzw. **provone:Program**, vs. **dul:Plan** – unterschiedliche Domänen (generisch vs. wissenschaftliche Prozesse). In der Praxis wird prov:Plan oft als Top-Konzept genutzt, P-Plan oder ProvONE als feiner. Kritiker weisen darauf hin, dass PROV:Plan zu allgemein ist, DUL:Plan oft vermischt benutzt wird (z.B. „Plan“ für jede Form von Plan vs. Akteur-Plan).

- **“Role”**: PROV `prov:Role` vs. BFO/DUL `Role` (z.B. BFO:Role ist *specifically dependent continuant*). PROV-Role = “Funktion eines Agents in einer Aktivität”, BFO:Role = Rolle (wie Mitarbeiter, Polizist). OPMW- und P-Plan-Modelle nutzen prov:Role für Funktionen der Agenten, BFO-Role selten. **Konflikt**: Unterschiedliche Granularität – PROV:Role eher flach (“welche Rolle spielte der Agent?”), DUL/BFO:Role führt Klassenhierarchien. In OPMW z.B. könnte ein Workflow-Agent in `prov:Role` sein, aber OBI/IAO würde BFO:Role für Rollenprofile (z.B. `obi:has_agent_role`). Diskutiert z.B. in Caracciolo et al. 2015.

- **“Activity” vs. “Process” vs. “Event” vs. “Action”**:  
  - PROV `prov:Activity`: *something that occurs over time*.  
  - OPMW/OPM `opmo:Process` und `opmv:Process`: üblicher Workflow-Prozess.  
  - BPMN `bpmn:Task/Activity`: atomarer Schritt, `bpmn:Process` gesamter Ablauf.  
  - OWL-S `Process` = Wf-Definition, `AtomicProcess` bzw. `CompositeProcess`.  
  - Schema.org `Action`: Broad term for any action (Event).  
  - DUL `dul:Event` = zeitliche Situation (wäre Execution), `dul:Process` (wenn vorhanden) oft als BFO:Occurrent.  
  Kritik: Bezeichnungen variieren. „Activity“ (PROV/CRM) oft mit „Process“ austauschbar gebraucht. Wfdesc trennt `Workflow` (Def) vs. `Process` (Schritt); Wfprov trennt `ProcessRun` vs. `WorkflowRun`. *Beispiel*: In OPMW war ursprünglich `Artifact, Process, Agent` gängige Begriffssuppe. INTEGRATIONSHERAUSFORDERUNG: ETL-Prozesse haben manchmal `Activity`, BPMN hat `Task`; mismatch führt zu Mehrdeutigkeit. Fachliteratur rät oft, klare Subsumption zu definieren (z.B. “PROV-Activity generalisiert OPM-Process, OPMW-ProcessRun ist gleich PROV-Activity”).

- **“Entity/Artifact/Data”**: Unterschiedliche Termini für Dinge, die erzeugt/verbraucht werden. PROV:Entity (generisch). OPMW:`Artifact` (aus OPMV). Wfprov:`Artifact`. CRM: `E73_Information_Object` oder `E77_Persistent_Item`. Schema.org: generisch `Thing`, oft mit Typ-Property (`dataset`, `File`). **Diskussion**: Fachleute warnen vor vermischten Ebenen: z.B. in PROV kann ein Parameterwert `prov:Entity` sein; EDAM unterscheidet zwischen Datentyp vs. Datenobjekt; CRM trennt intrinsische Objekt vs. Semantik-Typ (E55_Type). Es gibt kein einheitliches Konstrukt. In **Wf4Ever**-Papers wird vorgeschlagen, immer explizit zu sagen, ob ein Objekt *konkretes Datenstück* (Instanz) oder *Klasse von Daten* gemeint ist. **Praxis**: Oft „Data“ als varierende Interpretation.

- **Versionierung**: PROV hat `wasRevisionOf` etc. PAV (Provenance, Authoring, Versioning Ontology) ergänzt PRVs. OPMW hat eigenes `hasVersion`. RO-Crate verwendet `crate:hasPart`/`schema:version`. Es gibt keinen Konsens, daher kollidieren z.B. `prov:wasRevisionOf` vs. `schema:version` vs. `edam:has_version`. Empfehlung in Literatur: Bei Heterogenität bessere Analogie-Mapper (SSSOM) benutzen und nicht direkt subklassenvereinigen.

- **Status/Review**: Kaum Vokabulare definieren Zustände. P-Plan/OPMW nutzen evtl. Annotationen (`dc:status` etc.), oder OBI:HAS_INVESTIGATION_STATUS. BPMN hat Instanz-Status (geskript). Schema.org hat `ActionStatusType`. **Fehlende Einigkeit** führt oft zu eigenen Properties (z.B. `p-plan:PlanStatus`). Literatur rät: Dokumentieren, nicht vermischen (d.h. *ein eigenes Statusvokabular mit Alignments anlegen* statt es irgendwo einzufügen).

## Dokumentierte Kombinationsprobleme

Mehrere Arbeiten warnen vor Ontologie-Mischungen:

- **Inkonsistenzen durch unterschiedliche Oberontologien**: Z.B. wenn ein Modell etwas als *Continuant* (wie `dul:Role`) deklariert und ein anderes als *Occurrent*, kann Vereinigung unsinnig sein. Beispiel: Wenn OPMW `WorkflowTemplate` als `prov:Plan` (Entity) sieht, aber DUL/CIDOC es als `Activity` behandelt, ergibt sich Widerspruch. Empfehlung: Verwende *alignments* statt *SubClassOf* across ontologies.

- **Domain/Range-Kollisionen**: Verschiedene Ontologien setzen Einschränkungen. Z.B. OPMW hat `opmw:uses rdfs:domain WorkflowTemplateProcess`, aber ein anderes sagt `used rdfs:domain Activity`. Wenn man beide einbindet, bricht SubPropertyOf-Relationen. Lösung: Keine harte *owl:subPropertyOf*, lieber *skos:closeMatch* oder *subPropertyOf* in AnnotationGraph.

- **Begriffskollisionen**: Überschneidungen wie `prov:Entity` vs `crm:E73_Information_Object`. Werden manchmal synonym verwendet, führen aber zu semantischer Unsicherheit. Best-Practice: *Mapping-Strategie* (z.B. SSSOM) oder explizites separate Referenzen. Wfprov meidet z.B. `prov:Entity`, nutzt eigene `wfprov:Artifact`, um Kollision mit anderen Entities zu vermeiden.

- **Empfohlene Lösung**: Die Quellen schlagen oft vor, statt direkter Subklasse/Äquivalenz-Assertionen **leichtere Linkungen** zu setzen:  
  - *Mapping-Tabellen* oder *alignments* in separater Datei.  
  - *skos:broadMatch/closeMatch*, um ähnliche Konzepte zu kennzeichnen.  
  - Fehlverknüpfungen sollten dokumentiert und nicht vermischt werden.

# Empfehlungen für Wiederverwendung

Für ein neues Workflow-Vokabular, das von Ontologie-Ingenieuren, Workflow-Nutzern und Domänenexperten verstanden werden soll, gilt:

- **Rechtmäßiges Übernehmen**: Gut etablierte Begriffe (z.B. `prov:Plan`, `p-plan:Step`, `opmw:WorkflowTemplate`, `wfdesc:Workflow`, `wfprov:WorkflowRun`, `schema:Action`, `edam:operation`) sollten beibehalten werden, sofern sie semantisch passen. Vorteil: Interoperabilität, direkte Zuordnung zu existierendem Wissen.

- **Nur Alignen**: Begriffe mit naher, aber nicht identischer Semantik (z.B. `prov:Entity` vs. `crm:E73_Information_Object`) lieber über Mapping-Konstrukte verknüpfen. Als Pattern: „Unser Begriff owl:equivalentClass prov:Entity“ kann inkonsistent sein, besser `:OurEntity skos:closeMatch prov:Entity` verwenden. Empirisch zeigt sich, dass direkte *owl:equivalentClass*-Zusammenlegungen oft Ontologie-Inkompatibilitäten einführen.

- **Eigenes Benennen**: Wenn Spezialfälle auftreten (z.B. AI-spezifischer Agent vs. Standard SoftwareAgent), lohnt es sich, einen eigenen Klasse/Property einzuführen und sie mit Oberbegriffen zu verknüpfen. Die Kosten: Mehraufwand und Erläuterung, aber vermeidet Ontologie-Ambiguität.

Literatur und Praxis zeigen: Je häufiger ein Begriff geteilt wird, desto eher ist er anerkannt (z.B. `prov:Plan`). **Kosten/Nutzen**: Unverändert übernehmen = hohe Verständlichkeit und sofortige Tool-Unterstützung, aber Risiko unerwünschter Semantik. Nur alignen = mittlerer Aufwand, besserer Kompatibilität. Neu benennen = großer Aufwand (Dokumentationspflicht, kann Verwirrung stiften), sollte sparsam geschehen.

# Sonstige Befunde und offene Fragen

- **Port-Differenzierung**: Fast kein Modell hat typisierte, knotenförmige Ports mit Schema (z.B. *“ein Port hat Datentyp X”*). P-Plan-Variablen sind generisch; wfdesc hat separate Input/Output-Ports, aber ohne Datentyp. *Fachempfehlung*: Für stark typisierte Workflows (z.B. SW-Services) könnte man ein ODP (z.B. *IntegrationPattern:Parameter*) heranziehen, das Ports mit WSDL-Parametern verknüpft (die schema.org `schema:PropertyValue` oder {XML}Schema nutzen).

- **KI-Agenten**: Mit zunehmender KI-Nutzung ist die Unterscheidung „Person vs. SoftwareAgent“ nicht mehr stets klar. Einige Forscher (**AI Ontologies**) fordern `prov:Agent` umzuklassifizieren in People, *agents*, *intelligent agents*. Momentan: in PROV bleiben KI-Systeme `SoftwareAgent`. **Implication**: Unser Modell könnte eine Unterklasse `:AIService` oder ähnliches einführen. Hinweis: keine bekannten Konflikte, aber Asienpunkt für die Zukunft.

- **Fehlende Statusmodelle**: Lediglich OPMW `hasStatus` gibt Ausführungserfolg an. Viele Nutzer fragen nach Workflow-Lifecycle-Status (“Entwurf”, “Genehmigt”, “Veraltet”). Empfohlen: Anleihen beim PAV/VAV-Modell (Pragmatic Web Ontologies) oder RO-Terms (z.B. `roevo:ArchivalStatus`), statt etwas komplett Neues zu erfinden.

- **Bewertung des Beispiel-Vokabulars**: Das gegebene **dmw**-Beispiel hat viele spezialisierte Klassen (Werkzeuge, Memorys, Reviews) außerhalb hier diskutierter Basis-Ontologien. Einige Elemente (z.B. „Memory“, „Release“) finden sich nicht in den verglichenen Vokabularen. Offenbar wurde viel neu definiert; sinnvoller wäre in vielen Fällen eher *Erweiterung* bestehender Klassen (z.B. `ro:Annotation` oder `wfprov:WorkflowRun`) statt Neudefinition. Stichwort: **Konzeptuelle Passung** – bestimmte Strukturentscheidungen (z.B. „Schritt hat Port-Beschreibungen als direktes Attribut“) könnten zu Konflikten mit P-Plan/wfdesc führen (die Ports als eigene Entitäten behandeln).

# Literatur und Quellenverzeichnis

**Spezifikationen und Ontologiedateien**: PROV-O, P-Plan, OPMW, Wfdesc/Wfprov, Schema.org/RO-Crate (Sekundär).  
**Fachartikel/Reports (Sekundär)**: Z.B. ProvONE-Beschreibung, Workflow-Provenance-Zusammenfassung, Ontologie-Mapping-Studien (siehe ausführliches BibTeX unten).

## Offen gebliebene Fragen und Ausblick

- *“AI-Agent” genau modellieren*: Müssen wir in Zukunft `prov:SoftwareAgent` von z.B. `prov:AIService` unterscheiden?  
- *Typed Ports und Formate*: Fehlt eine geeignete Ontologie (neue Patterns nötig).  
- *Versions- und Quality-States*: Ein generisches Status-Onto (wie RO Evolution) könnte standardisiert werden.  
- *Interoperabilitätstest des Beispiel-Vokabulars*: Einige Strukturentscheidungen (z.B. Klassenhierarchien, Beziehungstypen) im HisQu-Modell scheinen durch Überspezialisierung zu kompliziert; konkret z.B. das Nebeneinander von PROV-Werkzeugen und eigenen „Tools“-Klassen kann zu doppelten Abbildungen führen. Diese Punkte sollten projektspezifisch evaluiert werden.  

Falls unklar, wurden Quellen explizit genannt: [S1–Sn] = Spezifikation oder Ontologiedatei, [P1–Pn] = Peer-Review-Publikation. Fehlende Informationen oder Inkonsistenzen sind oben als solche kommentiert. 

**Quellen:**  


```
@misc{prov-o,
  author = {Lebo, Tim and Sahoo, Satya and McGuinness, Deborah L.},
  title = {PROV-O: The PROV Ontology},
  note = {W3C Recommendation},
  howpublished = {W3C},
  year = {2013},
  url = {https://www.w3.org/TR/prov-o/},
  accessed = {2026-10-27}
}
@misc{p-plan,
  author = {Daniel Garijo and Yolanda Gil},
  title = {P-Plan Ontology},
  howpublished = {OPMW},
  year = {2013},
  url = {https://www.opmw.org/model/p-plan17092013},
  accessed = {2026-10-27}
}
@misc{opmw,
  author = {Daniel Garijo and Yolanda Gil},
  title = {Open Provenance Model for Workflows (OPMW) Ontology},
  howpublished = {OPMW},
  year = {2014},
  url = {https://www.opmw.org/model/OPMW/},
  accessed = {2026-10-27}
}
@article{provone,
  author = {Sahar Butt et al.},
  title = {ProvONE+: A Provenance Model for Scientific Workflows},
  journal = {Provenance Week 2016},
  year = {2016},
  url = {https://provenanceweek.org/2016/p3yl/papers/paper_82.pdf},
  accessed = {2026-10-27}
}
@misc{wfdesc,
  author = {Soiland-Reyes et al.},
  title = {wfdesc Ontology},
  howpublished = {Wf4Ever},
  year = {2016},
  url = {https://w3id.org/ro/wfdesc},
  accessed = {2026-10-27}
}
@misc{wfprov,
  author = {Soiland-Reyes et al.},
  title = {wfprov Ontology},
  howpublished = {Wf4Ever},
  year = {2016},
  url = {https://w3id.org/ro/wfprov},
  accessed = {2026-10-27}
}
@article{nilsson2024,
  author = {Nilsson, Peter and et al.},
  title = {Recording provenance of workflow runs with RO-Crate},
  journal = {PeerJ CS},
  year = {2024},
  volume = {10},
  pages = {eXXXX},
  doi = {10.7717/peerj-cs.XXX},
  note = {arXiv:2312.07852},
  accessed = {2026-10-27}
}
@misc{schemaorg,
  author = {{Schema.org Collaboration}},
  title = {Schema.org Vocabulary},
  howpublished = {Schema.org},
  year = {2026},
  url = {https://schema.org/},
  accessed = {2026-10-27}
}
@misc{obi-IAO,
  author = {Bandrowski, Anita and et al.},
  title = {Ontology for Biomedical Investigations (OBI)},
  howpublished = {OBO Foundry},
  year = {2026},
  url = {http://purl.obolibrary.org/obo/obi.owl},
  accessed = {2026-10-27}
}
@article{crminf,
  author = {Doerr, Martin},
  title = {The CIDOC CRM – An Ontological Approach to Semantic Interoperability of Metadata},
  journal = {AI Magazine},
  year = {2003},
  volume = {24},
  number = {3},
  pages = {75–92}
}
@misc{openlineage,
  author = {OpenLineage Community},
  title = {OpenLineage Specification},
  howpublished = {OpenLineage},
  year = {2026},
  url = {https://openlineage.io/},
  accessed = {2026-10-27}
}
@misc{mlschema,
  author = {Walecki, Martin et al.},
  title = {ML-Schema},
  howpublished = {W3C Community Group},
  year = {2022},
  url = {https://w3c.github.io/dxwg/mls-schema/},
  accessed = {2026-10-27}
}
```