"""Process authoring for the web forms (authoring-ui AU-3, AU-9): validate a definition
draft, read the step catalogue, and read a tool written by hand as its file (IM-WORKFLOW-LISTS
"A tool is a script one can read and edit as code", audit E3). All are thin: validation is
the function the MCP tool `validate_definition` calls, with module B's plans of a Workflow
draft beside it (WD-1+3 D-6), the catalogue is module C's, through module B's port, and a
tool file is read by the stored format's own parser.
None writes anything. Each needs `read_project` in the project.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated, Final

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field

from dmw.accounts import Action
from dmw.api.mcp.tools.process_discovery import FindProcessItemsOutput, ProcessSearchHit
from dmw.api.mcp.tools.registry import MCP_TOOLS
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.routes.content.dependencies import CONTENT_READ_RESPONSES, Caller, RequestLanguage
from dmw.api.routes.process_authoring.bodies import (
    DefinitionValidationBody,
    DefinitionValidationResultBody,
    DmwToolWords,
    StarterToolFileBody,
    StepCatalogueBody,
    ToolFileReadingBody,
    ToolFileTextBody,
)
from dmw.api.routes.process_authoring.vocabulary_bodies import CapabilityVocabularyBody
from dmw.api.search_snippets import SearchSnippetBody
from dmw.content.public.project import ProjectItemKind
from dmw.content.public.tool_files import read_tool_file_text, starter_tool_file
from dmw.kernel.ids import ItemId, ProjectId

VALIDATION_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **CONTENT_READ_RESPONSES,
    422: problem_response_documentation(
        "`request_validation_failed`. Problems with the definition itself are the "
        "response's `problems`, not an error."
    ),
}

process_authoring_router = APIRouter(tags=["process authoring"])


@process_authoring_router.get(
    "/projects/{project_id}/content/process-items/search",
    summary="Find reusable process items by name, description and structured interface",
    responses=CONTENT_READ_RESPONSES,
)
async def find_process_items(
    project_id: str,
    caller: Caller,
    query: Annotated[str, Query(min_length=1, max_length=2000)],
    kinds: Annotated[list[ProjectItemKind] | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
) -> FindProcessItemsOutput:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    version = await caller.content.project_content.latest_version(project)
    hits = await caller.content.process_discovery.find(version, query, kinds=kinds, limit=limit)
    return FindProcessItemsOutput(
        content_version=str(version),
        items=[ProcessSearchHit.of(hit) for hit in hits],
    )


class LibrarySearchHitBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: ProjectItemKind
    reference: str
    name: str
    description: str
    schema_name: str | None = Field(
        serialization_alias="schema", description="An artifact's content type, such as `markdown`."
    )
    snippet: SearchSnippetBody | None = Field(description="The body around its first match.")
    score: float


class LibrarySearchBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    content_version: str
    items: list[LibrarySearchHitBody]


class LibrarySearchQuery(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    query: str = Field(
        default="",
        description="DMW's search syntax, as the corpus search's; blank lists the items of the "
        "kinds and content types named, by name.",
    )
    kinds: list[ProjectItemKind] | None = None
    schemas: list[str] | None = Field(default=None, description="Artifact content types.")
    limit: int = Field(default=20, ge=1, le=100)


@process_authoring_router.get(
    "/projects/{project_id}/content/library/search",
    summary="Search the library's items in DMW's search syntax, by kind and content type",
    responses=CONTENT_READ_RESPONSES,
)
async def search_library(
    project_id: str, search: Annotated[LibrarySearchQuery, Query()], caller: Caller
) -> LibrarySearchBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    version = await caller.content.project_content.latest_version(project)
    found = await caller.content.process_discovery.search(
        version, search.query, kinds=search.kinds, schemas=search.schemas, limit=search.limit
    )
    return LibrarySearchBody(
        content_version=str(version),
        items=[
            LibrarySearchHitBody(
                kind=hit.item.kind,
                reference=str(hit.item.reference),
                name=hit.item.name,
                description=hit.item.description,
                schema_name=(
                    schema if isinstance(schema := hit.item.details.get("schema"), str) else None
                ),
                snippet=None if hit.snippet is None else SearchSnippetBody.of(hit.snippet),
                score=hit.score,
            )
            for hit in found
        ],
    )


@process_authoring_router.post(
    "/projects/{project_id}/content/definitions/validate",
    summary="Check a process item draft as saving it on top of main would, and on request as "
    "the review's shapes would, without saving",
    responses=VALIDATION_RESPONSES,
)
async def validate_definition(
    project_id: str, body: DefinitionValidationBody, caller: Caller, language: RequestLanguage
) -> DefinitionValidationResultBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    item_id = ItemId.parse(body.item_id) if body.item_id is not None else ItemId.generate()
    items = caller.content.process_items
    # Validation and plans read one version of main, so a merge between them can't split them
    # (WD-1+3 D-6); a project with no content yet has none, and its draft gets no plans.
    version = (
        await caller.model_version(project, None)
        if await caller.content.project_content.find_project_content(project) is not None
        else None
    )
    problems = await items.validate_definition(
        project, item_id, body.content, at_commit=None if version is None else version.commit
    )
    shapes = (
        await items.draft_shape_violations(project, item_id, body.content)
        if body.check_shapes and not problems
        else None
    )
    # Planned with problems too: an editor shows what is still open (WD-1+3 S4-G1).
    draft = (
        await caller.content.process_contracts.draft_workflow(version, item_id, body.content)
        if version is not None
        else None
    )
    return DefinitionValidationResultBody.of(problems, shapes, draft, language)


@process_authoring_router.get(
    "/projects/{project_id}/content/tool-files/starter",
    summary="The file a new tool written by hand starts from",
    responses=CONTENT_READ_RESPONSES,
)
async def read_starter_tool_file(
    project_id: str,
    caller: Caller,
    item_id: Annotated[str, Query(min_length=36, max_length=36)],
) -> StarterToolFileBody:
    await caller.require(Action.READ_PROJECT, ProjectId.parse(project_id))
    return StarterToolFileBody(text=starter_tool_file(ItemId.parse(item_id)))


@process_authoring_router.post(
    "/projects/{project_id}/content/tool-files/read",
    summary="Read a tool file's text into the tool it holds, or say why it holds none",
    responses=VALIDATION_RESPONSES,
)
async def read_tool_file(
    project_id: str, body: ToolFileTextBody, caller: Caller
) -> ToolFileReadingBody:
    """The web's code editor saves the tool it holds through the same change set path as
    every other form; the file's problems are an answer, not an error."""
    await caller.require(Action.READ_PROJECT, ProjectId.parse(project_id))
    reading = read_tool_file_text(body.text)
    return ToolFileReadingBody(content=reading.content, problems=list(reading.problems))


@process_authoring_router.get(
    "/projects/{project_id}/content/step-catalogue",
    summary="What steps may name: selectors, value kinds, compaction methods, DMW tools and "
    "built-in tools",
    responses=CONTENT_READ_RESPONSES,
)
async def read_step_catalogue(
    project_id: str, caller: Caller, language: RequestLanguage
) -> StepCatalogueBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.READ_PROJECT, project)
    words = {
        name: DmwToolWords(title=tool.title.shown(language), description=tool.description)
        for name, tool in MCP_TOOLS.items()
    }
    return StepCatalogueBody.of(caller.content.process_items.step_catalogue(), words)


@process_authoring_router.get(
    "/projects/{project_id}/content/capability-vocabulary",
    summary="The capability keys steps may require and capability overrides may assert",
    responses=CONTENT_READ_RESPONSES,
)
async def read_capability_vocabulary(project_id: str, caller: Caller) -> CapabilityVocabularyBody:
    """The installation's configured vocabulary (capabilities.md CAP-5)."""
    await caller.require(Action.READ_PROJECT, ProjectId.parse(project_id))
    return CapabilityVocabularyBody.of(caller.content.capability_vocabulary)
