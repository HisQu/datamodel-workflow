# DMW process ontology 1.0.0: each term's standard source and label (V23, AR-07) — 2026-10-28

[V23](../../decisions-frontend.md) decides: each term is aligned to the standard that covers
it, and its label uses that standard's own term where one exists; otherwise a plain label
naming what it is in DMW. Definitions stay plain. Labels and definitions are served from the
ontology (`GET /api/content/process-terms`), not copied into the web app's i18n.

Source file: `server/src/dmw/content/process/graph/dmw-process.ttl` as of 28 Oct (102 `dmwp:`
terms, plus the four XML Schema datatypes it lists with `dmwp:literalType`). For a Sol check.

## How the rule was applied

- **Standard term** means a standard names *this same thing* (an exact or near-exact match).
  A broader parent is not the term's own name: `dmwp:Tool` is a `schema:SoftwareSourceCode`,
  but its own name is not "software source code". The parent is listed, the label stays plain.
- **Explicit earlier decisions win** over the general rule where they named a label: V1
  ("input or output"), V3 ("project data role"), V4 ("step definition", "workflow step").
  Where a standard term also exists, the row says so and the conflict is listed below.
- **Plain labels were kept** unless the label contradicts the definition, the German is not
  plain German, or a decision changed it.
- "None found" means no term of the named standards was found for the same thing; it is not
  a claim that none exists anywhere.

**Counts.** 106 rows: **13 standard labels** (9 `dmwp:` terms and the 4 literal types) and
**93 plain DMW labels**. Changed in this pass: 11 `dmwp:` labels (marked **changed**), four
definitions (binds, bindsItem, bindsRole, selectorKind: "input binding" → "input source"),
and the four literal-type declarations added.

## Standards cited

| Short | Standard | Link |
|---|---|---|
| PROV-O | W3C PROV Ontology | https://www.w3.org/TR/prov-o/ |
| P-Plan | P-Plan Ontology | http://purl.org/net/p-plan (spec: https://www.opmw.org/model/p-plan/) |
| wfdesc | Wf4Ever workflow description | http://purl.org/wf4ever/wfdesc (spec: https://wf4ever.github.io/ro/wfdesc/) |
| CWL | Common Workflow Language v1.2 | https://www.commonwl.org/v1.2/Workflow.html, https://www.commonwl.org/v1.2/CommandLineTool.html |
| Bioschemas | Bioschemas types | https://bioschemas.org/types/FormalParameter |
| schema.org | schema.org | https://schema.org/ |
| DCMI | DCMI Metadata Terms | https://www.dublincore.org/specifications/dublin-core/dcmi-terms/ |
| DCAT | W3C DCAT 3 | https://www.w3.org/TR/vocab-dcat-3/ |
| WA | W3C Web Annotation vocabulary and data model | https://www.w3.org/TR/annotation-vocab/, https://www.w3.org/TR/annotation-model/ |
| SHACL | W3C SHACL | https://www.w3.org/TR/shacl/ |
| XSD | W3C XML Schema 1.1 Part 2: Datatypes | https://www.w3.org/TR/xmlschema11-2/ |
| RDF | W3C RDF 1.1 Concepts | https://www.w3.org/TR/rdf11-concepts/ |
| Agent Skills | Agent Skills specification | https://agentskills.io/specification |

PAV and SKOS appear in the file's scope notes and annotation properties only; no label here
takes a PAV or SKOS term.

## The table

`std` = the label is the standard's own term; `adapted` = DMW wording built on a standard's
term, which the standard does not issue as a label; `plain` = a plain DMW label. German
labels are translations: none of the cited standards issues German labels (Sol review
round 1). For `Workflow`, `WorkflowStep` and `versionOf`, the cited PURLs could not be
fetched; term and meaning were verified in the CWL specification, the wfdesc OWL source
(<https://raw.githubusercontent.com/wf4ever/ro/master/wfdesc.owl>) and the DCMI terms page
(<https://www.dublincore.org/specifications/dublin-core/dcmi-terms/#http://purl.org/dc/terms/isVersionOf>).

### Annotation properties of the file

| Term | Standard source | Label en | Label de | |
|---|---|---|---|---|
| `abstract` | none found | not written by the exporter | vom Exporter nicht geschrieben | plain |
| `reservedFor` | none found | reserved for | vorgesehen für | plain |
| `literalType` | RDF "datatype" ([Datatypes](https://www.w3.org/TR/rdf11-concepts/#section-Datatypes)) | literal datatype | Literal-Datentyp | adapted (RDF defines "datatype", not this annotation), **changed** from "literal value type" |
| `valueType` | none found; not `schema:additionalType` (scope note) | value type | Werttyp | plain |

### Items, versions and their kinds

| Term | Standard source | Label en | Label de | |
|---|---|---|---|---|
| `Item` | none found; parent [prov:Entity](https://www.w3.org/TR/prov-o/#Entity) | item | Element | plain |
| `ItemVersion` | none found; parent [schema:CreativeWork](https://schema.org/CreativeWork) | item version | Elementversion | plain |
| `Workflow` | [wfdesc:Workflow](http://purl.org/wf4ever/wfdesc#Workflow); [CWL Workflow](https://www.commonwl.org/v1.2/Workflow.html#Workflow); parent [p-plan:Plan](http://purl.org/net/p-plan#Plan) | Workflow | Workflow | std |
| `StepDefinition` | none exact; parent [prov:Plan](https://www.w3.org/TR/prov-o/#Plan); CWL calls the runnable a "process" ([Process](https://www.commonwl.org/v1.2/Workflow.html#Process)) | step definition | Schrittdefinition | plain (V4) |
| `AgentStepDefinition` | none found | agent step definition | Agenten-Schrittdefinition | plain |
| `HumanStepDefinition` | none found | human step definition | Personen-Schrittdefinition | plain |
| `ToolStepDefinition` | none found | tool step definition | Werkzeug-Schrittdefinition | plain |
| `WorkflowStep` | [CWL WorkflowStep](https://www.commonwl.org/v1.2/Workflow.html#WorkflowStep); [p-plan:Step](http://purl.org/net/p-plan#Step) | workflow step | Workflow-Schritt | std (also V4) |
| `Prompt` | none found | prompt | Prompt | plain |
| `Skill` | Agent Skills specification, "skill" ([spec](https://agentskills.io/specification)); not aligned by an axiom | skill | Skill | std |
| `Artifact` | none exact; [wfprov:Artifact](http://purl.org/wf4ever/wfprov#Artifact) is broader (scope note) | artifact | Artefakt | plain |
| `LabelList` | none found; not automatically a SKOS concept scheme (scope note) | label list | Labelliste | plain |
| `Tool` | none exact; parents [schema:SoftwareSourceCode](https://schema.org/SoftwareSourceCode), [wfdesc:ProcessImplementation](http://purl.org/wf4ever/wfdesc#ProcessImplementation); nearest unaligned: [CWL CommandLineTool](https://www.commonwl.org/v1.2/CommandLineTool.html#CommandLineTool) | tool | Werkzeug | plain |
| `BuiltInTool` | none exact; parent wfdesc:ProcessImplementation | built-in tool | eingebautes Werkzeug | plain |
| `Bindings` | none found | project bindings | Projektbindungen | plain |
| `AnnotationSet` | none aligned; nearest: WA "Annotation Collection" ([model](https://www.w3.org/TR/annotation-model/#annotation-collection)) | annotation set | Annotationsmenge | plain, **changed** from "reviewed annotation set": AR-09's definition says membership does not establish review |
| `OntologyModule` | none found | ontology module | Ontologiemodul | plain |
| `ShapesGraph` | SHACL "shapes graph" ([shapes graph](https://www.w3.org/TR/shacl/#shapes-graph)) | shapes graph | Shapes-Graph | std |
| `CompetencyQuestion` | none in the named standards; the methodology term of Grüninger and Fox (1995) | competency question | Kompetenzfrage | plain |
| `FewShotExample` | none in the named standards; the machine-learning term "few-shot" | few-shot example | Few-Shot-Beispiel | plain |
| `CapabilityOverrides` | none found | capability overrides | Fähigkeitskorrekturen | plain, **changed** de from "Fähigkeits-Overrides" (not plain German) |
| `ContentVersion` | none found; parent prov:Entity | content version | Inhaltsversion | plain |

### Roles, input sources, parameters and Workflow steps

| Term | Standard source | Label en | Label de | |
|---|---|---|---|---|
| `Role` | parent [prov:Role](https://www.w3.org/TR/prov-o/#Role), which names any role | project data role | Projektdatenrolle | plain (V3) |
| `Binding` | CWL `source` on a step input ([WorkflowStepInput](https://www.commonwl.org/v1.2/Workflow.html#WorkflowStepInput)) | input source | Eingabequelle | adapted from CWL's `source` (Johannes's V23 decision), **changed** from "input binding" |
| `Parameter` | [wfdesc:Parameter](http://purl.org/wf4ever/wfdesc#Parameter), [Bioschemas FormalParameter](https://bioschemas.org/types/FormalParameter), [p-plan:Variable](http://purl.org/net/p-plan#Variable) | input or output | Eingabe oder Ausgabe | plain (V1); see conflict 1 |
| `TypeAlternative` | none found | type alternative | Typalternative | plain |
| `StartMode` | none found | start mode | Startart | plain |
| `AutomaticStart` | none found | automatic | automatisch | plain |
| `StartOnRequest` | none found | on request | auf Anfrage | plain |
| `StepRole` | none found | step role | Schrittrolle | plain |
| `MainStep` | none found | main step | Hauptschritt | plain |
| `InputStep` | none found | input step | Eingabeschritt | plain |

### Data types and values

| Term | Standard source | Label en | Label de | |
|---|---|---|---|---|
| `Data` | none found; parent prov:Entity | data | Daten | plain |
| `BaseType` | none found (a metaclass) | built-in data type | eingebauter Datentyp | plain, **changed** from "runtime base type" (AR-07) |
| `Annotation` | WA "Annotation" ([oa:Annotation](https://www.w3.org/TR/annotation-vocab/#annotation)) | annotation | Annotation | std |
| `ExtractionResult` | none found | extracted instance data | extrahierte Instanzdaten | plain |
| `TextUnit` | none found | text unit | Texteinheit | plain |
| `RankedReference` | none found | ranked reference | gewichteter Verweis | plain |
| `TermCard` | none found | term card | Begriffskarte | plain |
| `OntologySlice` | none found | ontology slice | Ontologie-Ausschnitt | plain |
| `CheckReport` | none exact; SHACL "validation report" ([validation report](https://www.w3.org/TR/shacl/#validation-report)) is narrower (scope note) | check report | Prüfbericht | plain |
| `DerivedData` | none found | derived data | abgeleitete Daten | plain |
| `WorkspaceFile` | none exact; parent [schema:MediaObject](https://schema.org/MediaObject) | workspace file | Arbeitsbereichsdatei | plain |
| `CorpusImport` | none found | corpus import | Korpusimport | plain |
| `SourceVersion` | none found | source version | Quellversion | plain |
| `ChangeSet` | none found | change set | Änderungssatz | plain |
| `CorpusEntry` | none found | corpus entry | Korpuseintrag | plain |
| `Document` | none found in the named standards | document | Dokument | plain |
| `Segment` | none found | segment | Segment | plain |
| `Corpus` | none found | corpus version | Korpusversion | plain |
| `LlmRoute` | none found | LLM route | LLM-Route | plain |
| `Memory` | none exact; parent oa:Annotation | memory | Erinnerung | plain |
| `ReleaseRequest` | none found | release request | Veröffentlichungsanfrage | plain |
| `Release` | none exact; parent [dcat:Dataset](https://www.w3.org/TR/vocab-dcat-3/#Class:Dataset) | release | Veröffentlichung | plain |
| `HtmlPage` | none found | HTML page | HTML-Seite | plain |
| `xsd:string` | XSD [string](https://www.w3.org/TR/xmlschema11-2/#string) | string | Zeichenkette | std, **added** |
| `xsd:decimal` | XSD [decimal](https://www.w3.org/TR/xmlschema11-2/#decimal) | decimal | Dezimalzahl | std, **added** |
| `xsd:integer` | XSD [integer](https://www.w3.org/TR/xmlschema11-2/#integer) | integer | ganze Zahl | std, **added** |
| `xsd:boolean` | XSD [boolean](https://www.w3.org/TR/xmlschema11-2/#boolean) | boolean | Wahrheitswert | std, **added** |

### Modules and lifecycle

| Term | Standard source | Label en | Label de | |
|---|---|---|---|---|
| `Module` | none found | module | Modul | plain |
| `Project` | none aligned | project | Projekt | plain |
| `Library` | none found | library | Bibliothek | plain |
| `LifecycleState` | none exact; parent [schema:DefinedTerm](https://schema.org/DefinedTerm) | lifecycle state | Lebenszyklusstatus | plain |
| `Draft` | none found | draft | Entwurf | plain |
| `Active` | none found | active | aktiv | plain |
| `Deprecated` | none found | deprecated | veraltet | plain |
| `Retired` | none found | retired | stillgelegt | plain |
| `Withdrawn` | none found | withdrawn | zurückgezogen | plain |

### Object properties

| Term | Standard source | Label en | Label de | |
|---|---|---|---|---|
| `versionOf` | DCMI "Is Version Of" ([isVersionOf](http://purl.org/dc/terms/isVersionOf)); also [prov:specializationOf](https://www.w3.org/TR/prov-o/#specializationOf) | is version of | ist Version von | std, **changed** from "version of" |
| `inModule` | none exact; parent [dcterms:isPartOf](http://purl.org/dc/terms/isPartOf) | in module | in Modul | plain |
| `dependsOn` | none exact; parent [dcterms:requires](http://purl.org/dc/terms/requires) | depends on | hängt ab von | plain |
| `pins` | none exact; parent dcterms:requires | uses exact version | verwendet genaue Version | plain, **changed** from "pins" / "pinnt" (AR-07) |
| `usesDefinition` | none adopted; CWL calls it `run` ([WorkflowStep](https://www.commonwl.org/v1.2/Workflow.html#WorkflowStep)), but DMW keeps run words for runs (scope note) | uses definition | verwendet Definition | plain |
| `usesPrompt` | none found | uses prompt | verwendet Prompt | plain |
| `usesTool` | none found | uses tool | verwendet Werkzeug | plain |
| `usesSkill` | none found | uses skill | verwendet Skill | plain |
| `usesBuiltInTool` | none found | uses built-in tool | verwendet eingebautes Werkzeug | plain |
| `binds` | CWL `source` (as for `Binding`) | has input source | hat Eingabequelle | adapted from CWL's `source`, **changed** from "binds" |
| `bindsItem` | none found | selects item | wählt Element | plain, **changed** from "binds item" (R7/R8 proposal, mapping table) |
| `bindsRole` | none found | selects project data role | wählt Projektdatenrolle | plain, **changed** from "binds role" (R7/R8 proposal) |
| `bindsWorkflow` | none found | binds library Workflow | bindet Bibliotheks-Workflow | plain |
| `hasSlot` | none exact; parent [wfdesc:hasInput](http://purl.org/wf4ever/wfdesc#hasInput) covers binding inputs too | has wired input | hat verdrahtete Eingabe | plain, **changed** from "has slot" / "hat Eingabeplatz" (AR-07) |
| `exports` | none exact; parent [wfdesc:hasOutput](http://purl.org/wf4ever/wfdesc#hasOutput) | exports | exportiert | plain |
| `proposes` | none found | may propose | kann vorschlagen | plain |
| `holds` | none found | may hold | kann enthalten | plain |
| `typeAlternative` | none found | has type alternative | hat Typalternative | plain |
| `toolParameter` | none found | tool parameter | Werkzeugparameter | plain |
| `startMode` | none found | has start mode | hat Startart | plain |
| `stepRole` | none found | has step role | hat Schrittrolle | plain |
| `hasCurator` | none adopted; not pav:curatedBy (scope note) | has curator | hat Kuratorin oder Kurator | plain |
| `touchedIn` | none found | changed in | geändert in | plain |
| `lifecycle` | none exact; parent [schema:creativeWorkStatus](https://schema.org/creativeWorkStatus) | has lifecycle state | hat Lebenszyklusstatus | plain |

### Datatype properties

| Term | Standard source | Label en | Label de | |
|---|---|---|---|---|
| `selectorKind` | none found | selector kind | Selektorart | plain |
| `selectorVersion` | none found | selector format version | Selektor-Formatversion | plain |
| `proposesOutput` | none found | proposes output | schlägt Ausgabe vor | plain |
| `key` | none exact; parent [dcterms:identifier](http://purl.org/dc/terms/identifier) | key | Schlüssel | plain |
| `segmentType` | none found | segment type | Segmenttyp | plain |
| `destination` | none found | destination | Ziel | plain |
| `modelUse` | none found | AI model use | KI-Modellnutzung | plain |
| `contentDigest` | none found | content digest | Inhalts-Prüfsumme | plain |
| `lifecycleReason` | none found | lifecycle reason | Grund des Lebenszyklusstatus | plain |
| `noReplacement` | none found | has no replacement | ohne Ersatz | plain |

## Open points

1. **`Parameter`: V1 against V23.** V1 named the label "input or output". V23's rule would
   give the standard term "parameter" (wfdesc) or "formal parameter" (Bioschemas). Kept V1,
   because it names the label explicitly. Recommendation: keep "input or output"; Johannes
   decides.
2. **Literal types now show XML Schema's names** ("string", "decimal", "integer", "boolean";
   German "Zeichenkette", "Dezimalzahl", "ganze Zahl", "Wahrheitswert") where the web app said
   "Text", "Number", "Whole number" and "Yes or no". That follows V23, and AR-07 had proposed
   "Yes or no". Recommendation: follow V23; Johannes may want to see it on screen.
3. **Scope notes not touched.** `hasSlot`'s note still says "not a slot"; Binding's and
   Parameter's notes say "binding" for what is now an input source. These are notes, outside
   this pass.
4. **`StepDefinition` and CWL "process".** CWL's term for what a workflow step runs is
   "process"; V4's "step definition" is kept.
