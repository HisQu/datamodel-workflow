# MVP 2 · Starting the intangibles data model

Status: proposed, 2026-10-20 · Part of [MVP 2](scope.md)

Johannes's view: the data modelling is the hard part; once the model exists, filling it
with LLMs is quick. So MVP 2 shows how a team *starts* a model with DMW: from the
researcher's questions (top-down) and from the reports (bottom-up), on top of existing
standards, in small reviewed steps. This document gives the starting point: the method,
the standards and their licences, a small seed module, shapes, competency questions and
annotation labels. Everything here is a seed to be changed in the demo, not a finished
model.

## DM-1 · How a team starts, step by step

```mermaid
flowchart LR
  Q[Researcher's questions] --> CQ[Competency questions<br/>draft, decide, check]
  STD[Standards: IAS 38, IAS 36,<br/>IFRS 3, ESRS S1, DRS 20] --> SEED[Seed module<br/>by identifiers, no import]
  R[Reports in DMW] --> MAP[Ingest a report:<br/>mark where intangibles appear]
  MAP --> FIND[Find disclosures<br/>in chapters, modelling mode]
  SEED --> FIND
  CQ --> FIND
  FIND -->|new terms, shapes, questions,<br/>an ABox example| REV[Review and merge]
  REV --> LINK[Link across parts and years]
  LINK --> REV
  REV -->|released version| EXT[Extraction mode<br/>over many chapters]
```

1. **Questions first.** The researcher's questions become competency questions, drafted
   with the agent and decided by people (seed Workflow "Draft competency questions",
   MVP 1). Some get SPARQL at once; others stay text until the model can answer them. An
   unanswerable question is a to-do for the model, visible in every check.
2. **Standards as a frame, not as a load.** The seed module names a few classes taken from
   the standards' own categories and cites them by identifier (IAS paragraph, XBRL concept
   name, ESRS disclosure requirement). Nothing is bulk-imported (DM-2).
3. **Look at the data.** For each report, the outline document is annotated with where
   intangibles are discussed: a cheap screening pass over a few hundred lines that tells the
   team which chapters to read.
4. **Annotate a few chapters per company** in modelling mode. What the labels do not cover
   shows up at once: emission rights, product approvals, data sets, customer bases. The
   agent proposes new terms, shapes, questions, and the chapter's ABox as an example, as one
   change set (MVP 1's machinery).
5. **Link** disclosures of the same thing across report parts (management report ↔ notes ↔
   sustainability statement) and across years. Links are model statements with evidence.
6. **Release and extract.** When the competency questions pass on the examples, the team
   releases the content version and runs extraction mode over many chapters.

## DM-2 · Standards to build on, and their licences

Checked on 2026-10-20. None of the accounting standards is published as RDF or OWL. The
rule that follows: **refer to standards by their identifiers; quote only texts whose reuse
is allowed; import only open ontologies.**

| Source | What exists | Licence | Use in MVP 2 |
|---|---|---|---|
| **IAS 38, IAS 36, IFRS 3** (texts) | EU-endorsed text in Commission Regulation (EU) 2023/1803 on EUR-Lex | "Reproduction allowed within the European Economic Area"; rights reserved outside | Quote definitions and paragraph numbers in the glossary and checklist artifacts, with the citation |
| **IFRS Accounting Taxonomy** | XBRL (schemas, linkbases), no RDF/OWL | IFRS Foundation copyright; free for non-commercial use such as preparing reports; other use (analysis, data services, products) needs a licence | **Not imported.** Concept names (`ifrs-full:Goodwill`) are cited as identifiers in an annotation property. Whether research use allows more is [Q-90](../open-questions.md#q-90--ifrs-taxonomy-for-research-use) |
| **ESRS** (texts) | Delegated Regulation (EU) 2023/2772 on EUR-Lex | EU legal text, reuse allowed with acknowledgement | Quote disclosure requirements (for example S1 own workforce) in the checklist |
| **ESRS XBRL taxonomy** (EFRAG, 2024) | XBRL, no RDF/OWL | "EFRAG's intellectual property"; no open licence found | Not imported; datapoint identifiers cited only |
| **WICI Intangibles Reporting Framework** (2016), **Wissensbilanz – Made in Germany**, MERITUM | PDF frameworks; WICI had an XBRL taxonomy in 2008 | no reuse licence stated | The general three-capital frame (human, organisational, relational capital) as class names; cited, not copied |
| **DRS 20** (German group management reports) | DRSC standard | DRSC copyright | Paragraph numbers cited (R&D reporting) |
| **PROV-O, Web Annotation, SKOS** | OWL/RDF (W3C) | W3C licences, permissive | PROV-O is already in DMW's core ontology; DMW's knowledge-data graph writes each statement's evidence with `prov:wasDerivedFrom`, so the model itself does not state it (DM-4) |
| **FIBO** | OWL, large | MIT | Not imported: no clear intangible-asset coverage found; too big for a demo |
| **LEI data (GLEIF)** | RDF available | open data (to verify) | Optional later: identify companies by LEI |

XBRL concept names in the seed are to be checked against the taxonomy version each
report's ESEF filing uses, when that matters (after MVP 2).

## DM-3 · The seed module `intangibles-core`

About twenty terms. Namespace `http://example.invalid/intangibles#` (prefix `ia:`), like
MVP 1's demo namespace; the project chooses its real base later (ADR-0012). Labels in
English and German, because the reports are German and the researcher may publish in
English.

```mermaid
flowchart TB
  IR[IntangibleResource] --> RIA[RecognisedIntangibleAsset]
  IR --> UIR[UnrecognisedIntangibleResource]
  IR --> RD[ResearchAndDevelopment]
  RIA --> GW[Goodwill]
  RIA --> CDC[CapitalisedDevelopmentCosts]
  RIA --> PL[PatentsAndLicences]
  RIA --> SW[SoftwareAndTechnology]
  RIA --> BR[AcquiredBrands]
  RIA --> CR[CustomerRelationships]
  RIA --> OIA[OtherIntangibleAssets]
  UIR --> HC[HumanCapital]
  UIR --> OC[OrganisationalCapital]
  UIR --> RC[RelationalCapital]
  D[Disclosure] --> QD[QuantitativeDisclosure]
  D --> QL[QualitativeDisclosure]
  QL --> AP[AccountingPolicyDisclosure]
  D --> IT[ImpairmentTestDisclosure]
  D -->|about| IR
  D -->|inReport| AR[AnnualReport] -->|reportingEntity| RE[ReportingEntity]
  D -->|inPart| RP[ReportPart]
  D -->|linkedTo, sameFigureAs,<br/>explains, continuesFrom| D
  QD -->|measure| M[Measure]
```

```turtle
@prefix ia:   <http://example.invalid/intangibles#> .
@prefix owl:  <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix prov: <http://www.w3.org/ns/prov#> .

<http://example.invalid/intangibles> a owl:Ontology ;
    rdfs:label "Intangibles in annual reports (MVP 2 seed)"@en .

# References to standards: identifiers only, no taxonomy is imported (DM-2).
ia:standardReference a owl:AnnotationProperty ; rdfs:label "standard reference"@en .
ia:xbrlConcept a owl:AnnotationProperty ; rdfs:label "XBRL concept"@en .
ia:triggerPhrase a owl:AnnotationProperty ; rdfs:label "trigger phrase"@en .

# Reports
ia:ReportingEntity a owl:Class ; rdfs:label "reporting entity"@en , "berichtendes Unternehmen"@de .
ia:AnnualReport a owl:Class ; rdfs:label "annual report"@en , "Geschäftsbericht"@de .
ia:ReportPart a owl:Class ; rdfs:label "report part"@en , "Berichtsteil"@de .
ia:ManagementReport a ia:ReportPart ; rdfs:label "management report"@en , "Lagebericht"@de .
ia:PrimaryStatements a ia:ReportPart ; rdfs:label "primary financial statements"@en , "Abschlussrechenwerke"@de .
ia:Notes a ia:ReportPart ; rdfs:label "notes"@en , "Anhang"@de .
ia:SustainabilityStatement a ia:ReportPart ; rdfs:label "sustainability statement"@en , "Nachhaltigkeitserklärung"@de .
ia:OtherPart a ia:ReportPart ; rdfs:label "other part"@en , "sonstiger Teil"@de .

ia:reportingEntity a owl:ObjectProperty , owl:FunctionalProperty ;
    rdfs:domain ia:AnnualReport ; rdfs:range ia:ReportingEntity .
ia:fiscalYear a owl:DatatypeProperty , owl:FunctionalProperty ;
    rdfs:domain ia:AnnualReport ; rdfs:range xsd:integer .

# Intangible resources
ia:IntangibleResource a owl:Class ; rdfs:label "intangible resource"@en , "immaterielle Ressource"@de ;
    skos:definition "A non-physical resource of the reporting entity that the report discusses, recognised on the balance sheet or not."@en .
ia:heldBy a owl:ObjectProperty ; rdfs:domain ia:IntangibleResource ; rdfs:range ia:ReportingEntity .

ia:RecognisedIntangibleAsset a owl:Class ; rdfs:subClassOf ia:IntangibleResource ;
    rdfs:label "recognised intangible asset"@en , "bilanzierter immaterieller Vermögenswert"@de ;
    skos:definition "An identifiable non-monetary asset without physical substance, or goodwill, recognised in the statement of financial position."@en ;
    ia:standardReference "IAS 38.8" , "IFRS 3.32" ; ia:xbrlConcept "ifrs-full:IntangibleAssetsAndGoodwill" .
ia:UnrecognisedIntangibleResource a owl:Class ; rdfs:subClassOf ia:IntangibleResource ;
    rdfs:label "unrecognised intangible resource"@en , "nicht bilanzierte immaterielle Ressource"@de ;
    owl:disjointWith ia:RecognisedIntangibleAsset .
ia:ResearchAndDevelopment a owl:Class ; rdfs:subClassOf ia:IntangibleResource ;
    rdfs:label "research and development"@en , "Forschung und Entwicklung"@de ;
    ia:standardReference "IAS 38.126" , "DRS 20.48" .

ia:Goodwill a owl:Class ; rdfs:subClassOf ia:RecognisedIntangibleAsset ;
    rdfs:label "goodwill"@en , "Geschäfts- oder Firmenwert"@de ;
    ia:standardReference "IFRS 3.32" , "IAS 36.134" ; ia:xbrlConcept "ifrs-full:Goodwill" ;
    ia:triggerPhrase "Geschäfts- oder Firmenwert" , "Firmenwert" , "goodwill" .
ia:CapitalisedDevelopmentCosts a owl:Class ; rdfs:subClassOf ia:RecognisedIntangibleAsset ;
    rdfs:label "capitalised development costs"@en , "aktivierte Entwicklungskosten"@de ;
    ia:standardReference "IAS 38.57" ; ia:xbrlConcept "ifrs-full:CapitalisedDevelopmentExpenditure" ;
    ia:triggerPhrase "aktivierte Entwicklungskosten" , "Aktivierungsquote" , "capitalised development costs" .
ia:PatentsAndLicences a owl:Class ; rdfs:subClassOf ia:RecognisedIntangibleAsset ;
    rdfs:label "patents, licences and product rights"@en , "Patente, Lizenzen und Produktrechte"@de ;
    ia:standardReference "IAS 38.119" ;
    ia:triggerPhrase "Patente" , "Lizenzen" , "Produktrechte" , "Schutzrechte" .
ia:SoftwareAndTechnology a owl:Class ; rdfs:subClassOf ia:RecognisedIntangibleAsset ;
    rdfs:label "software and technology"@en , "Software und Technologie"@de ;
    ia:standardReference "IAS 38.119" ; ia:xbrlConcept "ifrs-full:ComputerSoftware" ;
    ia:triggerPhrase "Software" , "Technologie" .
ia:AcquiredBrands a owl:Class ; rdfs:subClassOf ia:RecognisedIntangibleAsset ;
    rdfs:label "acquired brands and trademarks"@en , "erworbene Marken"@de ;
    ia:standardReference "IAS 38.119" , "IAS 38.63" ; ia:xbrlConcept "ifrs-full:BrandNames" ;
    ia:triggerPhrase "Marken" , "Markenrechte" , "brands" .
ia:CustomerRelationships a owl:Class ; rdfs:subClassOf ia:RecognisedIntangibleAsset ;
    rdfs:label "customer relationships"@en , "Kundenbeziehungen"@de ;
    ia:standardReference "IFRS 3.B31" ;
    ia:triggerPhrase "Kundenbeziehungen" , "Kundenstamm" .
ia:OtherIntangibleAssets a owl:Class ; rdfs:subClassOf ia:RecognisedIntangibleAsset ;
    rdfs:label "other intangible assets"@en , "sonstige immaterielle Vermögenswerte"@de ;
    ia:xbrlConcept "ifrs-full:OtherIntangibleAssets" .

ia:HumanCapital a owl:Class ; rdfs:subClassOf ia:UnrecognisedIntangibleResource ;
    rdfs:label "human capital"@en , "Humankapital"@de ;
    skos:scopeNote "Employees' skills, experience, training and engagement."@en ;
    ia:standardReference "ESRS S1" .
ia:OrganisationalCapital a owl:Class ; rdfs:subClassOf ia:UnrecognisedIntangibleResource ;
    rdfs:label "organisational capital"@en , "Strukturkapital"@de ;
    skos:scopeNote "Processes, IT systems, data, know-how and culture the entity keeps when people leave."@en .
ia:RelationalCapital a owl:Class ; rdfs:subClassOf ia:UnrecognisedIntangibleResource ;
    rdfs:label "relational capital"@en , "Beziehungskapital"@de ;
    skos:scopeNote "Relationships with customers, suppliers and partners, and reputation, as far as not recognised."@en .

# Disclosures
ia:Disclosure a owl:Class ; rdfs:label "disclosure"@en , "Angabe"@de ;
    skos:definition "A passage of an annual report that states something about an intangible resource of the reporting entity."@en .
ia:QuantitativeDisclosure a owl:Class ; rdfs:subClassOf ia:Disclosure ;
    rdfs:label "quantitative disclosure"@en , "quantitative Angabe"@de .
ia:QualitativeDisclosure a owl:Class ; rdfs:subClassOf ia:Disclosure ;
    rdfs:label "qualitative disclosure"@en , "qualitative Angabe"@de ;
    owl:disjointWith ia:QuantitativeDisclosure .
ia:AccountingPolicyDisclosure a owl:Class ; rdfs:subClassOf ia:QualitativeDisclosure ;
    rdfs:label "accounting policy disclosure"@en , "Angabe zur Bilanzierungsmethode"@de ;
    ia:standardReference "IAS 38.118" .
ia:ImpairmentTestDisclosure a owl:Class ; rdfs:subClassOf ia:Disclosure ;
    rdfs:label "impairment test disclosure"@en , "Angabe zum Werthaltigkeitstest"@de ;
    ia:standardReference "IAS 36.134" .

ia:about a owl:ObjectProperty ; rdfs:domain ia:Disclosure ; rdfs:range ia:IntangibleResource .
ia:inReport a owl:ObjectProperty , owl:FunctionalProperty ; rdfs:domain ia:Disclosure ; rdfs:range ia:AnnualReport .
ia:inPart a owl:ObjectProperty , owl:FunctionalProperty ; rdfs:domain ia:Disclosure ; rdfs:range ia:ReportPart .

ia:Measure a owl:Class ; rdfs:label "measure"@en , "Kennzahl"@de .
ia:CarryingAmount a ia:Measure ; rdfs:label "carrying amount"@en , "Buchwert"@de ; ia:standardReference "IAS 38.118(c)" .
ia:Additions a ia:Measure ; rdfs:label "additions"@en , "Zugänge"@de ; ia:standardReference "IAS 38.118(e)(i)" .
ia:Amortisation a ia:Measure ; rdfs:label "amortisation"@en , "Abschreibungen"@de ; ia:standardReference "IAS 38.118(e)(vi)" .
ia:ImpairmentLoss a ia:Measure ; rdfs:label "impairment loss"@en , "Wertminderung"@de ; ia:standardReference "IAS 38.118(e)(iv)" .
ia:Expense a ia:Measure ; rdfs:label "expense"@en , "Aufwand"@de ; ia:standardReference "IAS 38.126" .
ia:Headcount a ia:Measure ; rdfs:label "headcount"@en , "Anzahl Mitarbeitende"@de ; ia:standardReference "ESRS S1-6" .

ia:measure a owl:ObjectProperty , owl:FunctionalProperty ; rdfs:domain ia:QuantitativeDisclosure ; rdfs:range ia:Measure .
ia:amount a owl:DatatypeProperty , owl:FunctionalProperty ; rdfs:domain ia:QuantitativeDisclosure ; rdfs:range xsd:decimal .
ia:unit a owl:DatatypeProperty , owl:FunctionalProperty ; rdfs:domain ia:QuantitativeDisclosure ; rdfs:range xsd:string ;
    skos:scopeNote "ISO 4217 code for money (EUR), otherwise '%', 'FTE' or 'persons'."@en .
ia:scale a owl:DatatypeProperty , owl:FunctionalProperty ; rdfs:domain ia:QuantitativeDisclosure ; rdfs:range xsd:integer ;
    skos:scopeNote "Power of ten of the printed figure: 6 for 'in Mio. €'."@en .
ia:asOf a owl:DatatypeProperty ; rdfs:domain ia:QuantitativeDisclosure ; rdfs:range xsd:date ;
    skos:scopeNote "For stocks such as carrying amounts: the reporting date."@en .
ia:forFiscalYear a owl:DatatypeProperty ; rdfs:domain ia:QuantitativeDisclosure ; rdfs:range xsd:integer ;
    skos:scopeNote "For flows such as additions or expense: the fiscal year."@en .

# Links between disclosures. Evidence is no triple: each statement names its passages.
ia:linkedTo a owl:ObjectProperty , owl:SymmetricProperty ; rdfs:domain ia:Disclosure ; rdfs:range ia:Disclosure ;
    rdfs:label "linked to"@en .
ia:sameFigureAs a owl:ObjectProperty , owl:SymmetricProperty ; rdfs:subPropertyOf ia:linkedTo ;
    rdfs:label "same figure as"@en ; skos:scopeNote "The same figure stated in two places, possibly rounded."@en .
ia:explains a owl:ObjectProperty ; rdfs:subPropertyOf ia:linkedTo ;
    rdfs:label "explains"@en ; skos:scopeNote "A qualitative passage that explains a figure or another passage."@en .
ia:continuesFrom a owl:ObjectProperty ; rdfs:subPropertyOf ia:linkedTo ;
    rdfs:label "continues from"@en ; skos:scopeNote "The same disclosure in the previous year's report."@en .
```

Every term a label list or the guideline needs carries `ia:triggerPhrase` (the annotation
property MVP 1's `render_annotation_guideline` tool already reads as a parameter), so the
guideline renders from this module without code changes.

## DM-4 · Shapes `intangibles-shapes`

```turtle
@prefix ia:   <http://example.invalid/intangibles#> .
@prefix sh:   <http://www.w3.org/ns/shacl#> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .

ia:AnnualReportShape a sh:NodeShape ; sh:targetClass ia:AnnualReport ;
    sh:property [ sh:path ia:reportingEntity ; sh:class ia:ReportingEntity ; sh:minCount 1 ; sh:maxCount 1 ] ,
                [ sh:path ia:fiscalYear ; sh:datatype xsd:integer ; sh:minCount 1 ; sh:maxCount 1 ] .

ia:DisclosureShape a sh:NodeShape ; sh:targetClass ia:Disclosure ;
    sh:property [ sh:path ia:about ; sh:class ia:IntangibleResource ; sh:minCount 1 ;
                  sh:message "A disclosure says which intangible it is about." ] ,
                [ sh:path ia:inReport ; sh:class ia:AnnualReport ; sh:minCount 1 ; sh:maxCount 1 ] ,
                [ sh:path ia:inPart ; sh:minCount 1 ; sh:maxCount 1 ;
                  sh:in ( ia:ManagementReport ia:PrimaryStatements ia:Notes ia:SustainabilityStatement ia:OtherPart ) ] .

ia:QuantitativeDisclosureShape a sh:NodeShape ; sh:targetClass ia:QuantitativeDisclosure ;
    sh:property [ sh:path ia:measure ; sh:class ia:Measure ; sh:minCount 1 ; sh:maxCount 1 ] ,
                [ sh:path ia:amount ; sh:datatype xsd:decimal ; sh:minCount 1 ; sh:maxCount 1 ] ,
                [ sh:path ia:unit ; sh:datatype xsd:string ; sh:minCount 1 ; sh:maxCount 1 ] ,
                [ sh:path ia:scale ; sh:datatype xsd:integer ; sh:maxCount 1 ] ;
    sh:xone ( [ sh:path ia:asOf ; sh:minCount 1 ; sh:maxCount 1 ]
              [ sh:path ia:forFiscalYear ; sh:minCount 1 ; sh:maxCount 1 ] ) ;
    sh:message "A figure has either a reporting date (stock) or a fiscal year (flow), not both." .

ia:LinkWithinOneCompanyShape a sh:NodeShape ; sh:targetClass ia:Disclosure ;
    sh:sparql [ a sh:SPARQLConstraint ;
        sh:message "A link connects disclosures of two different companies." ;
        sh:select """
            SELECT $this ?other WHERE {
              $this (<http://example.invalid/intangibles#linkedTo>|<http://example.invalid/intangibles#sameFigureAs>|<http://example.invalid/intangibles#explains>|<http://example.invalid/intangibles#continuesFrom>) ?other .
              $this <http://example.invalid/intangibles#inReport>/<http://example.invalid/intangibles#reportingEntity> ?first .
              ?other <http://example.invalid/intangibles#inReport>/<http://example.invalid/intangibles#reportingEntity> ?second .
              FILTER (?first != ?second)
            }""" ] .

ia:ContinuesFromPreviousYearShape a sh:NodeShape ; sh:targetSubjectsOf ia:continuesFrom ;
    sh:sparql [ a sh:SPARQLConstraint ;
        sh:message "'continues from' points to the previous year's report." ;
        sh:select """
            SELECT $this ?earlier WHERE {
              $this <http://example.invalid/intangibles#continuesFrom> ?earlier .
              $this <http://example.invalid/intangibles#inReport>/<http://example.invalid/intangibles#fiscalYear> ?year .
              ?earlier <http://example.invalid/intangibles#inReport>/<http://example.invalid/intangibles#fiscalYear> ?earlierYear .
              FILTER (?year - ?earlierYear != 1)
            }""" ] .
```

The shapes use no inference (content D-8 default), so the SPARQL constraints list the link
sub-properties explicitly. Two shapes show what the demo is about: links that stay within
one company and run one year back.

**Evidence is not a shape** (changed 2 Nov, built provisionally with D27's extraction). The
shapes also gate extracted instance data before it is recorded, on the statements' triples
alone. Extracted knowledge data names each statement's passages beside its triples (K-9),
and DMW refuses a statement without a passage (NFR-3). A `prov:wasDerivedFrom` shape would
refuse every extracted disclosure. The examples, written as Turtle, still name their
passage with `prov:wasDerivedFrom`, and CQ-8 asks for it.

**Evidence is no triple in the examples either** (changed 19 Nov, ADR-0045 D8). The 2 Nov
note above left the examples and the starter's convention asking for
`prov:wasDerivedFrom`. The module declares no such term, so the terms gate refuses output
that follows that convention, and an example could never show that the model is ready
(ADR-0045 A7). Evidence belongs to DMW: an example quotes its passage in its input text
and names it as its source, and the readiness check finds the quote there. The convention,
the two prompts and the examples now name individuals `entity:<local name>` and state no
evidence triple; CQ-8, which asked for the triple, is retired.

## DM-5 · Competency questions

From the researcher's interests (several companies and years, linked parts, figures and
text). Questions with SPARQL run against the model and its examples (reviews R-6) from the
start; the others are the model's to-do list and get SPARQL in the demo.

| ID | Question | Kind | SPARQL at seed |
|---|---|---|---|
| CQ-1 | Which recognised intangible assets did a company report at year end, with their carrying amounts? | quantitative, notes | yes |
| CQ-2 | How much did a company spend on research and development in a year, and how much did it capitalise as development costs? | quantitative, management report + notes | yes |
| CQ-3 | For which cash-generating units did a company test goodwill for impairment, with which discount and growth rates? | mixed, notes | no: needs cash-generating units and assumptions in the model |
| CQ-4 | Which intangible resources that are not on the balance sheet does the management report discuss? | qualitative | yes |
| CQ-5 | Which figures appear both in the management report and in the notes, and do they agree? | cross-part | yes |
| CQ-6 | Which disclosures of a year continue a disclosure of the previous year, and which are new? | cross-year | yes |
| CQ-7 | Which human-capital indicators does the sustainability statement report, for which scope? | ESRS S1 | no: needs scope (group, country) in the model |
| ~~CQ-8~~ | Retired 19 Nov (DM-4): evidence is no triple, so this question had nothing to ask. | provenance | removed |

```sparql
# CQ-1
PREFIX ia: <http://example.invalid/intangibles#>
SELECT ?company ?year ?asset ?amount ?unit ?scale ?date WHERE {
  ?d a ia:QuantitativeDisclosure ; ia:measure ia:CarryingAmount ; ia:about ?asset ;
     ia:amount ?amount ; ia:unit ?unit ; ia:asOf ?date ; ia:inReport ?report .
  OPTIONAL { ?d ia:scale ?scale }
  ?asset a ia:RecognisedIntangibleAsset .
  ?report ia:reportingEntity ?company ; ia:fiscalYear ?year .
}

# CQ-2
PREFIX ia: <http://example.invalid/intangibles#>
SELECT ?company ?year ?measure ?about ?amount ?scale WHERE {
  VALUES (?measure ?aboutClass) { (ia:Expense ia:ResearchAndDevelopment) (ia:Additions ia:CapitalisedDevelopmentCosts) }
  ?d ia:measure ?measure ; ia:about ?about ; ia:amount ?amount ; ia:forFiscalYear ?year ; ia:inReport ?report .
  ?about a ?aboutClass .
  OPTIONAL { ?d ia:scale ?scale }
  ?report ia:reportingEntity ?company .
}

# CQ-4
PREFIX ia: <http://example.invalid/intangibles#>
SELECT DISTINCT ?company ?year ?resource ?d WHERE {
  ?d ia:inPart ia:ManagementReport ; ia:about ?resource ; ia:inReport ?report .
  ?resource a ia:UnrecognisedIntangibleResource .
  ?report ia:reportingEntity ?company ; ia:fiscalYear ?year .
}

# CQ-5
PREFIX ia: <http://example.invalid/intangibles#>
SELECT ?managementFigure ?notesFigure ?a1 ?s1 ?a2 ?s2 WHERE {
  ?managementFigure ia:sameFigureAs ?notesFigure ;
                    ia:inPart ia:ManagementReport ; ia:amount ?a1 .
  ?notesFigure ia:inPart ia:Notes ; ia:amount ?a2 .
  OPTIONAL { ?managementFigure ia:scale ?s1 }
  OPTIONAL { ?notesFigure ia:scale ?s2 }
}

# CQ-6
PREFIX ia: <http://example.invalid/intangibles#>
SELECT ?company ?d ?earlier WHERE {
  ?d ia:inReport ?report . ?report ia:reportingEntity ?company ; ia:fiscalYear 2025 .
  OPTIONAL { ?d ia:continuesFrom ?earlier }
}
```

Competency questions default to OWL 2 RL inference (content D-8), so `rdfs:subClassOf`
and the symmetric link properties are inferred; CQ-1 needs no property path. Whether the
figures in CQ-5 "agree" is judged by a person in MVP 2: the query returns both figures and
their scales.

## DM-6 · Annotation labels `intangibles-labels`

Two kinds of annotation, as Johannes distinguished (2026-10-20, point 5): **screening**
(where is something about intangibles; modelling mode) and **thorough** (every fact, for
provenance; extraction mode). Both use one label list; the prompts differ.

Since D27 (26 Oct, "Extract knowledge also doesnt make sense to be annotation"), extraction
mode states instance data with the data model's terms. The thorough spans are each
statement's evidence ("accompanied with the extraction processes", 20 Oct), not labelled
annotations ([demo-workflows.md](demo-workflows.md), "Extract disclosures").

| Key | Name | Ontology terms | Guideline in short |
|---|---|---|---|
| `goodwill` | Goodwill | `ia:Goodwill` | the term and statements about goodwill; not "Firmenwert" in a company name |
| `development_costs` | Capitalised development costs | `ia:CapitalisedDevelopmentCosts` | capitalised costs, capitalisation rate; R&D expense is `research_development` |
| `patents_licences` | Patents, licences, product rights | `ia:PatentsAndLicences` | |
| `software_technology` | Software and technology | `ia:SoftwareAndTechnology` | acquired or internally developed software, technology |
| `brands` | Brands | `ia:AcquiredBrands` | mark recognised brands; mark brand strength without a balance-sheet value as `relational_capital` |
| `customer_relationships` | Customer relationships | `ia:CustomerRelationships` | recognised ones (acquisitions) |
| `research_development` | Research and development | `ia:ResearchAndDevelopment` | R&D activity, spending, staff, pipeline |
| `human_capital` | Human capital | `ia:HumanCapital` | skills, training, headcount, engagement |
| `organisational_capital` | Organisational capital | `ia:OrganisationalCapital` | processes, IT, data, know-how, culture |
| `relational_capital` | Relational capital | `ia:RelationalCapital` | customers, partners, suppliers, reputation (not recognised) |
| `figure` | Figure | `ia:QuantitativeDisclosure` | one figure with its row or sentence; the note gives `measure; amount; unit; scale; date or year` |
| `accounting_policy` | Accounting policy | `ia:AccountingPolicyDisclosure` | recognition, useful lives, amortisation method |
| `impairment_test` | Impairment test | `ia:ImpairmentTestDisclosure` | test, cash-generating units, assumptions, results |

A span may carry a category label and `figure` at once (two annotations on one span). The
guideline artifact is rendered from this list and the module by MVP 1's Workflow "Build the
annotation guideline", unchanged.

## DM-7 · One ABox example to show "filling the model"

The modelling step writes the chapter's facts as an example graph into the change set
(MVP 1, Q-80 (i)). For the seed and the tests, a fictional one ("Fabelwerk AG", invented
figures):

```turtle
@prefix ia:     <http://example.invalid/intangibles#> .
@prefix entity: <urn:dmw:entity:> .
@prefix xsd:    <http://www.w3.org/2001/XMLSchema#> .

entity:fabelwerk a ia:ReportingEntity .
entity:report-2025 a ia:AnnualReport ; ia:reportingEntity entity:fabelwerk ; ia:fiscalYear 2025 .
entity:report-2024 a ia:AnnualReport ; ia:reportingEntity entity:fabelwerk ; ia:fiscalYear 2024 .
entity:development a ia:CapitalisedDevelopmentCosts ; ia:heldBy entity:fabelwerk .

entity:notes-carrying-amount-2025 a ia:QuantitativeDisclosure ;
    ia:about entity:development ; ia:measure ia:CarryingAmount ;
    ia:amount 1873.0 ; ia:unit "EUR" ; ia:scale 6 ; ia:asOf "2025-12-31"^^xsd:date ;
    ia:inReport entity:report-2025 ; ia:inPart ia:Notes .

entity:management-carrying-amount-2025 a ia:QuantitativeDisclosure ;
    ia:about entity:development ; ia:measure ia:CarryingAmount ;
    ia:amount 1.9 ; ia:unit "EUR" ; ia:scale 9 ; ia:asOf "2025-12-31"^^xsd:date ;
    ia:inReport entity:report-2025 ; ia:inPart ia:ManagementReport ;
    ia:sameFigureAs entity:notes-carrying-amount-2025 .

entity:notes-carrying-amount-2024 a ia:QuantitativeDisclosure ;
    ia:about entity:development ; ia:measure ia:CarryingAmount ;
    ia:amount 1702.0 ; ia:unit "EUR" ; ia:scale 6 ; ia:asOf "2024-12-31"^^xsd:date ;
    ia:inReport entity:report-2024 ; ia:inPart ia:Notes .

entity:notes-carrying-amount-2025 ia:continuesFrom entity:notes-carrying-amount-2024 .
```

Its evidence is no triple: its input text quotes the three passages by their segment paths
(DM-4, changed 19 Nov). Checked on 2026-10-20 with the server's rdflib, pySHACL and owlrl:
the module, shapes and example parse; the example conforms; CQ-1, CQ-5 and CQ-6 return
rows, CQ-2 and CQ-4 none yet. A negative sample (a cross-company link, a wrong year in
`continuesFrom`, both a date and a year) raises the three shape messages; the fourth, for
missing evidence, went on 2 Nov (DM-4). Real examples come from the demo's own Threads.
