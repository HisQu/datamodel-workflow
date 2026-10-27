# Process vocabulary: English synthesis of R7 and R8 — 2026-10-27

This synthesis follows the [citation audit](r7-r8-process-vocabulary-citation-audit-2026-10-27.md)
and [source-to-LIT ledger](r7-r8-process-vocabulary-catalogue-map-2026-10-27.json).
The [unchanged German originals](../2026-10-27-r7-r8-process-vocabulary/README.md)
answer different questions: R7 surveys workflow and upper ontologies; R8 concerns
adoption, naming, reuse and publication. Tool/model is unknown. These reports are
research inputs, not accepted DMW requirements.

Neither report could inspect the private DMW vocabulary. R8 documents a 404; R7's
project-specific structural judgments also lack file access. The owner has clarified
that **neither release 1 nor release 2 is public**. Release 1's website PR is on hold.
The later [mapping proposal](dmw-process-vocabulary-mapping-2026-10-27.md) inspects
local release 2 and corrects this premise without editing the vocabulary.

## Where the reports agree

Both distinguish a workflow definition from its execution, and planned inputs/outputs
from actual data consumed or generated. This is supported by PROV-O (LIT-708), P-Plan
(LIT-963), wfdesc/wfprov (LIT-998–LIT-999) and the repaired ProvONE identity and
ontology (LIT-997, LIT-1005). A plan is an entity describing intended work; an execution
is an activity. P-Plan's Step is a placement in a plan, whereas an Activity corresponds
to that planned step. Similar labels across ontologies do not establish identity.

Both favor reusing established terms when meaning fits, retaining local terms for a
real specialization or gap. R8 makes the strongest useful distinction: direct IRI reuse,
partial extraction, subclassing and a documented correspondence have different effects.
Using an external IRI does not automatically import its ontology. MIREOT's bibliographic
identity is confirmed but its body was inaccessible (LIT-982); Halper's institutional
abstract supports the practical problems of commitment, granularity and ambiguity
(LIT-983). The reuse survey's abstract describes diverse strategies rather than one
universally best choice (LIT-994). These limits prevent turning “reuse” into a blanket
requirement to replace every DMW class.

Clear definitions, consistent readable labels, realistic examples and stakeholder review
have stronger support than a specific IRI naming style. Schober is a naming survey,
not a controlled historian-adoption experiment (LIT-979). Norris and Wright describe
stakeholder methods and iterative ontology development (LIT-980–LIT-981). OBO and
schema.org give different viable conventions (LIT-946, LIT-952). FAIR vocabulary
guidance supports persistent identification and understandable, governed publication
(LIT-958, LIT-986–LIT-987, LIT-995). Guidance and a successful example are weaker
than a causal effect estimate.

Both see governance and scientific interpretation as only partially covered by generic
workflow models. A proposed change, an approval, a dataset release and the activity
producing it are different resources. PROV supplies production history; CRMinf addresses
premises, conclusions and inference; Web Annotation distinguishes annotation/body/target;
nanopublications and micropublications describe claims and their provenance/evidence
(LIT-708, LIT-969, LIT-974, LIT-990–LIT-991). These are possible bridges for HisQu's
interpretative acts, not authority to replace Daniel's or Johannes's domain model.

## Where they differ or overreach

R7 presents a wide but unreliable term landscape. R8 is narrower and more explicit
about uncertainty. Its proposal to separate optional upper-ontology bridges is a
reasonable risk-based option, but is not experimentally established as the best
architecture. R7 sometimes converts loose continuant/occurrent analogies into implied
formal alignments. Neither supplies a checked general mapping from PROV, EDAM, CRM
or OWL-S to BFO/DUL. The audited BFO and IAO artifacts support distinctions within
those models, not automatic equivalences to DMW (LIT-1009–LIT-1010). The DUL
primary route timed out (LIT-1013).

R7's advice to avoid subclassing across ontologies is too broad. Subclassing is right
when every local instance satisfies the broader definition; equivalence requires the
stronger bidirectional claim. Multiple domains/ranges infer multiple types; they do not
alone establish inconsistency. Conflicting disjointness or other axioms may make the
combination inconsistent. SKOS close/broad matches are defined for concepts and are
not a universal neutral substitute for class/property alignment (LIT-019, LIT-976).
No local reasoner run was performed in this intake.

Several precise R7 claims fail checking. wfdesc declares Input and Output, not the
reported InputPort/OutputPort, and it does declare ProcessImplementation (LIT-998).
The supplied ProvONE PDF is Cao et al., not Butt et al.; it points to an online
specification that is publicly reachable (LIT-997, LIT-1005). The “Nilsson/PeerJ/XXX”
Workflow Run Crate citation is actually Leo et al.'s PLOS ONE paper, already LIT-710.
CWLProv is a provenance Research Object profile, not simply RO-Crate under another
name (LIT-961). ML-Schema's supplied URL is wrong; its official community identifies a
2016 draft and closure in 2023, rather than the report's Walecki/2022 identity
(LIT-1004). R7's OBI/IAO term IDs are also wrong, and the inspected current OBI
artifact marks planned process obsolete and includes COB-based hierarchy choices
(LIT-1001). Pin the particular release before making a BFO commitment.

R8's core publication argument survives, but some examples need correction. Its
SOSA/SSN URL serves the 2017 Recommendation, not the claimed 2023/2026 edition
(LIT-966). PKO exists, but its name is **Procedural Knowledge Ontology** and the
supplied repository link is broken; its w3id release route repairs the identity
(LIT-972). The supplied RO-Crate news link is 404; official 1.3 release notes give
June 22, 2026 and four Bioschemas IRI changes (LIT-960). Exact FIBO grace periods,
current CRMinf release dates and all historical version triples remain only partially
checked (LIT-969–LIT-970).

## Naming, versions and deprecation

R8 provides the better-supported rule: **stylistic changes do not require new term
IRIs**. A term's identity and human labels serve different purposes. Naming improvements
can live in labels, synonyms, definitions and examples. DCMI's release history records
selected domain/range weakening without renaming the terms (LIT-944–LIT-945).
OBO separates term identities from resolvable ontology versions (LIT-949). Schema.org's
attic preserves old links, and supersededBy supplies migration direction (LIT-954).
OWL deprecation does not itself assert equivalence or choose a replacement (LIT-976).

Projects do not share one universal semantic-versioning policy. OBO, W3C, schema.org,
RO-Crate and FIBO document different release practices (LIT-949, LIT-953, LIT-960,
LIT-967, LIT-970). R8's patch/minor/major table is a suggested local policy. Adding
alignment axioms is not automatically compatible: new entailments can affect existing
data even if the alignment file is optional.

Because DMW has no public release yet, a justified semantic IRI correction is still
comparatively inexpensive now. This is an engineering inference, not a measured cost
in person-days. Internal queries, parsers, exporters, shapes and references still need
coordinated migration. This timing does not turn cosmetic renaming into a requirement.
Keep the namespace/term versus ontology-version distinction already present in @2;
do not infer public availability from a declared owl:priorVersion.

## What the actual DMW file changes

The file already distinguishes reusable `Step` definitions from keyed `StepUse`
placements, Workflow definitions from runs, Tool source implementations from performers,
and Port nodes from data classes. Thus R7's uninspected criticism of direct port
attributes and duplicated tool agents is not established. `AgentStep` is a plan,
not an asserted AI-agent class. The vocabulary contains no local run class requiring
rename merely to fit the reports' table.

There is a concrete external-alignment issue: `Port` currently subclasses
`schema:FormalParameter`. The audited RO-Crate 1.3 context uses
`https://bioschemas.org/terms/FormalParameter`; the schema.org page is 404
(LIT-960, LIT-1007). This is a proposal to correct a reference to an external term,
not a reason to rename `dmwp:Port`. The profile's parameter definitions and actual
run values must stay distinct.

The main open semantic questions concern `Data` versus type definitions and runtime
values; `BaseType` metamodeling; the relationship of primitive values to RDF literals;
definition-time `Role` versus actual qualified PROV participation; and governance
states versus run status. PROV Role can describe data as well as agents, so a data
slot is not rejected solely for being non-agent (LIT-708). Local labels such as
“step definition”, “workflow step use” and “model execution route” can explain the
existing boundaries while retaining IRIs. See the complete per-term proposal for
conditional alignments, counterexamples and unanswered questions.

## Coverage gaps

R7's breadth should not be confused with an implemented-system comparison. Galaxy,
Nextflow, Snakemake, KNIME, Airflow, BPMN tools and agent frameworks are barely
covered. The reports do not compare executable schemas, ports and types, requiredness,
cardinality, branching/scatter, retries, subworkflow behavior, environment capture,
version pinning and dynamic execution across these systems. “No suitable model found”
is not warranted from that search scope.

Workflow Run Crate and Bioschemas ComputationalWorkflow receive insufficient exact
profile analysis. The audit checks only decisive primary examples: workflow interface
parameters, Bioschemas namespace migration and Provenance Run Crate tool/step
execution distinctions (LIT-1006–LIT-1007, LIT-1012). Existing LIT-710 already
describes the run-profile family. RO-Crate packaging, an executable workflow language,
an engine and an ontology are different layers; profile adoption does not replace
DMW's reviewed item/version/governance contract.

Further gaps include maintained PSL/OWL-S/PWO/EDAM sources, exact upper-ontology
bridges and their consistency, SSSOM mappings, AI-agent identity, review/approval
interchange, domain-specific historical interpretation, and controlled adoption research
for historians/archivists. The reports do not quantify migration costs, documentation
generator effectiveness or benefits of obligatory BFO/DUL adoption.

The existing [R9 task](../tasks/2026-10-27-R9-workflow-engines-and-their-vocabularies.md)
owns the engine and profile follow-up. Its unanswered questions should remain open
rather than being settled by these reports' gaps.

## Proposed implications

New entries **IMP-194–IMP-201** in
[implications-for-dmw.md](../implications-for-dmw.md#r7-r8-process-vocabulary-2026-10-27)
record the resulting proposals: audit before reuse, labels versus identity, plan/use/run
separation, correct parameter alignment, local governance and type semantics, optional
upper bridges, publication hygiene, and the R9 coverage boundary. They are recommendations
for Johannes, not decisions or permission to edit the vocabulary.
