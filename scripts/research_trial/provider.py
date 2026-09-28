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
from threading import Lock


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "scripts" / "testdata" / "research_trial"
MODEL = "meta-llama-3.1-8b-instruct"
RESEARCH_LOOP_STEPS = (
    ("plan", "Research intent:", "plan_initial.json"),
    ("model", "Proposed interpretation and questions:", "model_initial.json"),
    ("plan", "Research intent:", "plan_revised.json"),
    ("model", "Proposed interpretation and questions:", "model_revised.json"),
    ("extract", "Extract only source-supported instance assertions", "extraction.json"),
    ("extract", "Keep Alice's petition separate in the extraction.", "extraction_corrected.json"),
)
CQ_ONLY_STEPS = (
    ("cq", "Translate the research intent into proposed plain-language competency questions.", "cq_initial.json"),
    ("cq", "Translate the research intent into proposed plain-language competency questions.", "cq_revised.json"),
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
SCENARIOS = {
    "research-loop": RESEARCH_LOOP_STEPS,
    "cq-only": CQ_ONLY_STEPS,
    "artifact-parts": ARTIFACT_STEPS,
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
        if (scenario not in SCENARIOS or type(step) is not int
                or not 0 <= step <= len(SCENARIOS[scenario])):
            raise ValueError("Invalid fixture scenario or step")
        return scenario, step
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        raise ValueError("Invalid fixture cursor; stop services and run reset-replies --scenario NAME") from error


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
    if ("Selected CQ decision:" not in content
            or '"question":"' + AUTHOR_QUESTION + '"' not in content):
        raise ValueError("CQ prompt omitted the exact authored decision input")
    if index == 0 and CQ_REVISION in content:
        raise ValueError("Revision appeared before CQ review")
    if index == 1 and (CQ_REVISION not in content or
            "Current correction (takes precedence for this new attempt):" not in content):
        raise ValueError("CQ revision omitted the saved correction")


def validate_artifact_prompt(content: str, index: int, kind: str) -> None:
    expected = {
        "plan": ("Research intent:", "PlanProposal"),
        "tbox": ("Propose only TBox declarations", "TBoxProposal"),
        "abox": ("Propose only source-grounded ABox assertions", "ABoxProposal"),
        "shacl": ("Propose only owned SHACL shapes", "SHACLProposal"),
        "model": ("Complete the bound ontology proposal", "ModelCompletionProposal"),
    }
    if any(marker not in content for marker in expected[kind]):
        raise ValueError(f"Artifact step {index + 1} omitted its {kind} contract")
    if index >= 4:
        upstream = {
            4: ("plan",), 5: ("plan", "tbox"),
            6: ("plan", "tbox", "abox"),
            7: ("plan", "tbox", "abox", "shacl"),
        }[index]
        if any(f"Bound {port} proposal:" not in content for port in upstream):
            raise ValueError(f"Artifact step {index + 1} omitted its bound upstream output")


def _alice_source_id(prompt: str, kind: str, scenario: str) -> str:
    marker = (
        "Exact source and offsets:" if kind == "extract"
        else "Sources:" if (kind == "cq" or scenario == "artifact-parts" and kind != "plan")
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
    if (len(sources) != (1 if kind == "extract" else 2)
            or {item["document"]["document_id"] for item in sources}
            != ({"99993101"} if kind == "extract" else set(expected))):
        raise ValueError("Unexpected selected fixture records")
    for item in sources:
        document_id = item["document"]["document_id"]
        if (item["text"] != expected[document_id]
                or not re.fullmatch(r"source-[0-9a-f]{32}", item["source_id"])
                or item["segments"][0]["segment_id"] != "header"):
            raise ValueError("Fixture source identity or text changed")
    return next(item["source_id"] for item in sources
                if item["document"]["document_id"] == "99993101")


def fixture_reply(scenario: str, kind: str, filename: str, source_id: str) -> str:
    reply = (FIXTURES / filename).read_text(encoding="utf-8")
    if scenario == "artifact-parts" and kind != "plan":
        fixture = json.loads(reply)
        fields = {
            "tbox": ("summary", "tbox", "tbox_removals_nt"),
            "abox": ("summary", "abox", "evidence"),
            "shacl": ("summary", "shapes", "shape_removals_nt"),
            "model": ("summary", "queries"),
        }[kind]
        proposal = {field: (fixture.get(field, "") if field in {
            "tbox_removals_nt", "shape_removals_nt",
        } else fixture[field]) for field in fields}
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
        temporary.write_text(json.dumps({"scenario": self.scenario, "step": next_step}), encoding="utf-8")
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
            self._json(200, {"status": "ready", "scenario": self.server.scenario,
                             "remaining_steps": len(self.server.steps) - self.server.step})
        elif self.path == "/v1/models" and self._authorized():
            self._json(200, {"object": "list", "data": [{"id": MODEL, "object": "model"}]})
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
            content = "\n".join(str(item["content"]) for item in messages)
            with self.server.step_lock:
                index = self.server.step
                if index >= len(self.server.steps):
                    raise ValueError("Fixture replies exhausted")
                kind, marker, filename = self.server.steps[index]
                if marker not in content or "Alice petitioned" not in content:
                    raise ValueError(f"Unexpected prompt for fixture step {index + 1}")
                if self.server.scenario == "artifact-parts":
                    validate_artifact_prompt(content, index, kind)
                elif self.server.scenario == "cq-only":
                    validate_cq_prompt(content, index)
                else:
                    validate_research_prompt(content, index, kind)
                if kind == "extract" and "Bob petitioned" in content:
                    raise ValueError("Extraction must use the selected Alice record only")
                source_id = _alice_source_id(content, kind, self.server.scenario)
                reply = fixture_reply(self.server.scenario, kind, filename, source_id)
                self.server.advance()
        except (KeyError, TypeError, ValueError, OSError, json.JSONDecodeError) as error:
            self._json(409, {"error": {"message": str(error)}})
            return
        print(f"Fixture {self.server.scenario} reply {index + 1}/{len(self.server.steps)}: {kind}", flush=True)
        self._json(200, {
            "id": f"research-trial-{index + 1}", "object": "chat.completion",
            "model": MODEL,
            "choices": [{"index": 0, "finish_reason": "stop", "message": {
                "role": "assistant", "content": reply,
            }}],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        })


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
