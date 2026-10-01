"""Loopback-only scripted Chat Completions for the local research trial.

This developer process has no upstream provider connection. Unexpected calls fail
closed; it never supplies a fallback reply or approves a draft.
"""

from __future__ import annotations

import argparse
import hmac
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from threading import Lock

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.generation.stages.artifacts import ABoxProposal

from .cq_merge_fixture import CQ_MERGE_STEPS, cq_merge_reply
from .catalogue_fixture import CATALOGUE_STEPS, catalogue_reply
from .model_example_fixture import MODEL_EXAMPLE_STEPS, model_example_reply
from .ontology_record_fixture import ONTOLOGY_RECORD_STEPS, ontology_record_reply
from .search_fixture import scoped_search_reply
from .starter_fixture import STARTER_STEPS, starter_reply


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "scripts" / "testdata" / "research_trial"
MODEL = "meta-llama-3.1-8b-instruct"
RESEARCH_LOOP_STEPS = (
    ("plan", "Research intent:", "plan_initial.json"),
    ("model", "Proposed interpretation and questions:", "model_initial.json"),
    ("plan", "Research intent:", "plan_revised.json"),
    ("model", "Proposed interpretation and questions:", "model_revised.json"),
    ("extract", "Extract only source-supported instance assertions", "extraction.json"),
    (
        "extract",
        "Keep Alice's petition separate in the extraction.",
        "extraction_corrected.json",
    ),
)
CQ_ONLY_STEPS = (
    (
        "cq",
        "Translate the research intent into proposed plain-language competency questions.",
        "cq_initial.json",
    ),
    (
        "cq",
        "Translate the research intent into proposed plain-language competency questions.",
        "cq_revised.json",
    ),
)
COHORT_CQ_STEPS = (
    ("cq", "D2 cohort CQ trial:", ""),
    ("cq", "D2 cohort CQ trial:", ""),
)
SCOPED_SEARCH_STEPS = (
    ("search", "D2 scoped-search trial:", ""),
    ("abox", "D2 scoped-search trial:", ""),
    ("ai_review", "D2 scoped-search trial:", ""),
)
MODEL_FIXTURE = "model_initial.json"
ARTIFACT_STEPS = (
    ("tbox", "D2 standalone TBox trial:", MODEL_FIXTURE),
    ("abox", "D2 standalone ABox trial:", MODEL_FIXTURE),
    ("shacl", "D2 standalone SHACL trial:", MODEL_FIXTURE),
    ("plan", "D2 composed model trial:", "plan_initial.json"),
    ("tbox", "D2 composed model trial:", MODEL_FIXTURE),
    ("abox", "D2 composed model trial:", MODEL_FIXTURE),
    ("shacl", "D2 composed model trial:", MODEL_FIXTURE),
    ("model", "D2 composed model trial:", MODEL_FIXTURE),
)
VERIFICATION_STEPS = (
    ("plan", "D2 verification trial:", "plan_initial.json"),
    ("tbox", "D2 verification trial:", MODEL_FIXTURE),
    ("abox", "D2 verification trial:", MODEL_FIXTURE),
    ("shacl", "D2 verification trial:", MODEL_FIXTURE),
)
ASSESSMENT_STEPS = (
    ("plan", "D2 assessment trial:", "plan_initial.json"),
    ("tbox", "D2 assessment trial:", MODEL_FIXTURE),
    ("abox", "D2 assessment trial:", MODEL_FIXTURE),
    ("shacl", "D2 assessment trial:", MODEL_FIXTURE),
    ("ai_review", "D2 assessment trial:", ""),
)
VALIDATION_STEPS = VERIFICATION_STEPS + ASSESSMENT_STEPS
HUMAN_GATE_STEPS = (
    ("plan", "D2 human-gate continuation trial:", "plan_initial.json"),
    ("tbox", "D2 human-gate continuation trial:", MODEL_FIXTURE),
    ("abox", "D2 human-gate continuation trial:", MODEL_FIXTURE),
    ("shacl", "D2 human-gate continuation trial:", MODEL_FIXTURE),
    ("model", "D2 human-gate continuation trial:", MODEL_FIXTURE),
    ("plan", "D2 human-gate changes trial:", "plan_initial.json"),
)
TEMPLATE_MATERIAL_STEPS = (
    ("annotation", "Ada petitioned in the fictional archive.", ""),
    ("plan", "D2 template material example trial:", "plan_initial.json"),
    ("tbox", "D2 template material example trial:", MODEL_FIXTURE),
    ("abox", "D2 template material example trial:", MODEL_FIXTURE),
    ("shacl", "D2 template material example trial:", MODEL_FIXTURE),
    ("model", "D2 template material example trial:", MODEL_FIXTURE),
)
SCENARIOS = {
    "research-loop": RESEARCH_LOOP_STEPS,
    "cq-only": CQ_ONLY_STEPS,
    "cq-merge": CQ_MERGE_STEPS,
    "cq-catalogue": CATALOGUE_STEPS,
    "model-example": MODEL_EXAMPLE_STEPS,
    "cohort-cq-gates": COHORT_CQ_STEPS,
    "scoped-search": SCOPED_SEARCH_STEPS,
    "starter-proofs": STARTER_STEPS,
    "ner-record": STARTER_STEPS[:1],
    "ontology-record": ONTOLOGY_RECORD_STEPS,
    "ontology-accepted-annotation": ONTOLOGY_RECORD_STEPS,
    "artifact-parts": ARTIFACT_STEPS,
    "verification-assessment": VALIDATION_STEPS,
    "human-gate": HUMAN_GATE_STEPS,
    "template-material-example": TEMPLATE_MATERIAL_STEPS,
}
AUTHOR_QUESTION = "Which petitioner is named in each selected record?"
CQ_REVISION = "Who petitioned in each record?"
EXTRACTION_CORRECTION = "Keep Alice's petition separate in the extraction."


def load_cursor(path: Path) -> tuple[str, int]:
    if not path.exists():
        return "research-loop", 0
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        scenario, step = value["scenario"], value["step"]
        if (
            scenario not in SCENARIOS
            or type(step) is not int
            or not 0 <= step <= len(SCENARIOS[scenario])
        ):
            raise ValueError("Invalid fixture scenario or step")
        return scenario, step
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        raise ValueError(
            "Invalid fixture cursor; stop services and run reset-replies --scenario NAME"
        ) from error


def validate_research_prompt(content: str, index: int, kind: str) -> None:
    if kind == "plan" and "Proposed interpretation and questions:" in content:
        raise ValueError("Expected a plan prompt")
    if index < 2 and CQ_REVISION in content:
        raise ValueError("Revised CQ appeared in the initial attempt")
    if index in (2, 3) and CQ_REVISION not in content:
        raise ValueError("Revised attempt omitted the selected CQ")
    if index == 4 and EXTRACTION_CORRECTION in content:
        raise ValueError("Extraction correction appeared before review")
    if index == 5 and EXTRACTION_CORRECTION not in content:
        raise ValueError("Extraction rerun omitted the saved correction")


def validate_cq_prompt(content: str, index: int) -> None:
    if (
        "Selected CQ decision:" not in content
        or '"question":"' + AUTHOR_QUESTION + '"' not in content
    ):
        raise ValueError("CQ prompt omitted the exact authored decision input")
    if index == 0 and CQ_REVISION in content:
        raise ValueError("Revision appeared before CQ review")
    if index == 1 and (
        CQ_REVISION not in content
        or "Current correction (takes precedence for this new attempt):" not in content
    ):
        raise ValueError("CQ revision omitted the saved correction")


def validate_cohort_cq_prompt(content: str, index: int) -> None:
    """A child sees one exact primary; the provider never invents cohort success."""
    if (
        "Translate the research intent into proposed plain-language competency questions."
        not in content
    ):
        raise ValueError("Cohort prompt omitted the question contract")
    _, separator, after = content.partition("Sources:")
    if not separator:
        raise ValueError("Cohort prompt omitted its exact primary source")
    sources, _ = json.JSONDecoder().raw_decode(after.lstrip())
    expected_id, expected_name = (("99993101", "Alice"), ("99993102", "Bob"))[index]
    if not isinstance(sources, list) or len(sources) != 1:
        raise ValueError("Cohort child must have exactly one primary source")
    source = sources[0]
    if not isinstance(source, dict) or not isinstance(source.get("document"), dict):
        raise ValueError("Cohort source has wrong shape")
    document = source["document"]
    source_text = source.get("text")
    if (
        document.get("document_id") != expected_id
        or document.get("project_id") != "rg"
        or document.get("corpus_id") != "rg"
        or not isinstance(source_text, str)
        or not source_text.startswith(f"{expected_name} petitioned.")
        or document.get("text_sha256") != utf8_sha256(source_text)
        or not re.fullmatch(r"source-[0-9a-f]{32}", str(source.get("source_id", "")))
    ):
        raise ValueError("Cohort child source identity or text changed")


def validate_part_prompt(content: str, kind: str, upstream: tuple[str, ...]) -> None:
    expected = {
        "plan": ("Research intent:", "PlanProposal"),
        "tbox": ("Propose only TBox declarations", "TBoxProposal"),
        "abox": ("Propose only source-grounded ABox assertions", "ABoxProposal"),
        "shacl": ("Propose only owned SHACL shapes", "SHACLProposal"),
        "model": ("Complete the bound ontology proposal", "ModelCompletionProposal"),
    }
    if any(marker not in content for marker in expected[kind]):
        raise ValueError(f"Artifact prompt omitted its {kind} contract")
    if any(f"Bound {port} proposal:" not in content for port in upstream):
        raise ValueError("Artifact prompt omitted its bound upstream output")


def validate_artifact_prompt(content: str, index: int, kind: str) -> None:
    upstream = {
        4: ("plan",),
        5: ("plan", "tbox"),
        6: ("plan", "tbox", "abox"),
        7: ("plan", "tbox", "abox", "shacl"),
    }.get(index, ())
    validate_part_prompt(content, kind, upstream)


def validate_validation_prompt(content: str, index: int, kind: str) -> None:
    if kind == "ai_review":
        required = (
            "Assess the exact bound proposal",
            "AssessmentProposal",
            "Bound abox proposal:",
            "Bound verification proposal:",
        )
        if any(marker not in content for marker in required):
            raise ValueError("Assessment prompt omitted its exact bound contract")
        return
    local_index = (
        index if index < len(VERIFICATION_STEPS) else index - len(VERIFICATION_STEPS)
    )
    upstream = {
        1: ("plan",),
        2: ("plan", "tbox"),
        3: ("plan", "tbox", "abox"),
    }.get(local_index, ())
    validate_part_prompt(content, kind, upstream)


def validate_human_gate_prompt(content: str, index: int, kind: str) -> None:
    upstream = {
        1: ("plan",),
        2: ("plan", "tbox"),
        3: ("plan", "tbox", "abox"),
        4: ("plan", "tbox", "abox", "shacl"),
    }.get(index, ())
    validate_part_prompt(content, kind, upstream)


def validate_template_material_prompt(
    messages: list[dict[str, Any]],
    content: str,
    index: int,
    kind: str,
) -> None:
    if kind == "annotation":
        if (
            "Ada petitioned in the fictional archive." not in content
            or "Person" not in content
            or "Alice petitioned." in content
        ):
            raise ValueError(
                "Annotation fixture omitted the exact fictional Ada source or label"
            )
        return
    upstream = {
        2: ("plan",),
        3: ("plan", "tbox"),
        4: ("plan", "tbox", "abox"),
        5: ("plan", "tbox", "abox", "shacl"),
    }.get(index, ())
    validate_part_prompt(content, kind, upstream)
    if kind not in {"plan", "model"}:
        return
    roles = [item.get("role") for item in messages]
    marker = "Trial shared text component:"
    shared = [
        (position, item["content"])
        for position, item in enumerate(messages)
        if marker in str(item.get("content", ""))
    ]
    if (
        len(shared) != 1
        or roles[shared[0][0]] != "developer"
        or "system" not in roles[: shared[0][0]]
        or "user" not in roles[shared[0][0] + 1 :]
    ):
        raise ValueError("Ordered role messages omitted the shared developer component")
    before, separator, after = shared[0][1].partition("Historical Bea reference:\n")
    if not separator or marker not in before:
        raise ValueError("Shared component omitted the historical material marker")
    material, _ = json.JSONDecoder().raw_decode(after.lstrip())
    document = material.get("document", {}) if isinstance(material, dict) else {}
    segments = material.get("segments", []) if isinstance(material, dict) else []
    bea_text = "Bea recorded a separate fictional petition."
    if (
        document.get("project_id") != "rg"
        or document.get("corpus_id") != "rg"
        or document.get("document_id") != "trial-import-b"
        or document.get("text_sha256") != utf8_sha256(bea_text)
        or material.get("text") != bea_text
        or len(segments) != 1
        or segments[0].get("document") != document
        or segments[0].get("segment_id") != "header"
        or segments[0].get("start") != 0
        or segments[0].get("end") != len(bea_text)
        or not str(document.get("revision", "")).startswith("import-")
    ):
        raise ValueError("Shared component omitted the exact fictional Bea material")
    if kind == "plan" and (
        "--- ANNOTATION EXAMPLE 1 ---" not in content
        or 'Header: "Ada petitioned in the fictional archive."' not in content
        or 'Entities: [Person: "Ada"]' not in content
    ):
        raise ValueError("Plan omitted the accepted Ada annotation example")


def _alice_source_id(prompt: str, kind: str, scenario: str) -> str:
    marker = (
        "Exact source and offsets:"
        if kind == "extract"
        else "Sources:"
        if (
            kind == "cq"
            or (
                scenario
                in {
                    "artifact-parts",
                    "verification-assessment",
                    "human-gate",
                    "template-material-example",
                }
                and kind != "plan"
            )
        )
        else "Exact selected source revisions and segment offsets:"
    )
    before, separator, after = prompt.partition(marker)
    if not separator:
        raise ValueError("Prompt omitted exact source block")
    del before
    sources, _ = json.JSONDecoder().raw_decode(after.lstrip())
    if kind == "extract":
        sources = [sources]
    if not isinstance(sources, list):
        raise ValueError("Source block has wrong shape")
    expected = {"99993101": "Alice petitioned.", "99993102": "Bob petitioned."}
    if len(sources) != (1 if kind == "extract" else 2) or {
        item["document"]["document_id"] for item in sources
    } != ({"99993101"} if kind == "extract" else set(expected)):
        raise ValueError("Unexpected selected fixture records")
    for item in sources:
        document_id = item["document"]["document_id"]
        if (
            item["text"] != expected[document_id]
            or not re.fullmatch(r"source-[0-9a-f]{32}", item["source_id"])
            or item["segments"][0]["segment_id"] != "header"
        ):
            raise ValueError("Fixture source identity or text changed")
    return next(
        str(item["source_id"])
        for item in sources
        if item["document"]["document_id"] == "99993101"
    )


def _bound_proposal(prompt: str, port: str) -> dict[str, Any]:
    _, separator, after = prompt.partition(f"Bound {port} proposal:")
    if not separator:
        raise ValueError(f"Assessment omitted bound {port} proposal")
    value, _ = json.JSONDecoder().raw_decode(after.lstrip())
    if not isinstance(value, dict):
        raise ValueError(f"Bound {port} proposal has wrong shape")
    return dict(value)


def assessment_reply(prompt: str, source_id: str) -> str:
    artifact = _bound_proposal(prompt, "abox")
    expected = ABoxProposal.model_validate_json(
        fixture_reply(
            "verification-assessment",
            "abox",
            MODEL_FIXTURE,
            source_id,
        )
    ).model_dump(mode="json")
    if artifact != expected:
        raise ValueError("Assessment did not bind the exact fixture ABox")
    verification = _bound_proposal(prompt, "verification")
    report = verification.get("contract_report", {})
    if not isinstance(report, dict):
        raise ValueError("Assessment verification report has wrong shape")
    shacl = report.get("shacl", {})
    refs = tuple(verification.get(port) for port in ("tbox", "abox", "shacl"))
    if not isinstance(shacl, dict) or any(not isinstance(ref, dict) for ref in refs):
        raise ValueError("Assessment verification references have wrong shape")
    detail = shacl.get("detail", "")
    violation = "Less than 2 values"
    if (
        verification.get("status") != "failed"
        or shacl.get("status") != "failed"
        or "MinCountConstraintComponent" not in detail
        or violation not in detail
        or tuple(
            ref.get("producer_id") if isinstance(ref, dict) else None for ref in refs
        )
        != ("tbox", "abox", "shacl")
    ):
        raise ValueError("Assessment omitted the exact failing SHACL verification")
    return json.dumps(
        {
            "summary": "The proposed ABox fails the bound SHACL minimum-count check; a historian must review it.",
            "findings": [
                {
                    "severity": "critical",
                    "observation": "The proposed petition has one petitioner, while the selected shape requires two.",
                    "rationale": "The deterministic verifier reports a minimum-count violation for the proposed petition.",
                    "recommendation": "Review the shape requirement and source evidence; do not invent a second petitioner.",
                    "citations": [
                        {
                            "input": "verification",
                            "pointer": "/contract_report/shacl/detail",
                            "quote": violation,
                        },
                        {
                            "input": "artifact",
                            "pointer": "/abox",
                            "quote": "own:petitioner own:alice",
                        },
                    ],
                }
            ],
        },
        ensure_ascii=False,
    )


def fixture_reply(
    scenario: str, kind: str, filename: str, source_id: str, prompt: str = ""
) -> str:
    if scenario == "cohort-cq-gates":
        _, _, after = prompt.partition("Sources:")
        sources, _ = json.JSONDecoder().raw_decode(after.lstrip())
        name = "Alice" if sources[0]["document"]["document_id"] == "99993101" else "Bob"
        return json.dumps(
            {
                "questions": [
                    {
                        "id": "q1",
                        "question": f"Who petitioned in {name}'s record?",
                        "rationale": f"The selected fictional record names {name} as its petitioner.",
                        "scope": "document",
                    }
                ],
                "unresolved": [
                    f"The {name} record does not establish an identity beyond its own text."
                ],
            },
            ensure_ascii=False,
        )
    if scenario == "template-material-example" and kind == "annotation":
        return 'Header:\nEntities: [Person: "Ada"]\nSubentries:\n'
    if kind == "ai_review" and scenario == "verification-assessment":
        return assessment_reply(prompt, source_id)
    reply = (FIXTURES / filename).read_text(encoding="utf-8")
    if (
        scenario
        in {
            "artifact-parts",
            "verification-assessment",
            "human-gate",
            "template-material-example",
        }
        and kind != "plan"
    ):
        fixture = json.loads(reply)
        fields = {
            "tbox": ("summary", "tbox", "tbox_removals_nt"),
            "abox": ("summary", "abox", "evidence"),
            "shacl": ("summary", "shapes", "shape_removals_nt"),
            "model": ("summary", "queries"),
        }[kind]
        proposal = {
            field: (
                fixture.get(field, "")
                if field
                in {
                    "tbox_removals_nt",
                    "shape_removals_nt",
                }
                else fixture[field]
            )
            for field in fields
        }
        if scenario == "verification-assessment" and kind == "shacl":
            original = "sh:minCount 1"
            if proposal["shapes"].count(original) != 1:
                raise ValueError("Fixture shape cardinality changed")
            proposal["shapes"] = proposal["shapes"].replace(original, "sh:minCount 2")
        if kind == "abox":
            for evidence in proposal["evidence"]:
                if evidence["source_id"] != "{alice_source_id}":
                    raise ValueError("Fixture evidence source marker changed")
                evidence["source_id"] = source_id
        return json.dumps(proposal, ensure_ascii=False)
    if kind in {"plan", "cq"}:
        return reply
    fixture = json.loads(reply)
    for evidence in fixture["evidence"]:
        if evidence["source_id"] != "{alice_source_id}":
            raise ValueError("Fixture evidence source marker changed")
        evidence["source_id"] = source_id
    return json.dumps(fixture, ensure_ascii=False)


def scripted_reply(
    scenario: str, index: int, step: tuple[str, str, str], request: dict[str, Any]
) -> tuple[dict[str, Any], str]:
    """Validate one scripted request and return its native completion message."""
    if scenario == "scoped-search":
        return scoped_search_reply(request, index)
    if scenario == "cq-merge":
        return cq_merge_reply(request, index, FIXTURES)
    if scenario == "cq-catalogue":
        return catalogue_reply(request, index, FIXTURES)
    if scenario == "model-example":
        return model_example_reply(request, index, FIXTURES)
    if scenario in {"ontology-record", "ontology-accepted-annotation"}:
        return ontology_record_reply(
            request,
            index,
            FIXTURES,
            require_saved_annotation=scenario == "ontology-accepted-annotation",
        )
    if scenario in {"starter-proofs", "ner-record"}:
        return starter_reply(request, index, FIXTURES)
    kind, marker, filename = step
    messages = request["messages"]
    content = "\n".join(str(item["content"]) for item in messages)
    if marker not in content or (
        kind != "annotation"
        and scenario != "cohort-cq-gates"
        and "Alice petitioned" not in content
    ):
        raise ValueError(f"Unexpected prompt for fixture step {index + 1}")
    if scenario == "artifact-parts":
        validate_artifact_prompt(content, index, kind)
    elif scenario == "verification-assessment":
        validate_validation_prompt(content, index, kind)
    elif scenario == "human-gate":
        validate_human_gate_prompt(content, index, kind)
    elif scenario == "template-material-example":
        validate_template_material_prompt(messages, content, index, kind)
    elif scenario == "cq-only":
        validate_cq_prompt(content, index)
    elif scenario == "cohort-cq-gates":
        validate_cohort_cq_prompt(content, index)
    else:
        validate_research_prompt(content, index, kind)
    if kind == "extract" and "Bob petitioned" in content:
        raise ValueError("Extraction must use the selected Alice record only")
    source_id = (
        ""
        if kind == "annotation" or scenario == "cohort-cq-gates"
        else _alice_source_id(content, kind, scenario)
    )
    reply = fixture_reply(scenario, kind, filename, source_id, content)
    return {"role": "assistant", "content": reply}, "stop"


class FixtureServer(ThreadingHTTPServer):
    def __init__(self, address: tuple[str, int], key: str, state_file: Path):
        super().__init__(address, FixtureHandler)
        self.key = key
        self.state_file = state_file
        self.scenario, self.step = load_cursor(state_file)
        self.steps = SCENARIOS[self.scenario]
        self.step_lock = Lock()

    def advance(self) -> None:
        next_step = self.step + 1
        temporary = self.state_file.with_suffix(".tmp")
        temporary.write_text(
            json.dumps({"scenario": self.scenario, "step": next_step}), encoding="utf-8"
        )
        temporary.replace(self.state_file)
        self.step = next_step


class FixtureHandler(BaseHTTPRequestHandler):
    server: FixtureServer

    def log_message(self, format: str, *args: object) -> None:
        # Do not log prompts, authorization headers, or reply bodies.
        return

    def _json(self, status: int, value: object) -> None:
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self) -> bool:
        supplied = self.headers.get("Authorization", "")
        return hmac.compare_digest(supplied, "Bearer " + self.server.key)

    def do_GET(self) -> None:
        if self.path == "/health":
            self._json(
                200,
                {
                    "status": "ready",
                    "scenario": self.server.scenario,
                    "remaining_steps": len(self.server.steps) - self.server.step,
                },
            )
        elif self.path == "/v1/models" and self._authorized():
            self._json(
                200, {"object": "list", "data": [{"id": MODEL, "object": "model"}]}
            )
        else:
            self._json(404, {"error": {"message": "Unknown fixture route"}})

    def do_POST(self) -> None:
        if self.path != "/v1/chat/completions" or not self._authorized():
            self._json(404, {"error": {"message": "Unknown fixture route"}})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 1_000_000:
                raise ValueError("Request size outside fixture limit")
            request = json.loads(self.rfile.read(length))
            messages = request["messages"]
            if request["model"] != MODEL or not isinstance(messages, list):
                raise ValueError("Unexpected model or message shape")
            with self.server.step_lock:
                index = self.server.step
                if index >= len(self.server.steps):
                    raise ValueError("Fixture replies exhausted")
                step = self.server.steps[index]
                kind = step[0]
                response_message, finish_reason = scripted_reply(
                    self.server.scenario,
                    index,
                    step,
                    request,
                )
                self.server.advance()
        except (
            KeyError,
            TypeError,
            ValueError,
            OSError,
            json.JSONDecodeError,
        ) as error:
            self._json(409, {"error": {"message": str(error)}})
            return
        print(
            f"Fixture {self.server.scenario} reply {index + 1}/{len(self.server.steps)}: {kind}",
            flush=True,
        )
        self._json(
            200,
            {
                "id": f"research-trial-{index + 1}",
                "object": "chat.completion",
                "model": MODEL,
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": finish_reason,
                        "message": response_message,
                    }
                ],
                "usage": {
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                },
            },
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--key-file", type=Path, required=True)
    parser.add_argument("--state-file", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8023)
    args = parser.parse_args()
    key = args.key_file.read_text(encoding="utf-8").strip()
    if len(key) < 24:
        raise ValueError("Fixture key is missing or too short")
    with FixtureServer(("127.0.0.1", args.port), key, args.state_file) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
