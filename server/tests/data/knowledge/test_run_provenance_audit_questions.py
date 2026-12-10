"""Competency questions an audit of an accepted statement asks the run and merge graphs
(mapping `dmw-run-provenance@4`; built provisionally, awaiting acceptance), each with its
complete expected answer: which item a used version is of, without a content version's graph
(statement audit, gap 9); the content version a step read is the one a merge made (gap 4);
what each source a step read is (gap 10); which versions a merged content version selects
(gap 5). Fictional facts only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pyoxigraph

from dmw.data import (
    GeneratedValue,
    KnowledgeIris,
    MergeFacts,
    RecordedPlacement,
    RecordedRoute,
    RunFacts,
    StepRunFacts,
    UsedValue,
    merge_provenance_quads,
    run_provenance_quads,
)
from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ThreadId
from dmw.kernel.rdf import canonical_n_quads
from dmw.kernel.refs import CollectionVersionRef, SegmentRef, ThreadEntryRef, VersionRef
from tests.data.knowledge import fictional_facts as fictional

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.kernel.rdf import Quad

IRIS: Final = KnowledgeIris("http://dmw.example.invalid/id")
THREAD: Final = ThreadId.parse(fictional.THREAD)
CHANGE_SET: Final = str(ChangeSetId.generate())
CONTENT: Final = CollectionId.generate()
CORPUS: Final = f"{CollectionId.generate()}@{'a' * 40}"
GUIDELINE: Final = f"{ItemId.generate()}@{'b' * 40}"
PICKED: Final = f"{ItemId.generate()}@{'c' * 40}"
HEAD_SEGMENT: Final = f"{fictional.DOCUMENT}#head"
ENTRY_SEGMENT: Final = f"{fictional.DOCUMENT}#subentry.1"
REQUEST: Final = ThreadEntryRef(THREAD, 4)

PREFIXES: Final = """
PREFIX dcterms: <http://purl.org/dc/terms/>
PREFIX dmwp: <https://w3id.org/hisqu/dmw/process#>
PREFIX dmwt: <https://w3id.org/hisqu/dmw/terms#>
PREFIX prov: <http://www.w3.org/ns/prov#>
"""


def _content(commit: str) -> str:
    return f"{CONTENT}@{commit * 40}"


def _run() -> RunFacts:
    """One agent step at the content version a merge made: it reads the subject's head
    segment, a guideline a binding selected, a text a binding cut from the document at that
    content version, earlier results a selector found none of, an intent the run gave and an
    item a person picked."""
    extract = StepRunFacts(
        kind="agent",
        step_key="extract",
        request=str(REQUEST),
        result=f"{fictional.THREAD}#6",
        outcome="completed",
        placement=RecordedPlacement(workflow=fictional.WORKFLOW, key="extract"),
        step=fictional.STEP,
        versions_used=(fictional.PROMPT,),
        content_version=_content("3"),
        corpus_version=CORPUS,
        subject=HEAD_SEGMENT,
        used=(
            UsedValue(input="earlier", entry=None, source="selector"),
            UsedValue(
                input="guideline", entry=None, references_read=(GUIDELINE,), source="selector"
            ),
            UsedValue(input="intent", entry=None, source="input"),
            # A person picked an item for this input: the run gave it, read from that version.
            UsedValue(input="picked", entry=None, references_read=(PICKED,), source="input"),
            UsedValue(
                input="text",
                entry=None,
                references_read=(ENTRY_SEGMENT, _content("3")),
                source="selector",
            ),
        ),
        generated=(GeneratedValue(entry=f"{fictional.THREAD}#5", part="result"),),
        route=RecordedRoute(kind="agent", name="fictional-agent", requested_model=None),
        host=fictional.HOST,
        requested_at=fictional.AT,
    )
    return RunFacts(
        project_id=fictional.PROJECT,
        thread_id=fictional.THREAD,
        host=fictional.HOST,
        started_by=fictional.HOST,
        started_at=fictional.AT,
        workflow=fictional.WORKFLOW,
        step_runs=(extract,),
    )


def _merge() -> MergeFacts:
    """The merge that made the run's content version: it changed the guideline and the
    prompt."""
    return MergeFacts(
        project_id=fictional.PROJECT,
        change_set_id=CHANGE_SET,
        base=_content("1"),
        head=_content("2"),
        merged=_content("3"),
        curator=fictional.REVIEWER,
        merged_at=fictional.AT,
        approvals=(),
        changed=tuple(sorted((GUIDELINE, fictional.PROMPT))),
        check_runs=(),
    )


def _rows(query: str, quads: Iterable[Quad]) -> set[tuple[str, ...]]:
    store = pyoxigraph.Store()
    store.load(canonical_n_quads(list(quads)), pyoxigraph.RdfFormat.N_QUADS)
    solutions = store.query(PREFIXES + query, use_default_graph_as_union=True)
    assert isinstance(solutions, pyoxigraph.QuerySolutions)
    return {tuple(term.value for term in solution if term is not None) for solution in solutions}


def _version(text: str) -> str:
    return IRIS.item_version(VersionRef.parse(text)).value


def _item(text: str) -> str:
    return IRIS.item(VersionRef.parse(text).item_id).value


STEP_RUN: Final = IRIS.step_run(REQUEST, "extract").value
CONTENT_VERSION: Final = IRIS.collection_version(CollectionVersionRef.parse(_content("3"))).value

ITEM_OF_EACH_VERSION_USED: Final = """
SELECT ?version ?item WHERE {
  { ?stepRun prov:used ?version } UNION { ?stepRun prov:used/prov:wasDerivedFrom ?version }
  ?stepRun dcterms:type dmwt:StepRun .
  ?version dmwp:versionOf ?item .
}
"""
"""Gap 9: the item of each version a step run used or read through an input, from the run
graph alone, so a version no content version holds is still matched to its item."""


def test_each_version_a_step_run_used_names_its_item_in_the_run_graph() -> None:
    assert _rows(ITEM_OF_EACH_VERSION_USED, run_provenance_quads(_run(), IRIS)) == {
        (_version(text), _item(text))
        for text in (fictional.STEP, fictional.PROMPT, GUIDELINE, PICKED)
    }


MERGE_OF_THE_CONTENT_VERSION_READ: Final = """
SELECT ?stepRun ?merge WHERE {
  ?stepRun dcterms:type dmwt:StepRun ; prov:used ?contentVersion .
  ?contentVersion a dmwp:ContentVersion .
  ?merge dcterms:type dmwt:Merge ; prov:generated ?contentVersion .
}
"""
"""Gap 4: the merge that made the content version a step run read; the run and merge graphs
name that content version alike."""


def test_the_content_version_a_step_read_joins_the_merge_that_made_it() -> None:
    quads = [*run_provenance_quads(_run(), IRIS), *merge_provenance_quads(_merge(), IRIS)]
    merge = IRIS.merge(ChangeSetId.parse(CHANGE_SET)).value
    assert _rows(MERGE_OF_THE_CONTENT_VERSION_READ, quads) == {(STEP_RUN, merge)}


KIND_OF_EACH_SOURCE_READ: Final = """
SELECT ?source ?kind WHERE {
  ?stepRun dcterms:type dmwt:StepRun .
  {
    ?stepRun prov:used ?source
  } UNION {
    ?stepRun prov:used/prov:wasDerivedFrom ?source
  } UNION {
    ?stepRun (prov:used|prov:used/prov:wasDerivedFrom)/dcterms:isPartOf ?source
  }
  VALUES ?kind {
    dmwp:Document dmwp:Segment dmwp:ContentVersion dmwp:Corpus dmwt:GivenValue dmwt:SelectorValue
  }
  { ?source a ?kind } UNION { ?source dcterms:type ?kind }
}
"""
"""Gap 10: what each source a step run read is: a document version, a segment of one, a
content or corpus version, a value the run gave or one a selector computed."""


def test_each_source_a_step_run_read_says_what_it_is() -> None:
    def segment(text: str) -> str:
        return IRIS.segment(SegmentRef.parse(text)).value

    def value(name: str) -> str:
        return IRIS.step_run_input(REQUEST, "extract", name).value

    process, terms = "https://w3id.org/hisqu/dmw/process#", "https://w3id.org/hisqu/dmw/terms#"
    corpus = IRIS.collection_version(CollectionVersionRef.parse(CORPUS)).value
    assert _rows(KIND_OF_EACH_SOURCE_READ, run_provenance_quads(_run(), IRIS)) == {
        (_version(fictional.DOCUMENT), f"{process}Document"),
        (segment(HEAD_SEGMENT), f"{process}Segment"),
        (segment(ENTRY_SEGMENT), f"{process}Segment"),
        (CONTENT_VERSION, f"{process}ContentVersion"),
        (corpus, f"{process}Corpus"),
        (value("earlier"), f"{terms}SelectorValue"),
        (value("guideline"), f"{terms}SelectorValue"),
        (value("text"), f"{terms}SelectorValue"),
        (value("intent"), f"{terms}GivenValue"),
        (value("picked"), f"{terms}GivenValue"),
    }


VERSIONS_A_MERGE_MADE_SELECTED: Final = """
SELECT ?item ?version ?head WHERE {
  ?merge dcterms:type dmwt:Merge ; prov:generated ?merged ; prov:used ?head .
  ?merged dmwp:selects ?version .
  ?version dmwp:versionOf ?item ; dmwp:touchedIn ?head .
}
"""
"""Gap 5 (decision Q12: selection in a context, no current version): which version of each
item the content version a merge made selects, and the change set head that changed it."""


def test_a_merged_content_version_selects_the_changed_versions_at_the_merged_head() -> None:
    head = IRIS.collection_version(CollectionVersionRef.parse(_content("2"))).value
    assert _rows(VERSIONS_A_MERGE_MADE_SELECTED, merge_provenance_quads(_merge(), IRIS)) == {
        (_item(text), _version(text), head) for text in (GUIDELINE, fictional.PROMPT)
    }
