"""The seeded extraction's agent with the fake connector and no LLM (spec row E2 of
v1-workflow-as-processes.md, W-13): it states the entry's facts as instance data with the seeded
data model's terms, through `submit_instance_data` alone. Its test runs it
(`test_seeded_workflows.py`), and so does the sandbox world (`acceptance_world.py`), so a walk
does the people's part. Fictional seed, people and texts only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from tests.api.draft_support import draft_text, draft_tool
from tests.api.routes.data.test_instance_data_routes import _problems, _statement
from tests.api.routes.threads.test_threads_routes import _rpc
from tests.api.threads_setup import accept_turn
from tests.e2e.acceptance_demo import finish_agent, submit_draft
from tests.seed.seed_files import PETITIONS
from tests.support import at, each

if TYPE_CHECKING:
    from pydantic import JsonValue
    from starlette.testclient import WebSocketTestSession

    from tests.e2e.acceptance_demo import Demo

EXTRACTION_WORKFLOW: Final = "01a153bc-62c0-7702-84d4-97cc0e417c72"
PREFIXES: Final = (
    f"@prefix pet: <{PETITIONS}> .\n"
    "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
)
EXTRACTED: Final = (
    ("head", "Ortwin Fabelmann", 'entity:ortwin a pet:Person ; rdfs:label "Ortwin Fabelmann" .'),
    (
        "petition.1",
        "par. eccl. s. Petri",
        "entity:petri a pet:Benefice ; pet:inDiocese entity:nirg .",
    ),
    ("petition.1", "Nirg. dioc.", "entity:nirg a pet:Diocese ."),
)
"""What the fake extraction agent states about the entry with the seeded data model's terms:
each statement's segment, the quote that says it, and its Turtle."""


def extract_instance_data(
    demo: Demo,
    connector: WebSocketTestSession,
    start: dict[str, JsonValue],
    *,
    extracted: tuple[tuple[str, str, str], ...] = EXTRACTED,
    interpretive: frozenset[int] = frozenset(),
) -> set[str]:
    """The extraction agent tries to declare a term of its own, which is refused, then states
    the entry's facts (`EXTRACTED`) and finishes; the tools its turn was offered. The statements
    at `interpretive` claim more than their passage states (R6): recorded, refused at acceptance."""
    assert at(start, "step_key") == "extract"
    accept_turn(connector, start)
    listed = _rpc(demo.world, demo.token(start), "tools/list")
    tools = {str(at(tool, "name")) for tool in each(listed, "result", "tools")}
    new_term: list[JsonValue] = [_statement("pet:Cleric a owl:Class .", "head", "cler.")]
    refused = draft_tool(
        demo.world,
        connector,
        demo.token(start),
        "submit_instance_data",
        draft_text(new_term, PREFIXES),
    )
    assert "never data model terms" in _problems(refused)
    statements: list[JsonValue] = [
        {
            **_statement(turtle, path, quote),
            **({"claim": "interpretive"} if index in interpretive else {}),
        }
        for index, (path, quote, turtle) in enumerate(extracted)
    ]
    submit_draft(demo, connector, start, draft_text(statements, PREFIXES))
    finish_agent(connector, start, "Stated Ortwin, his benefice and its diocese.")
    return tools
