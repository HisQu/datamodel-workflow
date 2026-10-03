"""Pure WP11 proposal and exact-source boundary tests; no model calls."""

from __future__ import annotations

import json

from datamodel_workflow.datamodel.design.proposals import (
    AssertionRef,
    ModelProposal,
    parse_model,
    parse_plan,
    validate_evidence,
    validate_model_links,
)
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)
from datamodel_workflow.datamodel.validation.models import RdfTerm

_TBOX = """@prefix own: <https://example.org/own#> .
@prefix ext: <https://example.org/ext#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
ext:Person a owl:Class .
own:Petition a owl:Class .
own:Petitioner a owl:Class .
"""
_ABOX = """@prefix own: <https://example.org/own#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
own:item1 rdf:type own:Petition ; own:petitioner own:person1 .
"""
_ASSERTION = {
    "subject_iri": "https://example.org/own#item1",
    "predicate_iri": "https://example.org/own#petitioner",
    "object": {"kind": "uri", "value": "https://example.org/own#person1"},
}


def _proposal(**changes: object) -> ModelProposal:
    value: dict[str, object] = {
        "summary": "The petition names one petitioner.",
        "tbox": _TBOX,
        "abox": _ABOX,
        "shapes": "",
        "queries": [{"question_id": "q1", "query": "ASK { ?s ?p ?o }"}],
        "evidence": [],
    }
    value.update(changes)
    parsed, issues = parse_model(json.dumps(value))
    assert parsed is not None, issues
    return parsed


def _source(text: str = "Peter 😀 bittet.") -> SourceDocument:
    reference = document_reference(
        project_id="rg", corpus_id="rg1", document_id="same", revision="v1", text=text
    )
    segment = segment_reference(
        document=reference, segment_id="header", text=text, start=0, end=len(text)
    )
    return SourceDocument(
        source_id="src1", document=reference, text=text, segments=(segment,)
    )


def _evidence(*, quote: str = "Peter 😀", end: int = 7) -> dict[str, object]:
    return {
        **_ASSERTION,
        "source_id": "src1",
        "segment_id": "header",
        "start": 0,
        "end": end,
        "quote": quote,
        "basis": "explicit",
    }


def test_plan_and_model_have_no_model_authored_review_authority() -> None:
    plan, issues = parse_plan(
        json.dumps(
            {
                "summary": "Model petitions and their evidence.",
                "questions": [
                    {
                        "id": "q1",
                        "question": "Who petitioned?",
                        "rationale": "The request asks who.",
                    }
                ],
            }
        )
    )
    assert plan is not None and not issues
    assert validate_model_links(plan, _proposal()) == ()
    assert [
        issue.code for issue in validate_model_links(plan, _proposal(queries=[]))
    ] == ["query_missing"]

    forged, issues = parse_plan(
        json.dumps(
            {
                "summary": "forged",
                "questions": [
                    {
                        "id": "q1",
                        "question": "Q?",
                        "rationale": "R",
                        "reviewed_revision": "fake",
                    }
                ],
            }
        )
    )
    assert forged is None
    assert issues[0].code == "invalid_proposal"
    duplicate, issues = parse_plan('{"summary":"one","summary":"two"}')
    assert duplicate is None and issues[0].code == "invalid_json"
    invalid_unicode, issues = parse_plan("\ud800")
    assert invalid_unicode is None and issues[0].code == "invalid_json"


def test_plan_and_model_accept_one_whole_json_fence() -> None:
    plan_json = json.dumps(
        {
            "summary": "One sourced question",
            "questions": [
                {
                    "id": "q1",
                    "question": "Who?",
                    "rationale": "The source names someone.",
                }
            ],
        }
    )
    bare, issues = parse_plan(plan_json)
    assert bare is not None and not issues
    fenced, issues = parse_plan(f"```json\n{plan_json}\n```")
    assert fenced == bare and not issues
    model_json = _proposal().model_dump_json()
    model, issues = parse_model(f"\n```json\n{model_json}\n```\n")
    assert model == _proposal() and not issues


def test_json_fence_does_not_accept_ambiguous_or_invalid_documents() -> None:
    valid = '{"summary":"one","questions":[{"id":"q1","question":"Who?","rationale":"why"}]}'
    invalid = (
        "Explanation:\n```json\n" + valid + "\n```",
        "```json\n" + valid + "\n```\nMore text",
        "```json\n" + valid + "\n```\n```json\n" + valid + "\n```",
        "```json\n{broken}\n```",
        '```json\n{"summary":"one","summary":"two"}\n```',
        '```json\n{"summary":NaN,"questions":[]}\n```',
        '```json\n{"summary":Infinity,"questions":[]}\n```',
        '```json\n{"summary":1e400,"questions":[]}\n```',
    )
    for raw in invalid:
        parsed, issues = parse_plan(raw)
        assert parsed is None and issues[0].code == "invalid_json"


def test_source_evidence_uses_exact_codepoint_span_and_assessed_coverage() -> None:
    model = _proposal(evidence=[_evidence()])
    required = AssertionRef(
        subject_iri=_ASSERTION["subject_iri"],  # type: ignore[arg-type]
        predicate_iri=_ASSERTION["predicate_iri"],  # type: ignore[arg-type]
        object=RdfTerm("uri", "https://example.org/own#person1"),
    )
    checked = validate_evidence(model, (_source(),), required_assertions=(required,))
    assert checked.coverage_assessed and checked.issues == ()
    unassessed = validate_evidence(model, (_source(),))
    assert not unassessed.coverage_assessed and unassessed.issues == ()

    wrong = _proposal(evidence=[_evidence(quote="Peter", end=7)])
    codes = [
        issue.code
        for issue in validate_evidence(
            wrong, (_source(),), required_assertions=(required,)
        ).issues
    ]
    assert codes == ["invalid_source_span", "evidence_missing"]
    absent = validate_evidence(
        _proposal(), (_source(),), required_assertions=(required,)
    )
    assert [issue.code for issue in absent.issues] == ["evidence_missing"]


def test_source_id_binds_full_revision_not_ambiguous_document_id() -> None:
    other = document_reference(
        project_id="other",
        corpus_id="rg1",
        document_id="same",
        revision="v1",
        text="Peter 😀 bittet.",
    )
    other_segment = segment_reference(
        document=other, segment_id="header", text="Peter 😀 bittet.", start=0, end=15
    )
    source = SourceDocument(
        source_id="src2",
        document=other,
        text="Peter 😀 bittet.",
        segments=(other_segment,),
    )
    checked = validate_evidence(_proposal(evidence=[_evidence()]), (source,))
    assert [issue.code for issue in checked.issues] == ["unknown_source"]


def test_evidence_matches_plain_and_explicit_xsd_string_without_weakening_spans() -> (
    None
):
    name = "Peter \U0001f600"
    predicate = "https://example.org/own#name"
    assertion = {
        "subject_iri": _ASSERTION["subject_iri"],
        "predicate_iri": predicate,
        "object": {
            "kind": "literal",
            "value": name,
            "datatype": "http://www.w3.org/2001/XMLSchema#string",
        },
    }
    model = _proposal(
        abox=f'<{_ASSERTION["subject_iri"]}> <{predicate}> "{name}" .',
        evidence=[{**_evidence(), **assertion}],
    )
    plain = AssertionRef(
        subject_iri=_ASSERTION["subject_iri"],  # type: ignore[arg-type]
        predicate_iri=predicate,
        object=RdfTerm("literal", name),
    )
    assert (
        validate_evidence(model, (_source(),), required_assertions=(plain,)).issues
        == ()
    )
    assert (
        model.evidence[0].object.datatype == "http://www.w3.org/2001/XMLSchema#string"
    )

    wrong_span = _proposal(
        abox=model.abox, evidence=[{**_evidence(quote="Peter"), **assertion}]
    )
    assert [
        issue.code
        for issue in validate_evidence(
            wrong_span,
            (_source(),),
            required_assertions=(plain,),
        ).issues
    ] == ["invalid_source_span", "evidence_missing"]

    for other in (
        RdfTerm("literal", name, language="en"),
        RdfTerm("literal", name, datatype="http://www.w3.org/2001/XMLSchema#token"),
        RdfTerm("literal", "Peter"),
    ):
        required = plain.model_copy(update={"object": other})
        assert [
            issue.code
            for issue in validate_evidence(
                model,
                (_source(),),
                required_assertions=(required,),
            ).issues
        ] == ["evidence_missing"]


def test_string_evidence_matches_bare_and_typed_abox_in_both_directions() -> None:
    source = _source("Peter bittet.")
    subject = "https://example.org/own#item1"
    predicate = "https://example.org/own#name"
    xsd_string = "http://www.w3.org/2001/XMLSchema#string"
    for abox_typed in (False, True):
        suffix = f"^^<{xsd_string}>" if abox_typed else ""
        abox = f'<{subject}> <{predicate}> "Peter"{suffix} .'
        for evidence_typed in (False, True):
            object_term = {"kind": "literal", "value": "Peter"}
            if evidence_typed:
                object_term["datatype"] = xsd_string
            claim = {
                **_evidence(quote="Peter", end=5),
                "subject_iri": subject,
                "predicate_iri": predicate,
                "object": object_term,
            }
            model = _proposal(abox=abox, evidence=[claim])
            required = AssertionRef(
                subject_iri=subject,
                predicate_iri=predicate,
                object=RdfTerm(
                    "literal",
                    "Peter",
                    datatype=xsd_string if not evidence_typed else None,
                ),
            )
            assert (
                validate_evidence(
                    model, (source,), required_assertions=(required,)
                ).issues
                == ()
            )
            assert model.evidence[0].object.datatype == (
                xsd_string if evidence_typed else None
            )

            invalid_span = _proposal(abox=abox, evidence=[{**claim, "quote": "Pete"}])
            assert [
                issue.code
                for issue in validate_evidence(
                    invalid_span,
                    (source,),
                    required_assertions=(required,),
                ).issues
            ] == ["invalid_source_span", "evidence_missing"]
