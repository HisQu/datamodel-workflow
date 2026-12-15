"""Tools to read on their pages, for `just sandbox walk` (19 Nov, IM-WORKFLOW-LISTS: "A tool is
a script one can read and edit as code").

    python -m tests.e2e.tool_page_world --sandbox-stage

Stages, against the started app: Ada Curator as the first administrator and the only member of
a fictional project, which pins the DMW library as every new project does. She adds a fictional
JavaScript tool and a tool step that runs it, and merges them as the project's only curator.
Pages: `library-tool`, the DMW library's `convert_text_documents` (Python, with its pinned
packages), and `project-tool`, the fictional tool, which its step uses. Fictional texts only.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import compact_json_text
from tests.content.process.item_checks.support import step, tool_step
from tests.e2e.sandbox_cast import ADA
from tests.e2e.sandbox_seed import Seed, first_administrator, signed_in, staged_over_api
from tests.support import at
from tests.threads.process_support import expand_tool

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.seeding import DmwApiClient

LIBRARY_TOOL: Final = "convert_text_documents"
PROJECT_NAME: Final = "Fictional letters"
STEP_DESCRIPTION: Final = "Expand the abbreviations of a fictional register."
"""Every process item has one (shape PS-1); the merge refuses a step without."""


def _library_tool(api: DmwApiClient, project_id: str) -> str:
    """The version of the DMW library's tool that the new project pins."""
    found = api.json(
        "GET",
        f"/projects/{project_id}/content/library/search",
        query={"kinds": "tool", "limit": "100"},
    )
    items = at(found, "items")
    assert isinstance(items, list), found
    (reference,) = (at(item, "reference") for item in items if at(item, "name") == LIBRARY_TOOL)
    assert isinstance(reference, str)
    return reference


def _project_tool(api: DmwApiClient, project_id: str) -> str:
    """The fictional tool and a step that runs it, merged by the project's only curator."""
    proposed = api.propose_change_set(
        project_id,
        "Add the fictional abbreviation tool",
        [{"operation": "create", "content": expand_tool().model_dump(mode="json")}],
    )
    (tool,) = (item.new for item in proposed.items if item.kind == "tool")
    assert tool is not None
    run_it: JsonValue = {
        "operation": "create",
        "content": step(tool_step(tool=tool, description=STEP_DESCRIPTION)).model_dump(mode="json"),
    }
    head = api.commit_item_edits(proposed.change_set.change_set_id, proposed.head, [run_it])
    api.merge(head.change_set.change_set_id, head.head, "The fictional tool and its step.")
    return tool


def _stage(api: DmwApiClient, setup_token: str) -> Seed:
    ada = first_administrator(api, ADA, setup_token)
    admin = signed_in(api, ada)
    admin.wait_for_dmw_library()
    created = admin.json("POST", "/projects", json_body={"name": PROJECT_NAME})
    project_id = at(created, "id")
    assert isinstance(project_id, str), created
    pages = {
        "library-tool": f"/items/{_library_tool(admin, project_id)}",
        "project-tool": f"/items/{_project_tool(admin, project_id)}",
    }
    print(compact_json_text(pages))  # noqa: T201 - the stage's log names the pages
    return Seed({"administrator": ada}, pages)


if __name__ == "__main__":
    sys.exit(staged_over_api(_stage))
