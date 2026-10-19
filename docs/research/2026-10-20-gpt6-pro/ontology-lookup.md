# Agentische Ontologie-Lookups für LLMs als Ersatz für Graph-RAG

## Kurzfazit

Für Ihren Fall würde ich **nicht** versuchen, Graph-RAG durch einen „SPARQL-Agenten“ zu ersetzen. Die bessere Abstraktion ist ein **kleiner, semantisch typisierter Ontologie-Lookup-Service**, bei dem das LLM schrittweise zwischen wenigen, klar unterscheidbaren Operationen wählt: Term finden → Term prüfen → gezielt Nachbarschaft oder anwendbare Properties öffnen → deterministisch validieren → stoppen.

**Evidenz.** Das Muster ist in mehreren Arbeiten bemerkenswert konsistent. StructGPT erzielt mit spezialisierten, iterativ aufgerufenen Interfaces deutliche Verbesserungen gegenüber direktem Prompting; beim KGQA werden zunächst Relationen und erst danach relevante Tripel gelesen. citeturn19view3turn16view3 Think-on-Graph behandelt das LLM explizit als Agenten, der den Graph schrittweise exploriert und nach jeder Runde prüft, ob die Evidenz bereits ausreicht. citeturn16view1turn16view2 RoG trennt ebenfalls Planung, graph-grounded Retrieval und anschließendes Reasoning. citeturn16view5 Besonders direkt für Ihre Architektur ist GraSP-MCP von 2026: Ein MCP mit nur `run_sparql` war auf QAWiki sogar schlechter als kein MCP; die Zerlegung in Entity-Grounding, Property-Grounding, Schema-Verifikation und validierte Ausführung erhöhte Exact Match gegenüber „kein MCP“ um 15 Prozentpunkte. citeturn18view0turn18view2

**Meine Empfehlung.** Die Zielarchitektur sollte daher ungefähr so aussehen:

> **LLM → `search_terms` → `get_terms` → optional `expand_term` / `list_applicable_properties` → `validate_assertions` → Antwort**  
> nicht  
> **LLM → freies SPARQL über die gesamte Ontologie**  
> und auch nicht  
> **Retriever → großer Ontologie-Subgraph → Prompt**.

Die Ontologie bleibt dabei die kanonische Wahrheit. Ein eventueller Embedding-Index darf nur **Kandidaten entdecken**, niemals OWL-/SHACL-Semantik ersetzen.

Für Ihre spezielle Domäne – ein versionierter OWL-TBox mit multilingualen Labels, Restriktionen, SHACL und einem großen, aber homogenen historischen Korpus – würde ich **fünf Kern-Tools plus ein proposal-spezifisches Tool** anbieten. Die Rückgaben würde ich standardmäßig als **kompaktes, typisiertes JSON** rendern, Graph-Nachbarschaften als kleine gerichtete Triple-/Edge-Arrays und komplexe OWL-Ausdrücke zusätzlich in **Manchester Syntax**. Turtle würde ich als explizit anforderbare Debug-/Audit-Darstellung behalten, nicht als primären Agentenkanal.

## Empfohlene Tool-Oberfläche

### Kleine, auf Aufgaben zugeschnittene Oberfläche

**Evidenz.** GraSP-MCP formuliert drei Designprinzipien, die sehr gut auf Ontologien übertragbar sind: große Entscheidungen in kleine überprüfbare Entscheidungen zerlegen, Informationen selektiv statt als Schema-Dump exponieren und Reparatur als regulären Teil der Schleife behandeln. Das System hält seine Tool-Oberfläche bewusst klein, weil eine größere Oberfläche die Tool-Auswahl verrauscht. citeturn18view2 StructGPT kommt unabhängig davon zu einem sehr ähnlichen Muster: strukturierte Daten bleiben hinter wenigen Interfaces verborgen, die nur wenige Argumente verlangen; das LLM soll relevante Evidenz lesen, nicht das Datenbanksystem selbst bedienen. citeturn19view3 In dessen WebQSP-Fehleranalyse waren 74 % der untersuchten Fehler „Selection Errors“ – also Fehler bei der Auswahl relevanter Information unter vielen Relationen. citeturn16view4

Daraus folgt für Ihren Fall diese Oberfläche:

| Tool | Wichtigste Eingaben | Rückgabe | Zweck |
|---|---|---|---|
| `search_terms` | `query`, `kinds`, `languages`, optional `class_context`, `limit`, `cursor` | gerankte Termkandidaten | lexical grounding / Disambiguierung |
| `get_terms` | `iris[]`, `include[]`, `detail` | kompakte Term Cards | Bedeutung und Semantik prüfen |
| `expand_term` | `iri`, `relations[]`, `direction`, `depth`, `limit` | gerichteter lokaler Subgraph | nur tatsächlich benötigte Nachbarschaft |
| `list_applicable_properties` | `class_iri`, `kinds`, `include_inherited`, `include_shapes` | Property Cards plus Begründung der Relevanz | Relation/Data-Property auswählen |
| `validate_assertions` | Klasse + geplante Assertions | strukturierte OWL-/SHACL-Prüfung | deterministische Prüfung vor Ausgabe |
| `get_term_usage` | `iri`, `usage_kinds`, `limit` | Usage Counts + Beispiele | vor allem für Ontologieänderungen |

### `search_terms`: Discovery statt semantischer Antwort

**Empfehlung.** `search_terms` sollte initial auf `rdfs:label`, `skos:prefLabel`, `skos:altLabel`, konfigurierten Annotation Properties, IRI-Local-Names und optional Definitionsfeldern suchen. Die Antwort sollte sehr klein bleiben, zum Beispiel acht Treffer:

```json
{
  "graph_version": "ontology@8d3f20a",
  "query": "beneficium",
  "matches": [
    {
      "iri": "https://example.org/onto#Benefice",
      "curie": "onto:Benefice",
      "kind": "owl:Class",
      "label": "Benefizium",
      "label_lang": "de",
      "matched_text": "beneficium",
      "match_field": "skos:altLabel",
      "match_type": "exact"
    },
    {
      "iri": "https://example.org/onto#EcclesiasticalOffice",
      "curie": "onto:EcclesiasticalOffice",
      "kind": "owl:Class",
      "label": "Kirchliches Amt",
      "match_field": "definition",
      "match_type": "lexical"
    }
  ],
  "truncated": false,
  "next_cursor": null
}
```

Der Rank-Score, falls vorhanden, sollte ausdrücklich als **Retrieval-Score und nicht als semantische Konfidenz** beschrieben sein.

Eine gute API lässt `strategy: "exact" | "lexical" | "hybrid"` zu, aber ich würde das LLM normalerweise nicht entscheiden lassen, ob Vektorsuche nötig ist. Der Server kann zuerst exact/lexical ausführen und nur bei schwacher oder leerer Trefferlage den semantischen Fallback aktivieren.

### `get_terms`: die eigentliche Ontologie-Card

Der größte praktische Hebel ist wahrscheinlich nicht ein weiteres Suchtool, sondern eine sehr gute Term Card. Sie sollte **batchfähig** sein (`iris[]`, etwa maximal acht), damit der Agent drei Suchtreffer mit einer statt drei Tool-Runden prüfen kann.

```json
{
  "graph_version": "ontology@8d3f20a",
  "terms": [{
    "iri": "https://example.org/onto#Benefice",
    "curie": "onto:Benefice",
    "kind": "owl:Class",

    "labels": {
      "la": ["beneficium"],
      "de": ["Benefizium"]
    },
    "definition": "Kirchliche ...",

    "superclasses": [
      {"iri": "onto:EcclesiasticalLegalObject",
       "label": "Kirchliches Rechtsobjekt"}
    ],

    "restrictions": [
      {
        "property": "onto:hasHolder",
        "operator": "some",
        "filler": "onto:Person",
        "manchester": "hasHolder some Person"
      }
    ],

    "shacl_constraints": [
      {
        "path": "onto:hasHolder",
        "min_count": 1,
        "class": "onto:Person"
      }
    ],

    "usage": {
      "subclass_count": 4,
      "restriction_reference_count": 12,
      "shape_reference_count": 2
    }
  }]
}
```

`include` sollte steuern, ob beispielsweise `subclasses`, `equivalents`, `restrictions`, `shapes`, `usage` und `annotations` überhaupt übertragen werden. So bekommt ein Annotator typischerweise nur 300–800 Tokens statt automatisch die gesamte Ontologieumgebung.

### `expand_term`: Slice, aber relation-aware

Ein generisches `get_slice(depth=N)` ist bequem, aber als Agenteninterface zu grob. **Meine Empfehlung** wäre, es inhaltlich einzuschränken:

```json
{
  "iri": "onto:Benefice",
  "relations": [
    "subClassOf",
    "equivalentClass",
    "restrictionProperty",
    "domainOf",
    "rangeOf"
  ],
  "direction": "both",
  "depth": 1,
  "limit": 30
}
```

Default sollte `depth=1`, serverseitiges Maximum normalerweise `2` sein. Tiefe drei ist für Ontologiearbeit gelegentlich sinnvoll, sollte aber bewusst angefordert werden.

**Evidenz.** Bei Think-on-Graph verbesserte mehr Suchbreite und -tiefe zunächst die Leistung, doch die Gewinne nahmen jenseits von Tiefe drei ab, während die Kosten linear mit der Tiefe stiegen; die Autoren wählten deshalb Breite und Tiefe drei als KGQA-Default. citeturn19view2 Das ist kein direkter OWL-Benchmark, stützt aber die allgemeine These, dass unbegrenzte Nachbarschaftsexpansion eine schlechte Default-Operation ist.

### `list_applicable_properties`: Begründungen statt Boolescher „Erlaubtheit“

Dieses Tool würde ich etwas anders gestalten, als sein Name nahelegt. Bei OWL bedeutet `rdfs:domain` **nicht**, dass eine Property ausschließlich für Instanzen dieser Klasse „erlaubt“ ist. Die Verwendung einer Property kann vielmehr die Klassenzugehörigkeit inferieren; das W3C weist ausdrücklich darauf hin, dass Domain und Range keine Validierungsconstraints sind. citeturn22view0turn22view1 SHACL und OWL dürfen deshalb in der Tool-Antwort nicht vermischt werden.

Besser:

```json
{
  "class": "onto:Benefice",
  "properties": [{
    "iri": "onto:hasHolder",
    "label": "hat Inhaber",
    "kind": "owl:ObjectProperty",
    "range": ["onto:Person"],

    "relevance": [
      {"basis": "explicit_domain", "class": "onto:Benefice"},
      {"basis": "shacl_path", "shape": "onto:BeneficeShape"},
      {"basis": "owl_restriction", "expression": "hasHolder some Person"}
    ],

    "constraints": {
      "shacl": {"min_count": 1},
      "owl": [{"operator": "some", "filler": "onto:Person"}]
    }
  }]
}
```

Damit kann der Agent korrekt zwischen **„dieser Property ist hier ontologisch relevant“**, **„SHACL verlangt/verbietet etwas“** und **„OWL erlaubt eine Inferenz“** unterscheiden.

### `validate_assertions`: der wichtigste Zusatz zu Ihren heutigen Primitiven

Dieses Tool würde ich klar priorisieren. Das LLM soll nicht selbst aus mehreren Cards rekonstruieren müssen, ob eine vorgeschlagene Annotation strukturell plausibel ist.

Beispiel:

```json
{
  "subject_class": "onto:Benefice",
  "assertions": [
    {
      "property": "onto:hasHolder",
      "object_class": "onto:Person"
    }
  ]
}
```

Antwort:

```json
{
  "status": "compatible",
  "checks": {
    "identifiers_exist": true,
    "range_compatible": true,
    "owl_consistent": true,
    "shacl": "conforms"
  },
  "warnings": [],
  "graph_version": "ontology@8d3f20a"
}
```

Wichtig wäre eine feinere Statusmenge als `valid/invalid`: etwa `entailed`, `compatible`, `owl_inconsistent`, `shacl_violation`, `unknown_due_to_open_world`. Gerade bei OWL verhindert das falsche negative Urteile.

Für Ontologie-Proposals kann dieselbe Idee als `validate_proposal` erweitert werden: Existiert ein naher Term bereits? Entsteht eine unbefriedigbare Klasse? Kollidieren Domain/Range, Disjointness oder Shape? Welche existierenden Axiome wären betroffen?

### Was ich nicht als Standardtool exponieren würde

**Freies `run_sparql` sollte nicht zum regulären Annotator-Toolset gehören.** GraSP-MCP liefert hierfür die bislang direkteste experimentelle Evidenz: Das reine SPARQL-Execution-MCP brachte keine Qualitätsverbesserung; die Grounding-Tools machten den Unterschied. citeturn18view0turn18view3

SPARQL kann selbstverständlich intern zur Implementierung dienen oder als separater, read-only Experten-/Debugkanal existieren. Praktische RDF-MCP-Systeme zeigen beide Muster: Der SIB-SPARQL-MCP stellt etwa `access_sparql_resources`, `get_resources_info` und `execute_sparql` zur Verfügung und kombiniert Query-Ausführung mit der gezielten Beschaffung von Query-Beispielen und Klassenschema. citeturn16view7 Ein aktueller Forschungsbenchmark für agentisches SPARQL deckt Endpoint-Discovery, Schemaexploration und Query-Formulierung getrennt ab; in 5.814 Agent-Runs war detailliertere Schema-Metadatenexposition dabei keineswegs automatisch besser. citeturn16view6

## Darstellung für das LLM

### Empfehlung: JSON außen, Triple-Struktur innen, Manchester bei OWL-Ausdrücken

In der gefundenen Literatur gibt es **keinen überzeugenden kontrollierten 2023–2026-Benchmark, der speziell für OWL-Agenten Turtle gegen Manchester Syntax gegen JSON-Term-Cards gegen natürlichsprachliche Cards vergleicht**. Deshalb wäre eine Behauptung wie „JSON ist nachweislich 17 % besser als Turtle“ derzeit nicht seriös.

Es gibt aber starke angrenzende Evidenz dafür, dass die Serialisierung erheblich ist. *Talk Like a Graph* zeigt über GraphQA, dass allein die Wahl der Graph-Textrepräsentation je nach Aufgabe Leistungsunterschiede von 4,8 % bis 61,8 % verursachen kann. citeturn21view0 Think-on-Graph verglich Triple-, Sequenz- und Satzdarstellung direkt: Auf WebQSP erreichte die Triple-Repräsentation 76,2, Sequenzen 73,2 und natürlichsprachliche Sätze 73,0; auf CWQ waren es 58,8, 57,2 und 58,6. Die Autoren bewerten die Triple-Repräsentation als effizienteste der getesteten Darstellungen. citeturn19view1

Daraus würde ich für Ihren Fall folgende Hierarchie ableiten:

| Format | Default? | Einschätzung |
|---|---:|---|
| **Kompaktes JSON** | **Ja** | beste API-Hülle: typisiert, stabile Feldnamen, Pagination/Versionierung/Truncation explizit |
| **Triple-/Edge-Arrays** | **Ja, innerhalb JSON** | sehr gut für kleine Nachbarschaften und Richtung |
| **Manchester Syntax** | **Ja, als Zusatzfeld für OWL-Ausdrücke** | kompakte, menschenlesbare Darstellung komplexer Klassen-/Property-Ausdrücke |
| **Natural-Language Summary** | optional | ein Satz zur Orientierung, aber nicht semantische Quelle |
| **Turtle** | on demand | gut für Audit, Entwickler, exakte RDF-Ansicht; nicht mein Default für Agent-Lookup |

Turtle ist laut W3C eine kompakte textuelle Serialisierung eines vollständigen RDF-Graphen, und Manchester ist eine offizielle alternative OWL-2-Syntax. citeturn15view6turn15view5 Der W3C-Primer zeigt dieselben OWL-Axiome unmittelbar nebeneinander in Functional, RDF/XML, Turtle, Manchester und OWL/XML; beispielsweise wird eine Property-Domain in Manchester direkt als `Domain: Man` dargestellt. citeturn22view0

**Meine Designmeinung** ist deshalb: Nutzen Sie Manchester **lokal dort, wo es semantischen Mehrwert bringt**, aber machen Sie nicht die gesamte Antwort zu einem Manchester-Dokument. Das LLM braucht zugleich Metadaten wie Graph-Version, Herkunft der Constraint, Cursor, Truncation und Usage Counts; hierfür ist ein Objektformat wesentlich natürlicher.

### Warum ich keine reinen Natural-Language-Cards nehmen würde

Natürlichsprachliche Cards sind angenehm lesbar, verwischen aber leicht wichtige Unterscheidungen:

> „`hasHolder` gilt für Benefice und erwartet Person“

kann vom Modell als harte Constraint verstanden werden, obwohl ein OWL-Domainaxiom eine Inferenzregel und ein SHACL-Target tatsächlich eine Validierungsbedingung sein können. citeturn22view0

Besser sind typisierte Felder:

```json
{
  "owl_domain": ["onto:Benefice"],
  "owl_range": ["onto:Person"],
  "shacl": {"min_count": 1}
}
```

Natural Language darf als redundantes `summary` hinzukommen, sollte aber nicht die einzige Darstellung sein.

### Tokenökonomie

Hier ist die wissenschaftliche Evidenz dünner als oft angenommen. Die ToG-Ergebnisse sprechen für knappe Triple-Formate gegenüber verbalisierter Graphinformation, und ToG berichtet ausdrücklich, dass naturalisierte Relation Chains zu übermäßig langen Prompts führen konnten. citeturn19view0 Eine universelle Rangfolge „Manchester < Turtle < JSON“ in Tokens existiert dagegen nicht; sie hängt außerdem vom Modell-Tokenizer, IRI-Längen, Prefixes und JSON-Feldnamen ab.

Deshalb würde ich **Tokenkosten empirisch für Ihre realen Cards messen**, nicht theoretisch schätzen. Gleichzeitig sollten die Tools unabhängig vom Modell folgende Größenbegrenzungen haben:

```json
{
  "detail": "brief",
  "limit": 8,
  "include": ["definition", "superclasses", "restrictions"]
}
```

und jede Antwort:

```json
{
  "truncated": true,
  "omitted_counts": {
    "subclasses": 43,
    "usage": 187
  },
  "next_cursor": "..."
}
```

enthalten.

Für Pagination empfehle ich **opaque cursor pagination** statt `page=17`: Cursor plus `graph_version` ermöglicht stabile, reproduzierbare Iterationen über genau denselben Ontologiesnapshot. Lange IRIs sollten über CURIEs angezeigt werden, die kanonische IRI aber zumindest einmal beziehungsweise maschinenlesbar mitgeliefert werden.

## Loop-Steuerung, Stopping und Budgets

### Semantisches Stoppen vor dem harten Limit

Think-on-Graph implementiert genau den gewünschten Mechanismus: Nach einer Explorationsrunde wird das Modell gefragt, ob die bisher gefundenen Graph-Tripel zur Beantwortung ausreichen; wenn ja, endet die Exploration vor der maximalen Tiefe. citeturn16view1 Im theoretischen Worst Case benötigt ToG bei Breite \(N\) und Tiefe \(D\) bis zu \(2ND+D+1\) LLM-Aufrufe; bei \(N=D=3\) sind dies 22. Wegen Early Stopping lagen die berichteten Mittelwerte je nach Benchmark jedoch bei etwa 7,6 bis 14,3 Calls. citeturn16view2 ToG-2 verwendet ebenfalls eine „Examine and Reason“-Phase: Ist die Evidenz vollständig und logisch kohärent genug, endet die Schleife; andernfalls wird eine neue Suchfrage erzeugt. citeturn20view0

Für Ontologie-Lookup würde ich diesen Mechanismus **nicht als freies „Fühle ich mich jetzt sicher?“** implementieren, sondern als strukturierte Coverage-Prüfung.

Für eine Annotation etwa:

```json
{
  "lookup_status": {
    "mention_terms_grounded": true,
    "relation_properties_grounded": true,
    "ambiguities_remaining": 0,
    "constraints_checked": true,
    "missing_schema_concepts": [],
    "ready": true
  }
}
```

Für einen Ontologie-Vorschlag:

```json
{
  "lookup_status": {
    "duplicate_search_done": true,
    "candidate_parents_checked": true,
    "affected_properties_checked": true,
    "nearby_terms_compared": true,
    "existing_usage_checked": true,
    "proposal_validated": true,
    "ready": true
  }
}
```

Das ist kein Chain-of-Thought-Protokoll, sondern ein **kontrollierbarer Task-State**.

### Hard Caps als Sicherheitsnetz

**Empfehlung, nicht publizierte Evidenz:** Als Startkonfiguration würde ich unterschiedliche Budgets für Annotation und Ontologieentwicklung setzen:

| Task | Soft Budget | Hard Budget | Expansion |
|---|---:|---:|---:|
| Dokumentannotation | etwa 4 Toolcalls | **7 Calls** | max. 2 Expansion-Schritte |
| Ontologie-Proposal | etwa 6 Calls | **12 Calls** | max. 3 gezielte Expansionen |
| Tool-Result-Kontext | ~2–4k Tokens | ~4–8k Tokens | taskabhängig |

Diese konkreten Zahlen sollten nach Ihren eigenen Pareto-Kurven kalibriert werden; sie sind **meine Startwerte**, keine aus einem Benchmark übertragbaren Konstanten.

Der Controller sollte zusätzlich abbrechen bei:

**No gain:** Zwei aufeinanderfolgende Lookups liefern keine neuen relevanten IRIs, Constraints oder Disambiguierungsinformation.

**Loop:** identischer `tool + normalized_arguments`-Hash wird ohne veränderten Cursor erneut aufgerufen.

**Pagination runaway:** derselbe Ergebnisraum wird mehr als beispielsweise zwei Seiten weitergelesen, ohne dass ein Kandidat in die engere Auswahl kommt.

**Irreducible ambiguity:** zwei plausible Terms bleiben nach Card + Parent/Restriction-Vergleich semantisch nicht unterscheidbar. Dann ist `needs_human` besser als weitere zehn Calls.

**Budget exhaustion:** Das Modell muss mit einem expliziten Status enden, zum Beispiel `unresolved_due_to_budget`, statt fehlende Ontologieinformation zu erfinden.

GraSP-MCP unterstützt genau die zugrunde liegende Idee, Fehler als strukturierte Reparatursignale zurückzugeben, und begrenzt die Aufgabe durch einen kleinen, verifizierbaren Tool-Workflow statt durch eine monolithische Query-Generation. citeturn18view2

### Nicht jeden Lookup als eigenen LLM-Turn bezahlen

Die wichtigste Kostenoptimierung ist wahrscheinlich **Batching**, nicht aggressiveres Pruning. `get_terms(["A","B","C"])` sollte mehrere Kandidaten in einem Call vergleichen können. ToG-2 fasst ebenfalls Relation-Selektion für mehrere aktuelle Entitäten in einem Prompt zusammen, gerade um API-Aufrufe zu reduzieren. citeturn20view0

Auch deterministische Arbeit gehört auf den Server: Prefix-Auflösung, Vererbung, Domain/Range-Berechnung, Shape-Aggregation, Usage Counts, Reasoner-Abfragen und Duplicate-Checks sollten keine zusätzlichen LLM-Schritte benötigen.

## Wann reiner Tool-Lookup Retrieval unterliegt

### Tool-only ist stark, solange die Frage bereits auf Ontologiebegriffe abbildbar ist

Für Ihre kanonische TBox hat Tool-Lookup einen systematischen Vorteil: Ist das richtige IRI einmal gefunden, können Hierarchie, Axiome, Restrictions und Shapes **exakt aus dem Graphen** gelesen werden. Eine Embedding-Nähe sollte dafür kein Ersatz sein.

Das Problem liegt davor: **Wie findet der Agent den richtigen Einstiegsterm?**

StructGPT zeigt, dass die Auswahl relevanter Relationen selbst bei vorhandenem KG-Zugriff ein dominanter Fehler sein kann. citeturn16view4 Think-on-Graph zeigt außerdem einen Trade-off: BM25 oder SentenceBERT können das LLM-Pruning stark verbilligen, verursachten in den dortigen KGQA-Experimenten aber deutliche Qualitätsverluste gegenüber LLM-basiertem Pruning. citeturn19view2 Das spricht weder gegen sparse noch gegen dense Retrieval; es spricht dagegen, **Retrieval-Scores als semantische Entscheidung zu behandeln**.

### Situationen, in denen Lookup allein schwach wird

**Meine Einschätzung für Ihren Korpus:** Pure Lookup wird vor allem dann verlieren, wenn die historischen Dokumente Ausdrücke verwenden, die nicht hinreichend in den Ontologie-Annotationen lexicalisiert sind: mittelalterliche lateinische Varianten, deutsche historische Terminologie, Abkürzungen, indirekte Umschreibungen oder Begriffe, deren moderne Ontologiebezeichnung semantisch passt, lexikalisch aber weit entfernt ist.

Ein zweiter Fall sind Ontologie-Proposals. Die Frage „Welche bestehende Klasse beschreibt diesen Inhalt?“ kann rein im TBox beantwortbar sein. Die Frage „Ist dieses Phänomen im Korpus häufig und systematisch genug, dass wir einen neuen Term brauchen?“ benötigt dagegen **Korpus-Evidenz**, die die Ontologie selbst nicht enthält.

Genau hier zeigt ToG-2 den Nutzen des Hybrids: Der Ansatz alterniert strukturierten KG-Zugriff mit unstrukturiertem Text-Retrieval; auf den untersuchten wissensintensiven Benchmarks übertraf die Kombination sowohl Vanilla-RAG-artige als auch rein graphbasierte Varianten und erzielte mit GPT-3.5 auf sechs von sieben Datensätzen den berichteten Bestwert. citeturn20view0 ODKE+ verfolgt bei Information Extraction ein verwandtes Prinzip: Statt die gesamte Ontologie in den Prompt zu legen, generiert es dynamisch typangepasste Ontologie-Snippets; das System wurde auf mehr als neun Millionen Wikipedia-Seiten eingesetzt und berichtet 19 Millionen hochkonfidente Fakten bei 98,8 % Precision. citeturn16view10 Das ist keine direkte Validierung Ihres Designs, aber gute Evidenz für **task-spezifische Schema-Snippets statt Vollschema-Kontext**.

### Der kleinste Hybrid, den ich hinzufügen würde

Ich würde **nicht** sofort wieder Graph-RAG aufbauen. Der beste nächste Schritt ist ein winziger Candidate Retriever:

> **Embedding-/sparse Index nur über Term-Metadaten:**  
> `prefLabel + altLabel + definition + selected annotations`,  
> ein Dokument pro Ontologieterm.

Der Ablauf:

```text
Dokumentphrase
   │
   ├─ exact / prefix / trigram / BM25
   │
   └─ falls ungenügend: embedding candidate search
             │
             v
        5–10 IRIs
             │
             v
      get_terms(IRIs)
             │
             v
   exakte OWL-/SHACL-Prüfung
```

Der Vektorindex bekommt **keine Autorität** über Hierarchie, Restrictions, Domain/Range oder SHACL. Diese werden immer aus dem versionierten RDF-Graphen nachgeladen.

Dieses Muster passt auch zu Tool-Systemen außerhalb von KGs. Gorilla berichtet, dass Retrieval über API-Dokumentation die Anpassung an geänderte APIs verbessert und Halluzinationen reduziert. citeturn16view9 ToolLLM musste bei einem Katalog von 16.464 realen APIs ebenfalls Retrieval/Selektion vor der eigentlichen Tool-Nutzung adressieren. citeturn16view8 Daraus lässt sich vorsichtig ableiten: **Retrieval ist besonders wertvoll für Discovery in großen/lexikalisch heterogenen Suchräumen; verifizierbare Tools sind besser für die anschließende semantische Operation.**

Für Ihren Server ohne GPU ist dieses Design außerdem attraktiv, weil der Index winzig im Vergleich zu 160.000 Volltextdokumenten oder einem Graph-RAG-Index ist. Lexical/BM25 sollte ohnehin vorhanden sein; ein Dense-Index kann optional vorab berechnet oder mit einem kleinen CPU-tauglichen Encoder betrieben werden. Welche Dense-Komponente die historischen lateinisch-deutschen Varianten tatsächlich verbessert, sollte Ihre Evaluation entscheiden.

### Korpus-Retrieval separat vom Ontologie-Retrieval halten

Für Ontologie-Proposals würde ich später eher ein separates Tool ergänzen:

```text
search_corpus_examples(
  query?,
  ontology_term_iri?,
  language?,
  limit=8
)
```

als Ontologie und 160.000 Dokumente wieder in einen gemeinsamen Graph-RAG-Raum zu mischen.

Das erhält eine wichtige epistemische Trennung:

**Ontologie-Tool:** „Was sagt die aktuelle kanonische Modellierung?“

**Korpus-Tool:** „Welche historischen Evidenzen gibt es?“

**Proposal-Agent:** „Soll die Modellierung angesichts dieser Evidenz verändert werden?“

Diese Trennung ist aus meiner Sicht architektonisch wichtiger als die Wahl eines bestimmten Embedding-Modells.

## Evaluation für Annotation und Ontologie-Proposals

Die Evaluation sollte nicht nur „Final Answer Accuracy“ messen. Sonst wissen Sie nicht, ob der Agent die richtigen Ontologieteile gefunden, unnötig viel geladen oder nur zufällig das richtige Ergebnis erzeugt hat. GraSP-MCP misst deshalb neben Exact Match und F1 auch Execution Success und Empty-Result-Rate und zeigt sogar, dass hohe technische Ausführbarkeit nicht mit semantisch richtigen Antworten gleichzusetzen ist: Im GPT-5-Experiment lag SPARQL Execution Success bei 94,6 %, Exact Match aber nur bei 37,4 %. citeturn18view3

### Lookup-Ebene

Erstellen Sie pro Gold-Task nicht nur eine Gold-Annotation, sondern zusätzlich ein **Gold Evidence Set**:

\[
G = \{\text{Klassen, Properties, Restrictions/Shapes, die ein Experte zur Entscheidung benötigt}\}.
\]

Dann messen Sie:

| Metrik | Bedeutung |
|---|---|
| `search Recall@5/@10` | erscheint der benötigte Term früh genug? |
| `MRR` | Rang des ersten richtigen Terms |
| **needed-term recall** | Anteil der Gold-IRIs, die der Agent überhaupt geladen hat |
| **lookup precision / utilization** | Anteil geladener IRIs, die in Entscheidung/Begründung tatsächlich gebraucht wurden |
| calls-to-first-correct-term | Lookup-Effizienz |
| calls-to-sufficiency | wie viele Iterationen bis vollständige Evidenz vorliegt |
| redundant-call rate | wiederholte oder nutzlose Calls |
| ontology-result tokens | Kosten des Lookup-Kontexts |
| latency / cost per document | operative Kosten |

Die für Ihr Ziel besonders aussagekräftige Kennzahl wäre:

\[
\text{Evidence Utilization}
=
\frac{|\text{geladene Ontologieterme, die final benötigt werden}|}
     {|\text{alle geladenen Ontologieterme}|}.
\]

Graph-RAG-Systeme können bei Recall gut aussehen, aber bei dieser Größe sehr schlecht abschneiden, weil sie viele unbenutzte Ontologiefragmente mitsenden.

### Annotationsebene

Für die Endannotation würde ich mindestens messen:

**Term Precision / Recall / F1 auf IRI-Ebene**, getrennt für Klassen, Object Properties und Data Properties.

**Grounding validity:** Anteil ausgegebener IRIs, die in exakt der verwendeten Ontologieversion existieren.

**Property-selection accuracy:** richtige Relation plus richtige Richtung.

**Constraint conformity:** SHACL-Konformität sowie separat OWL-Konsistenz. Diese beiden Größen dürfen wegen der unterschiedlichen Semantik nicht zusammengeworfen werden; insbesondere sind OWL Domain/Range keine Validierungsconstraints. citeturn22view1

**Missing-term detection:** Anteil der Fälle, in denen das Gold tatsächlich „kein existierender Term passt“ lautet und der Agent dies korrekt erkennt.

**False-new-term rate:** Agent meldet ein Ontologie-Gap, obwohl ein existierender Term hinreichend ist.

Gerade die letzten beiden Größen sind für Ihr kollaboratives Szenario wichtiger als klassisches Entity-Linking.

### Ontologie-Proposals

Hier würde ich eine zweistufige Metrik verwenden.

Automatisch prüfbar sind: syntaktische/Axiom-Gültigkeit, Existenz aller Referenz-IRIs, Reasoner-Konsistenz, neu erzeugte unbefriedigbare Klassen, SHACL-Konflikte, Duplicate-/Near-Duplicate-Terms, Domain/Range-/Signature-Prüfung sowie ob alle betroffenen existierenden Axiome tatsächlich inspiziert wurden.

Danach braucht es Expert Review. Die zentrale Metrik sollte **Acceptance Rate ohne substanzielle Änderung** sein, ergänzt um „accept with minor edit“, „major edit“ und „reject“. Zusätzlich würde ich den Ablehnungsgrund klassifizieren: Duplicate, falscher Parent, falsche Granularität, falsche Property, zu wenig Korpus-Evidenz, semantisch unklar, Scope-Verletzung.

So lässt sich später feststellen, **welche Lookup-Operation vor einem typischen Fehler gefehlt hat**.

### Das eigentliche A/B/C/D-Experiment

Ich würde auf einem fixierten Ontologie-Snapshot dieselben Dokumente und dasselbe LLM gegen vier Bedingungen laufen lassen:

| Variante | Kontextstrategie |
|---|---|
| **A – bestehender Baseline** | heutiges Graph-RAG / LightRAG-artiges Retrieval |
| **B – Agentic exact** | nur `search_terms` lexical + Ontologie-Tools |
| **C – Agentic hybrid** | B + kleines Embedding-Retrieval über Labels/Definitionen |
| **D – eager slice** | konventioneller vorab geladener lokaler Ontologie-Slice |

Dokumente sollten nach **Latein/Deutsch, häufige/seltene Ontologieterme, eindeutige/mehrdeutige Fälle und bestehender Term/Ontologie-Gap** stratifiziert werden. Das ist bei Ihrem Korpus wichtiger als eine einzige globale Accuracy.

Die Hauptauswertung sollte als **Quality-vs-Cost-Pareto-Kurve** erfolgen:

\[
x = \text{LLM + Tool Tokens bzw. Kosten/Dokument}
\]

\[
y = \text{Annotation-F1 oder Proposal-Acceptance}
\]

plus `p50/p95 calls`, `p50/p95 latency` und missing-term recall.

**Meine Go/No-Go-Regel:** Tool-only ist gewonnen, wenn es bei gleicher oder besserer Annotation-/Proposal-Qualität den Ontologie-Kontext und die Infrastruktur deutlich reduziert. Der kleine Hybrid ist gerechtfertigt, wenn er gegenüber lexical-only eine statistisch relevante Verbesserung bei `needed-term recall` erzielt, **ohne** die Evidence Utilization deutlich zu verschlechtern. Ein vollständiges Graph-RAG würde ich erst wieder in Betracht ziehen, wenn selbst der kleine Hybrid insbesondere bei Multi-Hop- oder Corpus-to-Ontology-Aufgaben systematisch verliert.

## Konkrete Zielarchitektur

Aus den Befunden ergibt sich für mich folgende Architektur:

```text
                     ┌─────────────────────────┐
Document ───────────►│       LLM Agent         │
                     │                         │
                     │ task state / budget     │
                     └───────────┬─────────────┘
                                 │
                     ┌───────────▼─────────────┐
                     │ Ontology Tool Service   │
                     │                         │
                     │ search_terms            │
                     │ get_terms               │
                     │ expand_term             │
                     │ list_applicable_props   │
                     │ validate_assertions     │
                     │ get_term_usage          │
                     └───────────┬─────────────┘
                                 │
                 ┌───────────────▼───────────────┐
                 │ canonical versioned RDF graph │
                 │ OWL + SHACL + annotations     │
                 └───────────────────────────────┘

Optional candidate discovery only:
        labels + altLabels + definitions
                     │
          lexical / small vector index
                     │
                     └──► candidate IRIs only

Optional proposal evidence:
             historical corpus index
                     │
            search_corpus_examples
```

**Evidenzbasis für diese Entscheidung.** Die Literatur von 2023 bis 2026 verschiebt sich recht klar weg von „alles Relevante vorab in den Prompt kippen“ hin zu **iterativem Lesen, Graph-Exploration, Grounding, Verifikation und selektiver Kontextbeschaffung**: StructGPT kapselt strukturierte Daten hinter iterativen Interfaces; ToG exploriert den KG adaptiv; RoG groundet zunächst Reasoning Paths; ToG-2 koppelt strukturierte und unstrukturierte Retrieval-Schritte; GraSP-MCP zeigt experimentell, dass die Semantik der Tool-Oberfläche wichtiger sein kann als bloßer Zugang zu SPARQL. citeturn19view3turn16view5turn20view0turn18view0

**Meine stärkste Empfehlung** ist deshalb, den Umbau in zwei Schritten vorzunehmen:

Zuerst implementieren Sie **tool-only mit lexical grounding, strukturierten JSON-Cards und `validate_assertions`**, messen dabei jeden Lookup. Erst wenn die Logs zeigen, dass relevante Terme trotz guter Labels/Definitionen nicht gefunden werden, ergänzen Sie **einen sehr kleinen semantischen Candidate Retriever über Termtexte**. Das hält den Graph selbst deterministisch, versionierbar und kontrollierbar und verlagert Approximation genau dorthin, wo sie nützt: auf das Finden potenzieller IRIs, nicht auf die Interpretation der Ontologie.

## Evidenzlage und Primärquellen

**Think-on-Graph — Sun et al. (2023/2024).** Iterative agentische KG-Exploration, Beam Search, Sufficiency-Stop, Kosten-/Tiefen-Ablationen und Repräsentationsvergleich. citeturn15view0turn19view1  
[arXiv: Think-on-Graph](https://arxiv.org/abs/2307.07697)

**StructGPT — Jiang et al. (2023).** Iterative Reading-then-Reasoning über spezialisierte Interfaces für KGs, Tabellen und Datenbanken; besonders relevant für die Granularität der Tools. citeturn19view3turn16view4  
[arXiv: StructGPT](https://arxiv.org/abs/2305.09645)

**Reasoning on Graphs / RoG — Luo et al. (ICLR 2024).** Planning–Retrieval–Reasoning mit KG-gegroundeten Relation Paths. citeturn16view5  
[arXiv: Reasoning on Graphs](https://arxiv.org/abs/2310.01061)

**Think-on-Graph 2.0 — Ma et al. (2024/ICLR 2025).** Eng gekoppeltes Retrieval aus KG und unstrukturierten Dokumenten; wichtigste Quelle für die Hybridfrage. citeturn20view0  
[arXiv: Think-on-Graph 2.0](https://arxiv.org/abs/2407.10805)

**GraSP-MCP — Tahmid, Sabir & Aboulnaga (VLDB TaDA 2026).** Direkter Vergleich verschiedener MCP-Tool-Oberflächen für SPARQL; die stärkste gefundene Evidenz für kleine Grounding-/Schema-/Validation-Tools statt `run_sparql` allein. citeturn18view0turn18view2turn18view3  
[Paper: From Transport to Grounding](https://tabular-data-analysis.github.io/tada2026/papers/TaDA26_10.pdf)

**Agentic SPARQL (2026).** Benchmark für MCP-Agenten mit Endpoint Discovery, Schema Exploration und federierter SPARQL-Formulierung; 5.814 Agent-Runs. citeturn16view6  
[arXiv: Agentic SPARQL](https://arxiv.org/abs/2603.06582)

**SIB Swiss SPARQL MCP.** Praktische MCP-Implementierung des Swiss Institute of Bioinformatics mit Schema-/Resource-Lookup und SPARQL-Ausführung. citeturn16view7  
[GitHub: sib-swiss/sparql-mcp](https://github.com/sib-swiss/sparql-mcp)

**Talk Like a Graph — Fatemi, Halcrow & Perozzi (ICLR 2024).** Kontrollierte Experimente dazu, wie stark Graph-Text-Encoding die LLM-Reasoning-Leistung beeinflussen kann. citeturn21view0  
[arXiv: Talk Like a Graph](https://arxiv.org/abs/2310.04560)

**ODKE+ (2025).** Ontology-guided Extraction mit dynamisch erzeugten, typangepassten Ontologie-Snippets statt vollständigem Schema-Kontext. citeturn16view10  
[arXiv: ODKE+](https://arxiv.org/abs/2509.04696)

**SPIRES / OntoGPT (2023).** Frühe produktionsnahe Ontology-grounded Extraction: schemaorientierte Prompts und anschließende Zuordnung zu Ontologie-IDs. citeturn15view10  
[arXiv: SPIRES](https://arxiv.org/abs/2304.02711)

**ToolLLM und Gorilla (2023).** Allgemeine Tool-use-Evidenz für Retrieval/Selektion bei großen Tool- bzw. API-Räumen und für dokumentgestütztes Grounding. citeturn16view8turn16view9  
[arXiv: ToolLLM](https://arxiv.org/abs/2307.16789) · [arXiv: Gorilla](https://arxiv.org/abs/2305.15334)

**W3C OWL 2 Primer und RDF Turtle.** Maßgebliche Spezifikationen für OWL-Semantik, Domain/Range und die konkreten Syntaxvarianten; insbesondere wichtig, um OWL-Inferenz nicht versehentlich wie SHACL-Validierung zu behandeln. citeturn22view0turn15view6  
[W3C OWL 2 Primer](https://www.w3.org/TR/owl2-primer/) · [W3C RDF 1.1 Turtle](https://www.w3.org/TR/turtle/)