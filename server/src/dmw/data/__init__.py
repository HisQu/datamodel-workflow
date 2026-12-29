"""Knowledge data (module D). Specs: docs/components/checks.md (M2) and
docs/components/knowledge-data.md (M6).

Owns extracted graphs with their provenance, check reports and exports. Stores a step's
extracted data, runs SHACL and competency-question checks, and exports datasets.

Built in M2: the embedded check engine behind the kernel's check contract
(`dmw.kernel.checks`): SHACL with pySHACL, OWL 2 RL closure with `reasonable`, competency
questions and consistency rules as SPARQL on Oxigraph, all within configured limits.

Built in M6: extraction results from Thread outputs with PROV-O provenance from recorded
facts, their curation, immutable dataset versions with byte-stable packages, IRIs under
one configured base, and the forward export to Graph Store endpoints and directories.

May import project content (B) and the kernel. Other modules and the API use only what
this package exports.
"""

from dmw.data.checks.engine import EmbeddedCheckEngine
from dmw.data.checks.outcomes import CheckLimits
from dmw.data.curation_kinds import DATA_CURATABLE_ITEM_KINDS, KNOWLEDGE_DATA_CURATION_KIND
from dmw.data.knowledge.companion_admissions import (
    Admission,
    AdmissionState,
    CompanionCapture,
    CompanionProposal,
)
from dmw.data.knowledge.domain.accepted_data import (
    AcceptedInstanceData,
    AcceptedStatement,
)
from dmw.data.knowledge.domain.bulk_decisions import (
    BulkDecisionRefusal,
    bulk_refusal,
    checks_refusal,
    replay_refusal,
)
from dmw.data.knowledge.domain.curation import (
    AcceptanceSubject,
    BulkMark,
    CurationDecision,
    CurationDecisionKind,
    CurationState,
    ExtractionRecord,
    GraphDigests,
)
from dmw.data.knowledge.domain.datasets import (
    DatasetMember,
    DatasetMetadata,
    DatasetRecord,
    DatasetRelease,
    DatasetVersion,
)
from dmw.data.knowledge.domain.exports import ExportRecord, ExportState, GraphReceipt
from dmw.data.knowledge.domain.facts import (
    AgentGeneration,
    CarriedForwardGeneration,
    ExtractionFacts,
    HumanGeneration,
    InstanceDataFacts,
    LabelFacts,
    RecordedAgent,
    RecordedAnnotation,
    RecordedEvidence,
    RecordedPlacement,
    RecordedRoute,
    RecordedStatement,
)
from dmw.data.knowledge.domain.lineages import revision_base
from dmw.data.knowledge.domain.reading_round_export import (
    MissingItemRow,
    RoundExport,
    StatementRow,
)
from dmw.data.knowledge.domain.reading_rounds import (
    DocumentReading,
    LabelChoice,
    MissingItem,
    ReadingRound,
    RoundRerun,
    RoundState,
    StagedReading,
    StatementVerdict,
    Verdict,
    Visibility,
    round_not_found,
)
from dmw.data.knowledge.domain.reading_units import ReadingUnit, UnitShapes
from dmw.data.knowledge.domain.release_checks import (
    MemberCheck,
    MemberCheckStatus,
    MemberProblem,
    ReleaseChecks,
    ShapesOutcome,
    TermsOutcome,
)
from dmw.data.knowledge.domain.result_keys import ResultReference
from dmw.data.knowledge.domain.run_facts import (
    GeneratedValue,
    MergeFacts,
    RecordedApproval,
    RecordedCheckResult,
    RecordedCheckRun,
    RecordedFile,
    RecordedToolCall,
    RunFacts,
    StepRunFacts,
    UsedValue,
)
from dmw.data.knowledge.domain.source_updates import CarriedAnchor, evidence_spans
from dmw.data.knowledge.domain.values import CurationDecisionId, DatasetId, ExportId
from dmw.data.knowledge.domain.vita_assembly import (
    AssembledVita,
    AssemblyStatement,
    VitaPart,
    assemble_vita,
    vita_statements,
)
from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
from dmw.data.knowledge.graphs.instance_assertions import (
    DocumentUse,
    named_triples,
    uses_by_document,
)
from dmw.data.knowledge.graphs.iri_forms import (
    AgentIri,
    BuiltinToolIri,
    ChangeSetIri,
    CheckRunIri,
    CollectionVersionIri,
    CurationDecisionIri,
    DatasetIri,
    ExtractionIri,
    ItemIri,
    ItemVersionIri,
    LlmRouteIri,
    ProjectIri,
    ResolvedIri,
    TermsIri,
    ThreadIri,
)
from dmw.data.knowledge.graphs.mapping import ProvenanceMapping, load_provenance_mapping
from dmw.data.knowledge.graphs.merge_provenance import merge_provenance_quads
from dmw.data.knowledge.graphs.packages import (
    ACCEPTANCE_MAPPING,
    PackageFormat,
    acceptance_quads,
    serialise_package,
)
from dmw.data.knowledge.graphs.regest_values import (
    RegestAnchor,
    RegestDocument,
    RegestIndividual,
    RegestResult,
    RegestSource,
    RegestTerm,
    RegestView,
)
from dmw.data.knowledge.graphs.regest_view import (
    RegestResultGraph,
    numbered_statements,
    project_regest,
    project_regest_turtle,
    regest_sources,
)
from dmw.data.knowledge.graphs.release_graphs import (
    ModelModule,
    SourceDocument,
    SourceSegment,
    source_graph_quads,
    source_segment_paths,
)
from dmw.data.knowledge.graphs.run_provenance import (
    RUN_PROVENANCE_MAPPING,
    run_provenance_quads,
)
from dmw.data.knowledge.module import KnowledgeData, build_knowledge_data
from dmw.data.knowledge.researchspace.domain import Publication, PublicationState
from dmw.data.knowledge.researchspace.ports import (
    Configuration,
    ProjectFolder,
    ReleaseInput,
    ResearchSpaceConfigurator,
    ResearchSpaceRuntime,
    RuntimeStatus,
)
from dmw.data.knowledge.researchspace.service import PublishingView
from dmw.data.knowledge.services.datasets import DatasetView, VersionRequest
from dmw.data.knowledge.services.extractions import (
    DecidedExtraction,
    RecordedExtraction,
    TermUse,
)
from dmw.data.knowledge.services.publications import NanopublicationExport
from dmw.data.knowledge.services.reading_round_reruns import ItemReruns
from dmw.data.knowledge.services.reading_round_values import (
    ItemRequest,
    ItemView,
    RoundOpening,
    RoundView,
)
from dmw.data.knowledge.services.release_sources import InstanceDataCheck
from dmw.data.knowledge.services.releases import ReleaseView
from dmw.data.knowledge.services.result_counts import (
    AcceptedResultCounts,
    accepted_result_counts,
)
from dmw.data.knowledge.services.result_erasure import RunResults
from dmw.data.knowledge.services.result_projects import result_not_found
from dmw.data.module import DataModule, build_check_engine, open_data_module
from dmw.data.native_workers import NativeComponentUnavailableError, NativeThreadsState
from dmw.data.rdf_answers import SolutionTable
from dmw.kernel.reference_texts import ResultKeyText
from dmw.kernel.refs import ResultKey

__all__ = [
    "ACCEPTANCE_MAPPING",
    "DATA_CURATABLE_ITEM_KINDS",
    "KNOWLEDGE_DATA_CURATION_KIND",
    "RUN_PROVENANCE_MAPPING",
    "AcceptanceSubject",
    "AcceptedInstanceData",
    "AcceptedResultCounts",
    "AcceptedStatement",
    "Admission",
    "AdmissionState",
    "AgentGeneration",
    "AgentIri",
    "AssembledVita",
    "AssemblyStatement",
    "BuiltinToolIri",
    "BulkDecisionRefusal",
    "BulkMark",
    "CarriedAnchor",
    "CarriedForwardGeneration",
    "ChangeSetIri",
    "CheckLimits",
    "CheckRunIri",
    "CollectionVersionIri",
    "CompanionCapture",
    "CompanionProposal",
    "Configuration",
    "CurationDecision",
    "CurationDecisionId",
    "CurationDecisionIri",
    "CurationDecisionKind",
    "CurationState",
    "DataModule",
    "DatasetId",
    "DatasetIri",
    "DatasetMember",
    "DatasetMetadata",
    "DatasetRecord",
    "DatasetRelease",
    "DatasetVersion",
    "DatasetView",
    "DecidedExtraction",
    "DocumentReading",
    "DocumentUse",
    "EmbeddedCheckEngine",
    "ExportId",
    "ExportRecord",
    "ExportState",
    "ExtractionFacts",
    "ExtractionIri",
    "ExtractionRecord",
    "GeneratedValue",
    "GraphDigests",
    "GraphReceipt",
    "HumanGeneration",
    "InstanceDataCheck",
    "InstanceDataFacts",
    "ItemIri",
    "ItemRequest",
    "ItemReruns",
    "ItemVersionIri",
    "ItemView",
    "KnowledgeData",
    "KnowledgeIris",
    "LabelChoice",
    "LabelFacts",
    "LlmRouteIri",
    "MemberCheck",
    "MemberCheckStatus",
    "MemberProblem",
    "MergeFacts",
    "MissingItem",
    "MissingItemRow",
    "ModelModule",
    "NanopublicationExport",
    "NativeComponentUnavailableError",
    "NativeThreadsState",
    "PackageFormat",
    "ProjectFolder",
    "ProjectIri",
    "ProvenanceMapping",
    "Publication",
    "PublicationState",
    "PublishingView",
    "ReadingRound",
    "ReadingUnit",
    "RecordedAgent",
    "RecordedAnnotation",
    "RecordedApproval",
    "RecordedCheckResult",
    "RecordedCheckRun",
    "RecordedEvidence",
    "RecordedExtraction",
    "RecordedFile",
    "RecordedPlacement",
    "RecordedRoute",
    "RecordedStatement",
    "RecordedToolCall",
    "RegestAnchor",
    "RegestDocument",
    "RegestIndividual",
    "RegestResult",
    "RegestResultGraph",
    "RegestSource",
    "RegestTerm",
    "RegestView",
    "ReleaseChecks",
    "ReleaseInput",
    "ReleaseView",
    "ResearchSpaceConfigurator",
    "ResearchSpaceRuntime",
    "ResolvedIri",
    "ResultKey",
    "ResultKeyText",
    "ResultReference",
    "RoundExport",
    "RoundOpening",
    "RoundRerun",
    "RoundState",
    "RoundView",
    "RunFacts",
    "RunResults",
    "RuntimeStatus",
    "ShapesOutcome",
    "SolutionTable",
    "SourceDocument",
    "SourceSegment",
    "StagedReading",
    "StatementRow",
    "StatementVerdict",
    "StepRunFacts",
    "TermUse",
    "TermsIri",
    "TermsOutcome",
    "ThreadIri",
    "UnitShapes",
    "UsedValue",
    "Verdict",
    "VersionRequest",
    "Visibility",
    "VitaPart",
    "acceptance_quads",
    "accepted_result_counts",
    "assemble_vita",
    "build_check_engine",
    "build_knowledge_data",
    "bulk_refusal",
    "checks_refusal",
    "evidence_spans",
    "load_provenance_mapping",
    "merge_provenance_quads",
    "named_triples",
    "numbered_statements",
    "open_data_module",
    "project_regest",
    "project_regest_turtle",
    "regest_sources",
    "replay_refusal",
    "result_not_found",
    "revision_base",
    "round_not_found",
    "run_provenance_quads",
    "serialise_package",
    "source_graph_quads",
    "source_segment_paths",
    "uses_by_document",
    "vita_statements",
]
