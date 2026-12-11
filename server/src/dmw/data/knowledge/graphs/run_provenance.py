"""The provenance graph of a run (K-3, extended; built provisionally, awaiting acceptance):
PROV-O and P-Plan from a Thread's recorded facts, in a named graph of its own, as a pure
function of the facts and the IRI base.

- The run is the Thread, a `prov:Activity` of type `dmwt:Run`, associated with its host
  under the Workflow version as its plan (P-Plan's reading).
- Each step run is a `p-plan:Activity` of type `dmwt:StepRun`, part of the run, that
  corresponds to its placement; whoever carried it out is associated under the same plan,
  and the step definition version it ran is `dmwp:ranDefinition`.
- It used every version its request names and every input value; it generated the entries
  that record its outputs, each `prov:wasDerivedFrom` the input values the step run used,
  and when an output is recorded as an extraction result its extraction IRI is typed
  `dmwp:ExtractedStatements` and derived from that output (touching no stored extraction graph
  or digest). A value an earlier output gave is that output's entry, so the lineage joins
  there; any other value is the run's input (`InstanceIris.step_run_input`), whose
  `dcterms:type` says whether the run gave it or a binding's selector computed it.
- Each version is named as every other graph names it, and says what it is: an item version
  `dmwp:versionOf` its item, a segment `dcterms:isPartOf` its document version, the subject
  and a segment's document a `dmwp:Document`, the content version a `dmwp:ContentVersion`,
  the corpus version a `dmwp:Corpus`. A reference with a collection the run bound or its
  requests name is that collection's version; any other `<id>@<object id>` is an item
  version.
- An agent step names its route, the LLM it asked for and the LLM that actually ran
  (`dmwt:usedLlm`), and each DMW tool call it made (`dmwt:ToolCall`) with the tool's name,
  outcome, server start time and references read (names and IDs only). A tool step running a
  built-in tool uses that `dmwp:BuiltInTool`. Step start and end times come from the server's
  clock (`requested_at` and `ended_at` of the request and finish entries).
- A workspace file's metadata is one Web Annotation per key (`file_metadata.py`), stated by
  the step run that generated the value, or by the run for a value given to it; a step's
  file of the same path as one of its inputs describes that input (`described_file`).

Its own mapping version (`RUN_PROVENANCE_MAPPING`) is stated on the graph, so an extraction
result's stored graph and digest never change with it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import DMWP, BuiltinToolRef, described_file
from dmw.data.knowledge.graphs.file_metadata import file_metadata_quads
from dmw.data.knowledge.graphs.provenance_writer import ProvenanceGraphWriter
from dmw.kernel.dmw_terms import (
    AGENT_NAME,
    AGENT_VERSION,
    GIVEN_VALUE,
    PROVENANCE_MAPPING,
    RUN,
    SELECTOR_VALUE,
    SERVER_VERSION,
    STEP_RUN,
    TOOL_CALL,
    USED_LLM,
    ProvenanceRole,
)
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ConnectorId, ProjectId, ThreadId, UserId
from dmw.kernel.rdf import Iri, Literal
from dmw.kernel.rdf_vocabularies import (
    DCTERMS,
    P_PLAN,
    PROV,
    RDF_TYPE,
    SCHEMA,
    date_time_literal,
)
from dmw.kernel.refs import (
    SEGMENT_SEPARATOR,
    VERSION_SEPARATOR,
    CollectionVersionRef,
    SegmentRef,
    ThreadEntryRef,
    VersionRef,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.data.knowledge.domain.run_facts import (
        RecordedToolCall,
        RunFacts,
        StepRunFacts,
        UsedValue,
    )
    from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
    from dmw.kernel.rdf import Quad

RUN_PROVENANCE_MAPPING: Final = "dmw-run-provenance@6"
"""The version of what this module and `merge_provenance.py` write; a change to either is a
new version. @6 adds first-class review-chain activity classes (`dmwp:Merge`, `dmwp:Approval`)
beside the older `dcterms:type` concepts and replaces the provisional `dmwt:coversVersion` with
`dmwp:coversVersion` (council C1). @5 puts step run start and end times on the server's clock
(removing connector times), adds each agent step's DMW tool calls (`dmwt:ToolCall`, names and
IDs only), names a tool step's `dmwp:BuiltInTool`, states `dmwt:serverVersion` on agent and
tool step runs, collects all bound collections on the run's path so late-bound corpora never
get a false `dmwp:versionOf`, states `prov:wasDerivedFrom` from each generated output to the
step run's used values, and types each recorded extraction result IRI as
`dmwp:ExtractedStatements` derived from its output entry (touching no stored digest). @4 names
a run's content, corpus and source versions as collection versions (`collections/…`, as merge
and result graphs do; @3 and before wrote them as `items/<collection>/versions/<commit>`), ties
each item version to its item, types documents, segments, collection versions and input values,
and states what a merge changed and the merged content version selects. @3 added version
coverage and every approval of the merged head; @2 named each curator's first approval only."""

_INPUT_VALUE_SOURCES: Final = {"selector": SELECTOR_VALUE, "input": GIVEN_VALUE}


def run_provenance_quads(facts: RunFacts, iris: KnowledgeIris) -> list[Quad]:
    thread_id = ThreadId.parse(facts.thread_id)
    collections = frozenset(
        (
            *facts.collections,
            *(
                reference.partition(VERSION_SEPARATOR)[0]
                for step in facts.step_runs
                for reference in (step.content_version, step.corpus_version, step.source_version)
                if reference is not None
            ),
        )
    )
    writer = _RunWriter(iris, iris.run_provenance_graph(thread_id), collections)
    writer.write(facts)
    return writer.quads


@final
class _RunWriter(ProvenanceGraphWriter):
    __slots__ = ("_collections",)

    def __init__(self, iris: KnowledgeIris, graph: Iri, collections: frozenset[str]) -> None:
        super().__init__(iris, graph)
        self._collections = collections
        """The IDs of the collections whose versions the run bound or its requests name."""

    def write(self, facts: RunFacts) -> None:
        iris = self._iris
        self.add(self._graph, PROVENANCE_MAPPING, Literal(RUN_PROVENANCE_MAPPING))
        run = iris.thread(ThreadId.parse(facts.thread_id))
        self.add(run, RDF_TYPE, PROV["Activity"])
        self.add(run, DCTERMS["type"], RUN)
        self.add(run, DCTERMS["isPartOf"], iris.project(ProjectId.parse(facts.project_id)))
        self.add(run, PROV["startedAtTime"], date_time_literal(facts.started_at))
        plan = self._plan(facts.workflow)
        # Everyone who hosted the run, from its start; each step run names the one it ran for.
        for host in dict.fromkeys((facts.host, *(step.host for step in facts.step_runs))):
            self.associate(run, ProvenanceRole.HOST, self._user(host), plan=plan)
        if facts.started_by != facts.host:
            starter = self._user(facts.started_by)
            self.associate(run, ProvenanceRole.REQUESTER, starter, plan=None)
        for step_run in facts.step_runs:
            self._step_run(step_run, run)

    def _user(self, user_id: str) -> Iri:
        return self.person(self._iris.user(UserId.parse(user_id)))

    def _plan(self, workflow: str | None) -> Iri | None:
        if workflow is None:
            return None
        return self.item_version(VersionRef.parse(workflow))

    def _reference(self, text: str) -> Iri | None:
        """The entity a reference the run read names, stated with what it is; `None` for a
        citation without a version form (a DMW vocabulary release, a person's memory), which
        the Thread log keeps as it is."""
        before, separator, _ = text.partition(SEGMENT_SEPARATOR)
        try:
            if separator and VERSION_SEPARATOR not in before:
                return self.entity(self._iris.thread_entry(ThreadEntryRef.parse(text)))
            if separator:
                return self._segment(SegmentRef.parse(text))
            if before.partition(VERSION_SEPARATOR)[0] in self._collections:
                version = CollectionVersionRef.parse(text)
                return self.entity(self._iris.collection_version(version))
            return self.item_version(VersionRef.parse(text))
        except DmwError:
            return None

    def _segment(self, reference: SegmentRef) -> Iri:
        segment = self.entity(self._iris.segment(reference))
        self.add(segment, RDF_TYPE, DMWP.term("Segment"))
        self.add(segment, DCTERMS["isPartOf"], self._document(reference.document))
        return segment

    def _document(self, reference: VersionRef) -> Iri:
        document = self.item_version(reference)
        self.add(document, RDF_TYPE, DMWP.term("Document"))
        return document

    def _collection_version(self, text: str | None, kind: str | None) -> Iri | None:
        """The content, corpus or source version a step run's request names, of its kind."""
        if text is None:
            return None
        version = self.entity(self._iris.collection_version(CollectionVersionRef.parse(text)))
        if kind is not None:
            self.add(version, RDF_TYPE, DMWP.term(kind))
        return version

    def _read(self, activity: Iri, facts: StepRunFacts) -> None:
        """Every version the step run's request names and its tool calls read."""
        read = [
            self._collection_version(facts.content_version, "ContentVersion"),
            self._collection_version(facts.corpus_version, "Corpus"),
            self._collection_version(facts.source_version, None),
            *(self._reference(text) for text in facts.versions_used),
        ]
        if facts.builtin_tool is not None:
            tool_ref = BuiltinToolRef.parse(facts.builtin_tool)
            tool = self.entity(self._iris.builtin_tool(tool_ref.name, tool_ref.version))
            self.add(tool, RDF_TYPE, DMWP.term("BuiltInTool"))
            read.append(tool)
        if facts.subject is not None:
            subject = facts.subject
            read.append(
                self._segment(SegmentRef.parse(subject))
                if SEGMENT_SEPARATOR in subject
                else self._document(VersionRef.parse(subject))
            )
        for version in read:
            if version is not None:
                self.add(activity, PROV["used"], version)

    def _step_run(self, facts: StepRunFacts, run: Iri) -> None:
        iris = self._iris
        request = ThreadEntryRef.parse(facts.request)
        activity = self.step_run(request, facts.step_key, facts.placement)
        self.add(activity, DCTERMS["type"], STEP_RUN)
        self.add(activity, DCTERMS["source"], iris.thread_entry(request))
        if facts.result is not None:
            result = iris.thread_entry(ThreadEntryRef.parse(facts.result))
            self.add(activity, DCTERMS["source"], result)
        self.add(activity, PROV["startedAtTime"], date_time_literal(facts.requested_at))
        if facts.ended_at is not None:
            self.add(activity, PROV["endedAtTime"], date_time_literal(facts.ended_at))
        if facts.server_version is not None:
            self.add(activity, SERVER_VERSION, Literal(facts.server_version))
        if facts.step is not None:
            step = self.item_version(VersionRef.parse(facts.step))
            self.add(activity, DMWP.term("ranDefinition"), step)
            self.add(activity, PROV["used"], step)
        self._read(activity, facts)
        plan = self._plan(facts.placement.workflow if facts.placement else None)
        self._carried_out_by(activity, facts, self._user(facts.host), plan)
        files: dict[str, Iri] = {}
        used_values: list[Iri] = []
        for value in facts.used:
            used = self._used(activity, request, facts.step_key, value, run)
            used_values.append(used)
            if value.file is not None:
                files[value.file.path] = used
        for output in facts.generated:
            entry = ThreadEntryRef.parse(output.entry)
            generated = self.entity(iris.thread_entry(entry))
            self.add(activity, PROV["generated"], generated)
            self.add(generated, PROV["wasGeneratedBy"], activity)
            for used in used_values:
                self.add(generated, PROV["wasDerivedFrom"], used)
            if output.extraction_result:
                extraction = self.entity(iris.extraction(entry))
                self.add(extraction, RDF_TYPE, DMWP.term("ExtractedStatements"))
                self.add(extraction, PROV["wasDerivedFrom"], generated)
            if facts.placement is not None:
                step = iris.workflow_step(
                    VersionRef.parse(facts.placement.workflow), facts.placement.key
                )
                variable = step.child("outputs", output.part)
                self.add(generated, P_PLAN["correspondsToVariable"], variable)
            if output.file is not None:
                self._file(generated, output.file.path)
                # What a step states about a file it read describes that input.
                described = described_file(output.file.path, files, generated)
                self._metadata(generated, activity, output.file.metadata, described)
        for call in facts.tool_calls:
            self._tool_call(call, activity)

    def _tool_call(self, call: RecordedToolCall, step_run: Iri) -> None:
        """One DMW tool call an agent made during `step_run`: names and IDs only."""
        iris = self._iris
        entry = ThreadEntryRef.parse(call.entry)
        activity = iris.tool_call(entry)
        self.add(activity, RDF_TYPE, PROV["Activity"])
        self.add(activity, DCTERMS["type"], TOOL_CALL)
        self.add(activity, DCTERMS["isPartOf"], step_run)
        self.add(activity, DCTERMS["source"], iris.thread_entry(entry))
        self.add(activity, SCHEMA["name"], Literal(call.tool))
        self.add(activity, PROV["startedAtTime"], date_time_literal(call.started_at))
        if call.outcome == "ok":
            self.add(activity, SCHEMA["actionStatus"], SCHEMA["CompletedActionStatus"])
        else:
            self.add(activity, SCHEMA["actionStatus"], SCHEMA["FailedActionStatus"])
            self.add(activity, SCHEMA["error"], Literal(call.outcome))
        for text in call.references_read:
            if (used := self._reference(text)) is not None:
                self.add(activity, PROV["used"], used)

    def _carried_out_by(
        self, activity: Iri, facts: StepRunFacts, host: Iri, plan: Iri | None
    ) -> None:
        """Who carried the step run out, under the Workflow version as plan, and on whose
        behalf."""
        iris = self._iris
        connector: Iri | None = None
        if facts.connector_id is not None:
            connector = iris.connector(ConnectorId.parse(facts.connector_id))
            self.add(connector, RDF_TYPE, PROV["SoftwareAgent"])
            self.add(connector, PROV["actedOnBehalfOf"], host)
        match facts.kind:
            case "agent" if facts.route is not None:
                ran = facts.ran
                software = iris.software_agent(
                    facts.route.kind,
                    facts.route.name,
                    (ran.model if ran else None) or facts.route.requested_model,
                )
                self.add(software, RDF_TYPE, PROV["SoftwareAgent"])
                self.add(software, PROV["actedOnBehalfOf"], host)
                self.associate(activity, ProvenanceRole.AGENT, software, plan=plan)
                self.route(activity, facts.route)
                if ran is not None:
                    self.add(activity, AGENT_NAME, Literal(ran.name))
                    if ran.version is not None:
                        self.add(activity, AGENT_VERSION, Literal(ran.version))
                    if ran.model is not None:
                        self.add(activity, USED_LLM, Literal(ran.model))
                if connector is not None:
                    self.associate(activity, ProvenanceRole.CONNECTOR, connector, plan=None)
            case "person" if facts.performed_by is not None:
                person = self._user(facts.performed_by)
                self.associate(activity, ProvenanceRole.REVIEWER, person, plan=plan)
            case _ if connector is not None:
                self.associate(activity, ProvenanceRole.CONNECTOR, connector, plan=plan)
            case _:
                pass  # a built-in tool the server ran, or a request no one answered yet
        if facts.kind != "person":
            self.associate(activity, ProvenanceRole.HOST, host, plan=None)
        if facts.requested_by is not None:
            requester = self._user(facts.requested_by)
            self.associate(activity, ProvenanceRole.REQUESTER, requester, plan=None)

    def _used(
        self, activity: Iri, request: ThreadEntryRef, step_key: str, value: UsedValue, run: Iri
    ) -> Iri:
        """The value, used by `activity`. A value no entry holds was given to the run, which
        states its metadata; an entry's was stated by the step that generated it."""
        iris = self._iris
        if value.entry is not None:
            used = self.entity(iris.thread_entry(ThreadEntryRef.parse(value.entry)))
        else:
            used = self.entity(iris.step_run_input(request, step_key, value.input))
            if value.source is not None:
                self.add(used, DCTERMS["type"], _INPUT_VALUE_SOURCES[value.source])
            for text in value.references_read:
                if (source := self._reference(text)) is not None:
                    self.add(used, PROV["wasDerivedFrom"], source)
        self.add(activity, PROV["used"], used)
        if value.file is not None:
            self._file(used, value.file.path)
            if value.file.sha256 is not None:
                self.add(used, SCHEMA["sha256"], Literal(value.file.sha256))
            if value.entry is None:
                self._metadata(used, run, value.file.metadata, used)
        return used

    def _file(self, value: Iri, path: str) -> None:
        """A workspace file: its path in the host's workspace."""
        self.add(value, RDF_TYPE, DMWP.term("WorkspaceFile"))
        self.add(value, SCHEMA["name"], Literal(path))

    def _metadata(
        self, value: Iri, activity: Iri, metadata: Mapping[str, str], describes: Iri
    ) -> None:
        """The metadata stated with `value`, one Web Annotation per key."""
        if metadata:
            self.quads.extend(
                file_metadata_quads(
                    value,
                    activity,
                    metadata,
                    self._graph,
                    describes=describes if describes != value else None,
                )
            )
