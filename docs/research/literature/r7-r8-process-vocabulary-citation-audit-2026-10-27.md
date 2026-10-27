# R7/R8 process-vocabulary citation and claim audit — 2026-10-27

Audit scope: the two unchanged German reports, not a fresh landscape review. **68
bibliography rows** (R8: 39 S + 17 P; R7: 12 BibTeX records) and **nine explicit
audit supplements**. Bibliography rows, HTTP routes, canonical sources and claims have
different denominators. R7's [P1]/[P3]/[P4]/[23] and unnamed “mapping papers” are not
resolvable consistently against its bibliography. R8's opaque tool citation tokens are
retained in the original; their targets cannot be reconstructed from those tokens.

Method: inspect public specification/documentation bodies, ontology declarations,
publisher/institutional metadata and selected article sections. HTTP checks record the
requested and final URLs, status and content type. A 200 challenge or redirect shell is
not a readable body. DOI registry records establish metadata, not full-paper access;
some returned 429. No credentials, private repository network access or fetched code
execution were used. The known-private DMW URL was not retried. Direct routes were
checked once; a bounded repair used official project/publisher alternatives. A timed-out
ODP/DUL route and unresolved usage page remain unknown rather than prompting retries.

The [machine-readable map](r7-r8-process-vocabulary-catalogue-map-2026-10-27.json)
preserves each supplied source entry, corrected title/key/LIT ID, metadata verdict,
access attempts, bounded reading and claim finding. Canonical metadata retains separate
`report_attributions`; an earlier source's support/reading fields are never overwritten.
Only curated findings and route metadata enter Git. Public fulltexts and parser scratch
are disposable outside the repository. Publication years are not inferred from access dates.

“Supported” below applies to the stated bounded finding; “qualified” means only part,
a narrower reading scope, or guidance rather than a measured effect. “Contradicted”
identifies a specific checked error. “Not verifiable” does not mean a source is invented.
Full-paper conclusions are not attributed to unread bodies. Metadata repairs and claim
support are independent: a real paper can be cited under wrong authors or for a wrong claim.

## Source-by-source ledger

The title/key and exact report entry in the machine ledger carry metadata and provenance.
The row below states whether the source supports its use in the report. Access failures
and repaired locators are explicit in the findings and machine ledger.

| Report source | Canonical LIT | Corrected identity | Claim finding / limits | Verdict |
|---|---|---|---|---|
| R8:S1 | LIT-942 | Best Practices for Publishing Linked Data; W3C; 2014 | Vocabulary selection and publication sections support reuse, persistent identifiers and human-readable documentation; a Working Group Note, not a Recommendation. | supported |
| R8:S2 | LIT-943 | Data on the Web Best Practices; W3C; 2017 | Identifier, versioning, reuse and metadata practices support publication hygiene, not a measured expert-adoption effect. | supported |
| R8:S3 | LIT-019 | SKOS Simple Knowledge Organization System Reference; W3C; 2009 | Label and mapping sections support language-tagged labels; SKOS mapping properties describe concepts, not automatic OWL class equivalence. | supported |
| R8:S4 | LIT-944 | DCMI Metadata Terms; Dublin Core Metadata Initiative; 2020 | Term definitions support isVersionOf, requires and replacement relations; these are not exact-version pinning or OWL equivalence. | supported |
| R8:S5 | LIT-945 | DCMI Metadata Terms: Release History; Dublin Core Metadata Initiative; 2020 | 2020-01-20 entry explicitly replaces selected RDFS domains/ranges with dcam:domainIncludes/rangeIncludes; identifiers remain unchanged. | supported |
| R8:S6 | LIT-946 | Naming Conventions (OBO Foundry Principle 12); OBO Foundry; undated / release date not independently fixed | Summary and implementation guidance concern primary labels, uniqueness and readable naming. OBO guidance is not a universal prohibition on multilingual labels. | qualified |
| R8:S7 | LIT-947 | OBO Foundry Principles: Summary; OBO Foundry; undated / release date not independently fixed | Principles cover definitions, reuse, documentation and change notification; compliance policy does not measure adoption or imply every OBO-listed ontology has the same upper commitments. | qualified |
| R8:S8 | LIT-948 | Using and Reusing Ontology Terms; James A. Overton / OBO tutorial; undated / release date not independently fixed | IRI reuse and import/MIREOT discussion support separating identity reuse from copying labels or loading every source axiom. | supported |
| R8:S9 | LIT-949 | Versioning (OBO Foundry Principle 4 and automated check); OBO Foundry; undated / release date not independently fixed | Criteria require version IRIs, date or semantic version patterns, distinct versions and resolvability; term identities remain separate from release identities. | supported |
| R8:S10 | LIT-950 | Documented Plurality of Users (OBO Foundry Principle 9); OBO Foundry; undated / release date not independently fixed | Independent usage must be documented; the principle is a community requirement, not evidence that a particular naming style causes uptake. | supported |
| R8:S11 | LIT-951 | Misused Replaced-by Annotation; ROBOT / OBO; undated / release date not independently fixed | Query detects replacement annotations on non-obsolete entities; supports the report's specific validation claim, not a universal replacement policy. | supported |
| R8:S12 | LIT-952 | Schema.org Style Guide; Schema.org; undated / release date not independently fixed | Naming section distinguishes types, properties and enumeration members and recommends singular names. It supplies conventions, not experimental adoption evidence. | supported |
| R8:S13 | LIT-953 | Schema.org publishing, developers and release listing; Schema.org; 2026 | Release listing confirms 30.1 dated 2026-09-16. How-we-work and developer pages document release practice. This is a multi-page documentation cluster. | supported |
| R8:S14 | LIT-954 | Schema.org attic and supersededBy; Schema.org; undated / release date not independently fixed | Attic explicitly preserves old links; supersededBy describes migration direction without OWL equivalence. | supported |
| R8:S15 | LIT-955 | WIDOCO documentation and reported usages; Daniel Garijo / WIDOCO; undated / release date not independently fixed | Project overview documents generated references and customization; tool use is not evidence of a causal improvement for historians. | qualified |
| R8:S16 | LIT-956 | pyLODE; RDFLib project; undated / release date not independently fixed | README identifies an OWL documentation generator; no comparative domain-expert usability experiment is supplied. | qualified |
| R8:S17 | LIT-957 | Ontology Design Patterns Repository; Ontology Design Patterns community; undated / release date not independently fixed | Supplied catalogue timed out. Its current contents and the report's CQ/adoption implications could not be checked through this route. | not verifiable |
| R8:S18 | LIT-958 | D2.5 FAIR Semantics Recommendations Second Iteration; Wim Hugo; Yann Le Franc; Gerard Coen; Jessica Parland-von Essen; Luiz Bonino; 2020 | Zenodo record confirms publication 2020-12-21, version 1.0; deposit creation in 2021 is not publication. Record/abstract inspected; recommendations body not read. | qualified |
| R8:S19 | LIT-959 | RO-Crate 1.2: Profiles; RO-Crate Community; undated / release date not independently fixed | Supplied URL is 404; repaired specification/1.2/profiles.html documents profiles and conformsTo. Version 1.2, not the latest release. | supported |
| R8:S20 | LIT-960 | RO-Crate Metadata Specification 1.3.0 release and changelog; RO-Crate Community; 2026 | Supplied news URL is 404. Official release tag confirms 2026-06-22 (not 23) and four Bioschemas IRI changes, including FormalParameter and ComputationalWorkflow. | qualified |
| R8:S21 | LIT-961 | CWLProv: profile for provenance research objects of CWL workflow runs; Common Workflow Language project; undated / release date not independently fixed | Repository documents a provenance Research Object profile, using BagIt/RO and PROV. R7 incorrectly conflates CWLProv with RO-Crate packaging. | qualified |
| R8:S22 | LIT-962 | Common Workflow Language Standards v1.2.1; Common Workflow Language project; undated / release date not independently fixed | Specification index confirms v1.2.1 and explicit language-version documents. This is not itself an RDF upper ontology. | supported |
| R8:S23 | LIT-963 | The P-Plan Ontology; Daniel Garijo; Yolanda Gil; 2013 | Supplied HTTP PURL reset; official /model/p-plan/ documentation repairs it. The checked page identifies release 2013-09-17, revision 1.1; R8's reference to 1.3/2014 is not established by this route. Step, Variable, Plan and correspondsToStep inspected. | qualified |
| R8:S24 | LIT-964 | OPMW-PROV project overview; Knowledge Capture and Discovery group; 2022 | Project page dated 2022-05-09 confirms OPM origins and subsequent PROV extension; does not document a current release cadence. | supported |
| R8:S25 | LIT-965 | Wf4Ever Research Object Ontologies and Vocabularies Primer; Wf4Ever project; 2012 | Primer distinguishes workflow descriptions from run provenance. Distinct from individual wfdesc and wfprov ontology artifacts. | supported |
| R8:S26 | LIT-966 | Semantic Sensor Network Ontology; W3C / OGC; 2017 | Supplied URL actually serves the 2017 Recommendation, corrected December 2017. Claimed 2023/2026 edition and deprecated-module details are not supported by that document. | contradicted |
| R8:S27 | LIT-967 | Data Catalog Vocabulary (DCAT) - Version 3; W3C; 2024 | Header confirms Recommendation 2024-08-22; stable namespace and change/history material support the bounded versioning comparison. | supported |
| R8:S28 | LIT-968 | Versions of the CIDOC CRM; CIDOC CRM Special Interest Group; undated / release date not independently fixed | Official table distinguishes version status, dates and downloadable representations. No blanket formal BFO equivalence follows from these releases. | qualified |
| R8:S29 | LIT-969 | CRMinf: argumentation and inference-making ontology; CIDOC CRM Special Interest Group; undated / release date not independently fixed | Overview supports premises, conclusions and reasoning activities; exact April-2026 version/date and every release-policy detail were not independently checked. | qualified |
| R8:S30 | LIT-970 | Financial Industry Business Ontology: repository and publication site; EDM Council; undated / release date not independently fixed | README/publication overview confirm a maintained ontology family and releases; exact removal grace periods and every reported version axiom were not audited. | qualified |
| R8:S31 | LIT-971 | OBO Foundry registry and PURL infrastructure; OBO Foundry; undated / release date not independently fixed | Registry lists ontology identifiers, descriptions and artifact links; a registry listing is not proof of identical upper-ontology axioms across all entries. | qualified |
| R8:S32 | LIT-972 | Procedural Knowledge Ontology (PKO) 2.0.0; Mario Scrocca; Valentina Anita Carriero; 2026 | Supplied GitHub repository is 404. w3id.org/pko/2.0.0 resolves to the ontology; name is Procedural, not Process, Knowledge Ontology. Release page confirms 2026-06-29 and prior version 1.0.0. | qualified |
| R8:S33 | LIT-708 | PROV-O: The PROV Ontology; Timothy Lebo; Satya Sahoo; Deborah McGuinness; 2013 | Plan, Activity, Entity and Role definitions support provenance distinctions; no normative BFO/DUL classification is asserted by PROV-O. | supported |
| R8:S34 | LIT-973 | DMW process vocabulary release 1: inaccessible report reference; HisQu; undated / release date not independently fixed | Report records 404 for private repository URL. No public retry made: owner supplied local @2 separately. This is contextual provenance, not independent published-literature evidence. | not verifiable |
| R8:S35 | LIT-974 | Web Annotation Data Model; W3C Web Annotation Working Group; 2017 | Model separates annotation, body, target and selectors. Does not model review acceptance, workflow orchestration or truth of annotated claims. | supported |
| R8:S36 | LIT-975 | Schema.org usage statistics: unresolved cited page; Schema.org; undated / release date not independently fixed | Supplied /docs/usage.html and /docs/usage return 404; August-2026 empirical usage dataset and quantitative adoption claims remain unverified. | not verifiable |
| R8:S37 | LIT-976 | OWL Web Ontology Language Reference; W3C; 2004 | Deprecation and equivalence sections support their separation. This 2004 reference alone does not verify all OWL 2 DL/punning consequences. | qualified |
| R8:S38 | LIT-977 | OBI Term Guidelines; OBI community / Damion Dooley; undated / release date not independently fixed | Existing Terms and definition guidance support checking identity before adding terms, definitions and examples; no domain-expert adoption experiment. | supported |
| R8:S39 | LIT-978 | RO-Crate Profiles; RO-Crate Community; undated / release date not independently fixed | Profile catalogue encourages finding and reusing profiles. Does not establish that replacing DMW governance with a run crate meets DMW requirements. | qualified |
| R8:P1 | LIT-979 | Survey-based naming conventions for use in OBO Foundry ontology development; Daniel Schober et al.; 2009 | Publisher abstract and conclusions support survey-derived naming recommendations, not controlled causal adoption effects for historians. | qualified |
| R8:P2 | LIT-980 | Why and how to engage expert stakeholders in ontology development: insights from social and behavioural sciences; Emma Norris et al.; 2021 | Repaired publisher article identifies stakeholder-engagement methods and practical choices; applicability to DMW remains an inference. | qualified |
| R8:P3 | LIT-981 | Ontologies relevant to behaviour change interventions: a method for their development; Alison J. Wright et al.; 2020 | Repaired version-3 record and primary PMC text support iterative scope, reuse, definitions and expert review; not an isolated naming experiment. | qualified |
| R8:P4 | LIT-982 | MIREOT: The minimum information to reference an external ontology term; Melanie Courtot et al.; 2011 | DOI metadata confirms identity. Publisher body returned 403; detailed motivation and implementation claims remain unverified here. | not verifiable |
| R8:P5 | LIT-983 | Guidelines for the reuse of ontology content; Michael Halper; Larisa N. Soldatova; Mathias Brochhausen; Fatima Sabiu Maikore; Christopher Ochs; Yehoshua Perl; 2023 | Institutional record/abstract confirms identity and experience-based issues of commitment, granularity and ambiguity. Full paper unavailable; individual rules not fully checked. | qualified |
| R8:P6 | LIT-984 | How orthogonal are the OBO Foundry ontologies?; Amir Ghazvinian; Natalya F. Noy; Mark A. Musen; 2011 | Repaired publisher/PMC identity and methods/discussion show persistent overlap despite reuse growth; biomedical snapshots do not prove universal failure of reuse. | qualified |
| R8:P7 | LIT-985 | OBO Foundry in 2021: operationalizing open data principles to evaluate ontologies; Rebecca Jackson et al.; 2021 | Repaired publisher result and exact DOI identify automated principle evaluation; registry metadata and ontology axioms are distinct. | qualified |
| R8:P8 | LIT-986 | Ten simple rules for making a vocabulary FAIR; Simon J. D. Cox; Alejandra N. Gonzalez-Beltran; Barbara Magagna; Maria-Cristina Marinescu; 2021 | Publisher rule sections support persistent identifiers, reuse, metadata, licensing, documentation and governance; rules are guidance rather than a naming RCT. | supported |
| R8:P9 | LIT-987 | The FAIR Guiding Principles for scientific data management and stewardship; Mark D. Wilkinson et al.; 2016 | Publisher principles I2/I3 concern FAIR vocabularies and qualified references, not mandated BFO or a particular casing convention. | supported |
| R8:P10 | LIT-988 | WIDOCO: A Wizard for Documenting Ontologies; Daniel Garijo; 2017 | University publication record confirms tool-paper identity; no comparative historian usability result was inspected. | qualified |
| R8:P11 | LIT-989 | Sharing interoperable workflow provenance: A review of best practices and their practical application in CWLProv; Farah Zaib Khan et al.; 2019 | DOI resolves to a 403 challenge. Identity follows the primary project's citation; paper body not read in this intake. | not verifiable |
| R8:P12 | LIT-990 | Nanopublications: A Growing Resource of Provenance-Centric Scientific Linked Data; Tobias Kuhn et al.; 2018 | arXiv abstract confirms atomic information with provenance and publication metadata; cited manifestation remains a preprint, not silently a peer-reviewed version. | qualified |
| R8:P13 | LIT-991 | Micropublications: a semantic model for claims, evidence, arguments and annotations in biomedical communications; Tim Clark; Paolo N. Ciccarese; Carole A. Goble; 2014 | Publisher abstract and model discussion support claim/evidence/argument distinctions; do not demonstrate adoption in historical scholarship. | qualified |
| R8:P14 | LIT-992 | FoodOn: a harmonized food ontology to increase global food traceability, quality control and data integration; Damion M. Dooley et al.; 2018 | Publisher article identifies the ontology and reuse context; not a controlled singular/plural naming comparison. | qualified |
| R8:P15 | LIT-993 | Investigating Term Reuse and Overlap in Biomedical Ontologies; Maulik R. Kamdar; Tania Tudorache; Mark A. Musen; 2015 | Repaired PMC author manuscript identifies CEUR Vol.1515 regular9 (2015). Methods and discussion distinguish exact IRI reuse, xrefs and lexical overlap. | qualified |
| R8:P16 | LIT-994 | The Landscape of Ontology Reuse Approaches; Valentina Anita Carriero; Marilena Daquino; Aldo Gangemi; Andrea Giovanni Nuzzolese; Silvio Peroni; Valentina Presutti; Francesca Tomasi; 2020 | arXiv abstract supports a survey of reuse strategies and lack of general decision support at publication time; not evidence of a universal optimal architecture. | qualified |
| R8:P17 | LIT-995 | Features of a FAIR vocabulary; F. Xu et al.; 2023 | Exact DOI and primary PMC abstract confirm proposed vocabulary features and assessment approach; abstract scope only, not a causal uptake study. | qualified |
| R7:prov-o | LIT-708 | PROV-O: The PROV Ontology; Timothy Lebo; Satya Sahoo; Deborah McGuinness; 2013 | Plan, Activity, Entity and Role definitions support provenance distinctions; no normative BFO/DUL classification is asserted by PROV-O. | supported |
| R7:p-plan | LIT-963 | The P-Plan Ontology; Daniel Garijo; Yolanda Gil; 2013 | Supplied HTTP PURL reset; official /model/p-plan/ documentation repairs it. The checked page identifies release 2013-09-17, revision 1.1; R8's reference to 1.3/2014 is not established by this route. Step, Variable, Plan and correspondsToStep inspected. | supported |
| R7:opmw | LIT-996 | The OPMW Ontology; Daniel Garijo; Yolanda Gil; undated / release date not independently fixed | Ontology artifact supports template/process/artifact and execution distinctions. R7 has non-existent wfdesc:Step and inconsistent hasVersion/versionNumber names; verify each term rather than copying its table. | qualified |
| R7:provone | LIT-997 | ProvONE: extending PROV to support the DataONE scientific community; Yang Cao; Christopher Jones; Víctor Cuevas-Vicenttín; Matthew B. Jones; Bertram Ludäscher; Timothy McPhillips; Paolo Missier; Christopher Schwalm; Peter Slaughter; Dave Vieglais; Lauren Walker; Yaxing Wei; 2016 | Supplied PDF p.1 is Cao et al., not Sahar Butt et al., and is titled ProvONE, not ProvONE+. Abstract explicitly says the 2015 specification is online. | contradicted |
| R7:wfdesc | LIT-998 | The Wfdesc Ontology; Wf4Ever project; 2016 | Ontology declarations use Input and Output, not InputPort/OutputPort; ProcessImplementation is declared. Description and execution remain separate. | qualified |
| R7:wfprov | LIT-999 | The Wfprov Ontology; Wf4Ever project; 2016 | ProcessRun, WorkflowRun, Artifact and usedInput/wasOutputFrom are real. The raw master artifact is historical; do not silently equate it with all 2016 release axioms. | qualified |
| R7:nilsson2024 | LIT-710 | Recording provenance of workflow runs with RO-Crate; Simone Leo et al.; 2024 | Corrected to Leo et al., PLOS ONE 19(9):e0309210, DOI 10.1371/journal.pone.0309210; reported PeerJ venue, Nilsson authorship and XXX DOI/pages are erroneous. Reuses LIT-710. | contradicted |
| R7:schemaorg | LIT-1000 | Schema.org vocabulary homepage; Schema.org; undated / release date not independently fixed | Homepage establishes the vocabulary, not R7's invented schema:FormParameter/Parameter terms or generic schema:input/output claims. FormalParameter is a Bioschemas term. | contradicted |
| R7:obi-IAO | LIT-1001 | Ontology for Biomedical Investigations: current artifact; OBI Consortium; undated / release date not independently fixed | Current OBI source declares OBI_0000066 investigation and obsolete planned process OBI_0000011; IAO_0000030 is information content entity, not IAO_0000100. Current hierarchy uses COB in places: pin releases before asserting BFO commitments. | contradicted |
| R7:crminf | LIT-1002 | The CIDOC Conceptual Reference Module: An Ontological Approach to Semantic Interoperability of Metadata; Martin Doerr; 2003 | Primary journal record repairs title/DOI. This is a 2003 core CRM article, not a CRMinf specification despite its BibTeX key; it cannot establish current CRMinf or BFO axioms. | qualified |
| R7:openlineage | LIT-1003 | OpenLineage; OpenLineage Community; undated / release date not independently fixed | Homepage confirms data-lineage project identity; a homepage does not verify every JSON field, exact release or an RDF/OWL mapping. | qualified |
| R7:mlschema | LIT-1004 | ML Schema Core Specification and community provenance; W3C Machine Learning Schema Community Group; 2016 | Supplied DXWG URL is 404. Official community page identifies draft dated 2016-10-17 and closure 2023-12-11, not the asserted Walecki 2022 source. Detailed ExperimentRun mapping remains unverified. | qualified |
| Audit supplement:A1 | LIT-1005 | DataONE PROV Extension for Scientific Workflow Provenance; DataONE / ProvONE; 2015 | Public RDF/XML declares Program, Workflow, Port, Execution and their PROV relations; directly contradicts R7's unavailable-specification claim. | qualified |
| Audit supplement:A2 | LIT-1006 | Bioschemas ComputationalWorkflow profile 1.0-RELEASE; Bioschemas; undated / release date not independently fixed | Profile describes workflow discovery metadata. It is not a workflow engine or a proof of plan/runtime interchangeability. | qualified |
| Audit supplement:A3 | LIT-1007 | RO-Crate 1.3: Workflows and scripts; RO-Crate Community; 2026 | FormalParameter is a potential value in a reusable workflow; context uses Bioschemas /terms/ IRIs. schema.org/FormalParameter returns 404; Bioschemas term URL is a redirect shell, not independently read. | qualified |
| Audit supplement:A4 | LIT-1008 | Schema.org software and parameter-related term pages; Schema.org; undated / release date not independently fixed | SoftwareSourceCode and the three parameter-related properties exist. Their documented expected values/domainIncludes do not alone justify all DMW subproperty axioms. | qualified |
| Audit supplement:A5 | LIT-1009 | Information Artifact Ontology: current artifact; Information Artifact Ontology project; undated / release date not independently fixed | RDF/XML declares IAO_0000030 information content entity under BFO_0000031; IAO_0000100 is homogenous data collection in inspected source, not ICE. | qualified |
| Audit supplement:A6 | LIT-1010 | BFO 2020 core OWL artifact; BFO development team; 2020 | Core artifact inspected for continuant/occurrent and role distinctions. No DMW-to-BFO mapping or generic PROV-to-BFO equivalence is thereby established. | qualified |
| Audit supplement:A7 | LIT-1011 | CRMdig; CIDOC CRM Special Interest Group; undated / release date not independently fixed | Overview concerns provenance of digital objects, digitization and digital processes; DMW software/source artifacts and their executions must remain distinct. | qualified |
| Audit supplement:A8 | LIT-1012 | Provenance Run Crate profile 0.6; Workflow Run RO-Crate Community; undated / release date not independently fixed | Profile requires tool-execution CreateAction and recommends step ControlAction details; publication metadata/pins do not establish engine execution or DMW governance equivalence. | qualified |
| Audit supplement:A9 | LIT-1013 | DOLCE+DnS Ultralite: unresolved primary route; Ontology Design Patterns community; undated / release date not independently fixed | Primary route timed out. Plan/Task/Role/Situation remain candidates for a version-pinned follow-up, not accepted axioms based on R7's analogies. | not verifiable |

## Claim corrections that affect the mapping

| Claim bundle | Audit result | Consequence |
|---|---|---|
| R7: wfdesc ports and template steps | `wfdesc:Input` and `wfdesc:Output` are declared, as is `wfdesc:ProcessImplementation`; `InputPort`, `OutputPort` and `wfdesc:Step` are not the checked class names. | Use exact declarations. DMW already uses Input/Output in its model context; no rename to the report's invented spellings. |
| R7: ProvONE specification inaccessible | Supplied PDF first page is Cao et al., *ProvONE: extending PROV to support the DataONE scientific community*. The paper itself points to its online specification. Public RDF/XML is reachable. | Correct authors/title and retain the paper separately from the 2015 ontology. |
| R7: Workflow Run Crate paper | “Nilsson”, PeerJ and XXX DOI/pages are wrong. Correct identity: Leo et al., PLOS ONE 19(9), e0309210, 2024; DOI 10.1371/journal.pone.0309210. | Merge into existing LIT-710, keeping erroneous source entry as provenance. Do not create a second paper. |
| R7 and actual DMW: `schema:FormalParameter` | schema.org/FormalParameter is 404; RO-Crate's 1.3 release maps FormalParameter to `https://bioschemas.org/terms/FormalParameter`. The Bioschemas term page itself is a redirect shell; release context and workflow specification supply the evidence. | Propose correcting the external alignment, independently of the local `dmwp:Port` IRI. `schema:FormParameter`/`schema:Parameter` are not replacements. |
| R7: generic `schema:input`/`schema:output` | RO-Crate release history explicitly identifies Bioschemas input/output IRIs, not these generic schema.org terms. Action provenance uses object/result/instrument rather than port declarations alone. | Preserve parameter definition/value and plan/run distinctions. Pin the export profile/context before mapping. |
| R7: CWLProv = RO-Crate | CWLProv repository identifies a provenance Research Object profile with BagIt/RO and PROV. | Related standards are not interchangeable packaging formats. A conversion/profile needs its own evidence. |
| R7: OBI/IAO exact terms and BFO | Current source labels OBI_0000066 “investigation”, IAO_0000030 “information content entity”, IAO_0000100 “homogenous data collection”. OBI_0000011 is obsolete in inspected current source; COB appears in current hierarchies. | Reject wrong identifiers and a timeless blanket BFO alignment. Separate report-era/historical OBI from current mutable source, and pin any proposed bridge. |
| R7: PROV roles only concern agents | PROV roles concern entity usage/generation as well as agents' participation. | A DMW data-slot role may be a useful local concept, but equivalence or subclassing requires an actual participation account. Do not reject it solely because it is a data role. |
| R7: “BFO-compatible” CRM/EDAM/OWL-S/PROV | Analogies such as plan≈continuant and execution≈occurrent are not formal alignment axioms. No cited mapping artifact establishes the broad equalities. | No mandatory upper-ontology bridge follows. DUL is left open because the primary route timed out. |
| R7: incompatible domains automatically break a graph | Multiple domain/range axioms infer multiple types; inconsistency needs additional incompatible/disjoint constraints. `rdfs:subClassOf` and subproperty relations are valid where every instance/relation qualifies. | Do not ban subclassing across vocabularies. Inspect actual entailments; no reasoner run is claimed here. |
| R7: `skos:closeMatch` is universally safe for OWL classes | SKOS mapping predicates are defined for concepts; asserting them can add concept typing and does not establish OWL equivalence. | Keep proposal mappings as documented correspondences until a justified formal bridge is selected. SSSOM is mentioned but not substantively sourced by either report. |
| R7: almost no typed port support | Its own bibliography and prompt under-cover CWL typing and Workflow Run Crate/Bioschemas parameters; ProvONE has explicit Port. | Absence in this report is not absence in the landscape. R9 owns the engine/profile comparison. |
| R8: SOSA/SSN current release | Cited `/TR/vocab-ssn/` serves 2017 Recommendation, corrected December 2017, not the claimed 2023/2026 edition. | Keep stable-namespace observation; do not reuse unsupported release/deprecation details. |
| R8: PKO identity and release | Broken GitHub link repaired via w3id.org/pko/2.0.0. Name is **Procedural** Knowledge Ontology. Release page confirms June 29, 2026. | Real comparator after correction; detailed term coverage still deserves separate reading. |
| R8: RO-Crate 1.3 date/link | Supplied news URL is 404. Official release tag is June **22**, 2026 and documents four Bioschemas IRI remappings. | Correct date and preserve concrete migration example without inventing a cost estimate. |
| R8: naming/upper ontology causally increases adoption | Naming survey, conventions, stakeholder methods and FAIR guidance support practices. No inspected source isolates a causal adoption gain for historians from casing, generic names or mandatory upper alignment. | Treat null findings as bounded to these reports, not a systematic proof that no such study exists. |
| Both: DMW structure and publication | Reports could not read private file. Owner says neither release is public. Local @2 is inspected only for this mapping. | R7's speculative critique and R8's “second public release” scenario cannot settle DMW decisions. |

## Unresolved source pointers and scope limits

R7 uses [P1] both for a purported Gegenheimer 2018 BPMN source and Martin et al.
2015 OWL-S overview, [P3] for PWO without a usable DOI, [P4] for EDAM, and [23]
for OPMW line references. None is linked to a uniquely identifiable bibliography
record. “Caracciolo et al. 2015”, unnamed mapping studies, MSDL/FIPA references,
RO-Evolution/PAV/VAV, agent reclassification claims and Croissant's asserted ML-run
role also lack inspectable source attribution. They are **unresolved pointers**, not
new verified papers or evidence for a formal alignment. No new LIT ID is invented for
an unidentified title/author fragment. The supplied bibliography rows are all catalogued;
these additional opaque pointers remain here for follow-up.

R8's [S17] ODP route timed out; [S36] usage page is 404; [S34] is a known private
repository reference. MIREOT's identity is confirmed but its publisher body is blocked;
Halper is institutional abstract/metadata only. FIBO grace-period claims, current
CRMinf release dates and exact historical release triples across all comparators were
not comprehensively verified. R7's OpenLineage homepage and repaired ML-Schema
community record establish identity, not all exact term-level claims. Unknown author,
version and update fields remain explicitly missing instead of using the access year.

The nine supplements repair decisive gaps only. They do not replace the engine survey,
profile conformance work or empirical adoption research requested by R9. HTTP identity,
ontology syntax and documentary support are not proofs of DMW interoperability.

## Audit outcomes and catalogue change

Of the **68 bibliography rows**, metadata/identity checks yield **49 verified as
identified, 16 corrected, three unresolved**. These categories concern identity and
metadata, not full text or claim truth. Row-level claim findings are **24 supported,
34 qualified, five contradicted and five not verifiable**. Multiple errors may occur
within a single row; these are not exhaustive atomic-claim counts.

The nine audit-added sources have eight qualified, bounded findings and one unavailable
primary route (DUL). Overall: **77 source rows, 75 canonical sources**, of which **72
are new records (LIT-942–LIT-1013)** and three existing records are reused:
LIT-019 (SKOS), LIT-708 (PROV-O), LIT-710 (Workflow Run Crate paper). R8 S23 and
R7 p-plan share the new P-Plan record LIT-963. R8 S33 and R7 prov-o share LIT-708.
R7's malformed paper citation merges into LIT-710. A project overview, its ontology
artifact and a multi-page documentation cluster remain separate where their identities
and evidence scopes differ.

The new records comprise **68 verified identities and four unresolved references**
(ODP repository, private release-1 reference, schema usage page, DUL route); **66
skimmed and six unread**. The unread records also include the blocked MIREOT and
CWLProv paper bodies, whose identities are independently established. “Skimmed” includes
explicit abstract/metadata/documentation scopes; it never means full-paper reading.
Nineteen identified scholarly components are new; the corrected run-crate paper was
already counted. No preexisting duplicate records or historical LIT aliases were erased.

Current library: **865 allocated IDs, highest LIT-1013; 861 canonical catalogue,
metadata and source-note records; 796 verified and 65 unresolved/provisional identities;
788 skimmed and 73 unread; zero read/studied; 185 distinct primary-paper components**.
Two separately recorded theses remain unchanged. Older inventory totals are historical.

P-Plan duplicate check: both inspected official URLs (`/model/p-plan/` and `/model/p-plan17092013`) return identical readable text identifying **release 17 September 2013, revision 1.1**. The duplicate merge is therefore supported by the inspected snapshot, rather than an assumption that all P-Plan versions are identical. R8's historical 1.3/2014 statement remains unverified by these routes.
