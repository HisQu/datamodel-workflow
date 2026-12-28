"""Skills and process items over MCP (processes.md P-10, P-12).

- `list_skills`, `read_skill`, `read_skill_file`: the skills the turn's step offers or
  requests, and nothing else (`tool_not_allowed`); a skill is read as its rendered Agent
  Skills folder, its artifacts resolved at the Thread's model version.
- `list_process_items`: process definitions; `read_process_item`: those definitions,
  shapes and few-shot examples, so an authoring step can read what it edits.
- `validate_definition`: every check a commit would run, without committing, so the agent
  fixes problems in the same turn before `propose_change_set`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, ClassVar, Final, override

from pydantic import Field, JsonValue

from dmw.accounts import Action
from dmw.api.mcp.tool_framework import CallLine, McpToolSchema, ToolResult, ToolTitle, TypedTool
from dmw.api.mcp.tools.item_names import item_name
from dmw.content.public.process import FloatingItemSelector, PinnedItemSelector, SkillUseMode
from dmw.content.public.project import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from dmw.api.mcp.tool_framework import ToolContext
    from dmw.content.public.process import RenderedSkill
    from dmw.threads import TurnSkill

SKILL_FILE: Final = "SKILL.md"
PROCESS_KINDS: Final = tuple(kind for kind in ProjectItemKind if kind.is_process_definition)

SkillName = Annotated[str, Field(min_length=1, max_length=64)]


def _content_version(context: ToolContext) -> CollectionVersionRef:
    return CollectionVersionRef.parse(context.loaded.view.bindings.content_version)


def _turn_skill(context: ToolContext, name: str) -> TurnSkill:
    """The turn's skill of this name; `tool_not_allowed` for any other (P-10)."""
    skill = next((skill for skill in context.active.request.skills if skill.name == name), None)
    if skill is None:
        raise DmwError(
            ErrorCode.TOOL_NOT_ALLOWED,
            "This turn's step offers no skill of this name; list_skills names those it does.",
            details={"skill": name},
        )
    return skill


async def _rendered(context: ToolContext, skill: TurnSkill) -> RenderedSkill:
    return await context.content.process_items.render_skill(
        VersionRef.parse(skill.skill), _content_version(context), use=SkillUseMode(skill.use)
    )


class ListSkillsInput(McpToolSchema):
    pass


class SkillSummary(McpToolSchema):
    name: str
    description: str
    use: str
    """`requested`: the step asks you to use it; `offered`: you decide."""
    skill: str


class ListSkillsOutput(McpToolSchema):
    skills: list[SkillSummary]


class ListSkills(TypedTool[ListSkillsInput]):
    name: ClassVar[str] = "list_skills"
    title: ClassVar[ToolTitle] = ToolTitle("List the skills", "Skills auflisten")
    description: ClassVar[str] = "List the skills this step offers you, each with one sentence."
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Listed available skills → {skills:skill|skills}",
        de="Verfügbare Skills aufgelistet → {skills:Skill|Skills}",
    )

    @property
    @override
    def input_model(self) -> type[ListSkillsInput]:
        return ListSkillsInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ListSkillsOutput

    @override
    async def run(self, context: ToolContext, arguments: ListSkillsInput) -> ToolResult:
        skills = context.active.request.skills
        return ToolResult(
            output=ListSkillsOutput(
                skills=[
                    SkillSummary(
                        name=skill.name,
                        description=skill.description,
                        use=skill.use,
                        skill=skill.skill,
                    )
                    for skill in skills
                ]
            ),
            recorded_arguments={},
            result_summary={"skills": len(skills)},
            references_read=tuple(skill.skill for skill in skills),
        )


class ReadSkillInput(McpToolSchema):
    name: SkillName


class ReadSkillOutput(McpToolSchema):
    name: str
    skill: str
    digest: str
    """The rendered folder's digest (`skill_rendering@1`)."""
    skill_md: str
    """The rendered `SKILL.md`: frontmatter, instructions and bundled tools."""
    files: list[str]
    """The other files of the folder; read one with read_skill_file."""


class ReadSkill(TypedTool[ReadSkillInput]):
    name: ClassVar[str] = "read_skill"
    title: ClassVar[ToolTitle] = ToolTitle("Read a skill", "Skill lesen")
    description: ClassVar[str] = "Read one of this step's skills: its SKILL.md and file list."
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en='Read skill "{name}" → {files:file|files}',
        de="Skill „{name}“ gelesen → {files:Datei|Dateien}",
    )

    @property
    @override
    def input_model(self) -> type[ReadSkillInput]:
        return ReadSkillInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ReadSkillOutput

    @override
    async def run(self, context: ToolContext, arguments: ReadSkillInput) -> ToolResult:
        skill = _turn_skill(context, arguments.name)
        rendered = await _rendered(context, skill)
        return ToolResult(
            output=ReadSkillOutput(
                name=rendered.name,
                skill=skill.skill,
                digest=rendered.digest,
                skill_md=rendered.files[SKILL_FILE].decode(),
                files=[path for path in rendered.files if path != SKILL_FILE],
            ),
            recorded_arguments={"name": arguments.name},
            result_summary={"digest": rendered.digest, "files": len(rendered.files)},
            references_read=(skill.skill, str(_content_version(context))),
        )


class ReadSkillFileInput(McpToolSchema):
    name: SkillName
    path: Annotated[str, Field(min_length=1, max_length=500)]


class ReadSkillFileOutput(McpToolSchema):
    name: str
    path: str
    text: str


class ReadSkillFile(TypedTool[ReadSkillFileInput]):
    name: ClassVar[str] = "read_skill_file"
    title: ClassVar[ToolTitle] = ToolTitle("Read a skill's file", "Datei eines Skills lesen")
    description: ClassVar[str] = "Read one file a skill bundles, by its path in the skill."
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en='Read "{path}" in skill "{name}" → {characters:character|characters}',
        de="„{path}“ im Skill „{name}“ gelesen → {characters} Zeichen",
    )

    @property
    @override
    def input_model(self) -> type[ReadSkillFileInput]:
        return ReadSkillFileInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ReadSkillFileOutput

    @override
    async def run(self, context: ToolContext, arguments: ReadSkillFileInput) -> ToolResult:
        skill = _turn_skill(context, arguments.name)
        rendered = await _rendered(context, skill)
        content = rendered.files.get(arguments.path)
        if content is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "The skill has no file at this path.",
                details={"resource_kind": "skill_file", "path": arguments.path},
            )
        return ToolResult(
            output=ReadSkillFileOutput(
                name=rendered.name, path=arguments.path, text=content.decode()
            ),
            recorded_arguments={"name": arguments.name, "path": arguments.path},
            result_summary={"characters": len(content)},
            references_read=(skill.skill, str(_content_version(context))),
        )


class ListProcessItemsInput(McpToolSchema):
    kinds: list[ProjectItemKind] | None = None
    """Process kinds to list; all of them when omitted."""
    text: Annotated[str, Field(max_length=200)] | None = None
    """Only items whose name contains this text, ignoring case."""


class ProcessItemSummary(McpToolSchema):
    kind: str
    item_id: str
    name: str
    reference: str
    version: str
    """The blob ID alone, as an edit of this version names it in `based_on`."""


class ListProcessItemsOutput(McpToolSchema):
    content_version: str
    items: list[ProcessItemSummary]


class ListProcessItems(TypedTool[ListProcessItemsInput]):
    name: ClassVar[str] = "list_process_items"
    title: ClassVar[ToolTitle] = ToolTitle("List process items", "Prozesselemente auflisten")
    description: ClassVar[str] = (
        "List the prompts, label lists, steps, Workflows, tools, skills and artifacts of the "
        "Thread's model version. Use find_process_items first to find reusable items by "
        "purpose and interface, then item_usages before changing them."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Listed process items → {items:item|items}",
        de="Prozesselemente aufgelistet → {items:Element|Elemente}",
    )

    @property
    @override
    def input_model(self) -> type[ListProcessItemsInput]:
        return ListProcessItemsInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ListProcessItemsOutput

    @override
    async def run(self, context: ToolContext, arguments: ListProcessItemsInput) -> ToolResult:
        version = _content_version(context)
        kinds = frozenset(arguments.kinds or PROCESS_KINDS) & frozenset(PROCESS_KINDS)
        needle = (arguments.text or "").casefold()
        items = [
            ProcessItemSummary(
                kind=entry.kind.value,
                item_id=str(entry.item_id),
                name=entry.name,
                reference=str(entry.reference),
                version=str(entry.reference.version),
            )
            async for entry in context.content.project_content.iter_items(version)
            if entry.kind in kinds and needle in entry.name.casefold()
        ]
        return ToolResult(
            output=ListProcessItemsOutput(content_version=str(version), items=items),
            recorded_arguments={
                "kinds": [kind.value for kind in sorted(kinds)],
                "text": arguments.text,
            },
            result_summary={"items": len(items)},
            references_read=(str(version),),
        )


class ReadProcessItemInput(McpToolSchema):
    item: Annotated[str, Field(min_length=36, max_length=200)]
    """An item ID (as of the Thread's model version) or an exact `<item id>@<blob id>`."""


class ReadProcessItemOutput(McpToolSchema):
    reference: str
    version: str
    """The blob ID alone, as an edit of this version names it in `based_on`."""
    kind: str
    content: JsonValue
    """The item's content as `propose_change_set` takes it."""


class ReadProcessItem(TypedTool[ReadProcessItemInput]):
    name: ClassVar[str] = "read_process_item"
    title: ClassVar[ToolTitle] = ToolTitle("Read a process item", "Prozesselement lesen")
    description: ClassVar[str] = (
        "Read one process definition, shapes item or few-shot example. "
        "Read ontology and competency questions with their own tools."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Read process item {name} → {kind}",
        de="Prozesselement {name} gelesen → {kind}",
    )

    @property
    @override
    def input_model(self) -> type[ReadProcessItemInput]:
        return ReadProcessItemInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ReadProcessItemOutput

    @override
    async def run(self, context: ToolContext, arguments: ReadProcessItemInput) -> ToolResult:
        version = _content_version(context)
        selector = (
            PinnedItemSelector(version=arguments.item)
            if "@" in arguments.item
            else FloatingItemSelector(item=arguments.item)
        )
        if isinstance(selector, PinnedItemSelector):
            await context.content.collection_versions.require_in_project(
                context.loaded.thread.project_id, selector.reference
            )
        item = await context.content.process_items.item_value(version, selector)
        if item.kind in {ProjectItemKind.ONTOLOGY_MODULE, ProjectItemKind.COMPETENCY_QUESTION}:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "This is no process item; read ontology and questions with their tools.",
                details={"resource_kind": "process_item", "item_kind": item.kind.value},
            )
        reference = str(item.ref)
        return ToolResult(
            output=ReadProcessItemOutput(
                reference=reference,
                version=str(VersionRef.parse(reference).version),
                kind=item.kind.value,
                content=item.content,
            ),
            recorded_arguments={"item": arguments.item},
            result_summary={
                "kind": item.kind.value,
                "reference": reference,
                "name": item_name(item.content),
            },
            references_read=(reference,),
        )


class ValidateDefinitionInput(McpToolSchema):
    content: JsonValue
    """The item content, as `propose_change_set` would take it."""
    item_id: Annotated[str, Field(min_length=36, max_length=36)] | None = None
    """The item it would replace; omit for a new item."""


class DefinitionProblemBody(McpToolSchema):
    path: str
    message: str


class ValidateDefinitionOutput(McpToolSchema):
    valid: bool
    problems: list[DefinitionProblemBody]


class ValidateDefinition(TypedTool[ValidateDefinitionInput]):
    name: ClassVar[str] = "validate_definition"
    title: ClassVar[ToolTitle] = ToolTitle("Check a process definition", "Prozessdefinition prüfen")
    description: ClassVar[str] = (
        "Check a process item before proposing it: its format and every rule across items, "
        "at the Thread's bound content version."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Checked a process definition → {problems:problem|problems}",
        de="Prozessdefinition geprüft → {problems:Problem|Probleme}",
    )

    @property
    @override
    def input_model(self) -> type[ValidateDefinitionInput]:
        return ValidateDefinitionInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ValidateDefinitionOutput

    @override
    async def run(self, context: ToolContext, arguments: ValidateDefinitionInput) -> ToolResult:
        item_id = (
            ItemId.parse(arguments.item_id) if arguments.item_id is not None else ItemId.generate()
        )
        problems = await context.content.process_items.validate_definition(
            context.loaded.thread.project_id,
            item_id,
            arguments.content,
            at_commit=_content_version(context).commit,
        )
        kind = arguments.content.get("kind") if isinstance(arguments.content, dict) else None
        return ToolResult(
            output=ValidateDefinitionOutput(
                valid=not problems,
                problems=[
                    DefinitionProblemBody(path=problem.path, message=problem.message)
                    for problem in problems
                ],
            ),
            recorded_arguments={"kind": kind if isinstance(kind, str) else None},
            result_summary={"problems": len(problems)},
            references_read=(),
        )
