"""Preparing a tool turn's frozen input (processes.md P-5, P-6).

For a tool step: open the pinned step and its tool, refuse a tool version that was never
merged into `main` (`tool_not_reviewed`) and a corpus import in a Thread bound to no
corpus, render each selector input as a value, bind each
slot input to this run's value or the latest output of its step on the path (or the
entry a participant picked), fill the parameters with this run's values or their defaults
as module B resolves them (ADR-0032 D4, D7),
and take the lower of the tool's
and the step's limits, and record every input's digest, the run digest and every version
used. Small values and frozen scope descriptors travel inline in `turn.start`, so for a
turn sent to a connector their total must fit `maximum_inline_input_bytes`, the frame's
budget; source scope bodies are fetched in bounded pages. A built-in tool runs on the
server and its inputs cross no frame, so the limit does not apply to it (threads.md T-3b):
a later step reads a large output from the log.

An embedding tool (`model_use = "embedding"`) runs when its `[model]` table names a local
model: the tool loads it from the connector's model folder, so it needs no route, no key
and no payment (vector-search.md V-4). Its model identity goes into the run and its
digest. Embeddings over an API are refused until they go through GTA (ADR-0020).

A tool version runs without a step too (W2-6, `build_tool_run`): a participant's run, or
the agent's `run_tool` call. Its values are given whole and checked against the tool's
header, the same reviewed-only rule applies, and the tool's own limits.

Anything that keeps the turn from being requested raises a `DmwError`; the runner records
it as a `problem` entry and the step stays due (NFR-5).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, final

from dmw.content.public.corpus import DerivedRecordsSelector
from dmw.content.public.process import (
    BuiltinToolRef,
    CorpusProposalTarget,
    InputSource,
    ProposeOutput,
    SelectorSource,
    ToolStepDefinition,
    ValueKind,
    held_item_kinds,
    step_declarations,
)
from dmw.content.public.project import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from dmw.kernel.json_forms.rfc8785 import jcs_text
from dmw.kernel.refs import CollectionVersionRef
from dmw.threads.domain.tool_turn_entries import (
    BuiltinToolRoute,
    ToolInputUse,
    ToolRunPlan,
    ToolTurnRequestedPayload,
    ToolVersionsUsed,
)
from dmw.threads.preparation.change_set_inputs import change_set_with_items
from dmw.threads.preparation.step_catalogue.catalogue import BUILTIN_TOOLS
from dmw.threads.preparation.tool_values import (
    given_value,
    given_value_problems,
    model_identity,
    tool_value,
)
from dmw.threads.preparation.turn_inputs import (
    InputContext,
    fitted_values,
    missing_input,
    slot_value,
)
from dmw.threads.protocol.tool_turns import (
    ToolModelUse,
    ToolRunLimits,
    ToolRuntimeKind,
    ToolRuntimeRoute,
    ToolValue,
    tool_run_digest,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.process import InputDeclaration, ToolInterface, ToolStepLimits
    from dmw.kernel.refs import VersionRef
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.path_types import PathView, WorkflowOutline
    from dmw.threads.preparation.selector_reads import SelectorReader
    from dmw.threads.preparation.selector_values import SelectorValueReader
    from dmw.threads.preparation.turn_builder import TurnPlan


@dataclass(frozen=True, slots=True)
class ToolPreparationPolicy:
    maximum_inline_input_bytes: int
    default_tool_timeout_seconds: int
    server_version: str


@dataclass(frozen=True, slots=True)
class _Input:
    value: ToolValue
    use: ToolInputUse


@final
class ToolTurnBuilder:
    __slots__ = ("_content", "_policy", "_selectors", "_values")

    def __init__(
        self,
        content: ContentModule,
        selectors: SelectorReader,
        values: SelectorValueReader,
        policy: ToolPreparationPolicy,
    ) -> None:
        self._content = content
        self._selectors = selectors
        self._values = values
        self._policy = policy

    async def build(  # noqa: PLR0913 - the path, then keyword-only parts of one turn
        self,
        view: PathView,
        *,
        outline: WorkflowOutline | None,
        path: Sequence[ThreadEntry],
        plan: TurnPlan,
        step_reference: VersionRef,
        step: ToolStepDefinition,
    ) -> ToolTurnRequestedPayload:
        if plan.step_key is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A tool step runs under a step key.",
                details={"field": "step_key"},
            )
        interface, tool_text, tool_name, route = await self._tool(step)
        declarations = step_declarations(step, interface).inputs
        values = await fitted_values(
            self._content, step, declarations, plan, view=view, outline=outline
        )
        if (
            isinstance(step.propose, ProposeOutput)
            and isinstance(step.propose.target, CorpusProposalTarget)
            and view.bindings.corpus_version is None
        ):
            raise DmwError(
                ErrorCode.DEFINITION_INVALID,
                "This step imports documents into the Thread's corpus, but the Thread is bound "
                "to no corpus. Start it on a corpus.",
                details={"step_key": plan.step_key},
            )
        model = model_identity(interface, tool_text)
        inputs = await self._inputs(
            view,
            outline=outline,
            path=path,
            plan=replace(plan, input_values=values),
            step=step,
            interface=interface,
            held=await self._held_kinds(view, declarations)
            if isinstance(route, ToolRuntimeRoute)
            else None,
        )
        if isinstance(route, ToolRuntimeRoute):
            self._check_inline_size(inputs)
        parameters: dict[str, JsonValue] = {
            name: values[name] if name in values else step.parameters.get(name, declared.default)
            for name, declared in sorted(interface.parameters.items())
        }
        input_values = {name: entry.value for name, entry in inputs.items()}
        runtime = route.runtime if isinstance(route, ToolRuntimeRoute) else "built_in"
        return ToolTurnRequestedPayload(
            kind="tool_turn_requested",
            turn_id=plan.turn_id,
            step_key=plan.step_key,
            step=str(step_reference),
            based_on_entry=view.last_number,
            route=route,
            permission_profile=(
                view.settings.permission_profile if isinstance(route, ToolRuntimeRoute) else None
            ),
            run=ToolRunPlan(
                tool=tool_text,
                tool_name=tool_name,
                model_use=ToolModelUse(interface.model_use.value),
                model=model,
                parameters=parameters,
                inputs=input_values,
                outputs=dict(interface.outputs),
                limits=self._limits(interface, step.limits),
                run_digest=tool_run_digest(
                    tool_text,
                    runtime,
                    parameters,
                    {name: value.digest for name, value in input_values.items()},
                    model=model,
                ),
            ),
            versions_used=ToolVersionsUsed(
                workflow=view.workflow,
                step=str(step_reference),
                tool=tool_text,
                content_version=view.bindings.content_version,
                corpus_version=view.bindings.corpus_version,
                subject=view.bindings.subject,
                inputs=tuple(entry.use for entry in inputs.values()),
                server_version=self._policy.server_version,
                source_version=view.bindings.source_version
                if any(entry.use.selector_kind == "source_version" for entry in inputs.values())
                else None,
            ),
            proposes=step.propose.output if step.propose is not None else None,
            requested_by=plan.requested_by,
        )

    async def build_tool_run(
        self,
        view: PathView,
        *,
        plan: TurnPlan,
        tool: VersionRef,
        parameters: Mapping[str, JsonValue],
        called_in: str | None,
    ) -> ToolTurnRequestedPayload:
        """A tool version run without a step (W2-6): a participant's run, or the agent's
        `run_tool` call inside the turn `called_in`. The values are given whole, so no
        selector or slot fills an input; the tool's own limits apply."""
        interface, tool_text, tool_name, route = await self._item_tool(tool)
        model = model_identity(interface, tool_text)
        problems = given_value_problems(interface, parameters, plan.input_values)
        if problems:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The values do not fit the tool's parameters and inputs.",
                details={"problems": list(problems), "tool": tool_text},
            )
        inputs = {
            name: _Input(
                value=tool_value(kind, value),
                use=ToolInputUse(
                    input=name,
                    source="input",
                    selector_kind=None,
                    selector_version=None,
                    references_read=(),
                    input_entry=None,
                ),
            )
            for name, (kind, value, _entry) in (
                (name, given_value(name, interface.inputs[name].accepts, value))
                for name, value in sorted(plan.input_values.items())
            )
        }
        self._check_inline_size(inputs)
        filled: dict[str, JsonValue] = {
            name: parameters.get(name, declared.default)
            for name, declared in sorted(interface.parameters.items())
        }
        input_values = {name: entry.value for name, entry in inputs.items()}
        return ToolTurnRequestedPayload(
            kind="tool_turn_requested",
            turn_id=plan.turn_id,
            step_key=None,
            step=None,
            based_on_entry=view.last_number,
            route=route,
            permission_profile=view.settings.permission_profile,
            run=ToolRunPlan(
                tool=tool_text,
                tool_name=tool_name,
                model_use=ToolModelUse(interface.model_use.value),
                model=model,
                parameters=filled,
                inputs=input_values,
                outputs=dict(interface.outputs),
                limits=self._limits(interface, None),
                run_digest=tool_run_digest(
                    tool_text,
                    route.runtime,
                    filled,
                    {name: value.digest for name, value in input_values.items()},
                    model=model,
                ),
            ),
            versions_used=ToolVersionsUsed(
                workflow=None,
                step=None,
                tool=tool_text,
                content_version=view.bindings.content_version,
                corpus_version=view.bindings.corpus_version,
                subject=view.bindings.subject,
                inputs=tuple(entry.use for entry in inputs.values()),
                server_version=self._policy.server_version,
            ),
            proposes=None,
            requested_by=plan.requested_by,
            called_in=called_in,
        )

    async def _tool(
        self, step: ToolStepDefinition
    ) -> tuple[ToolInterface, str, str, ToolRuntimeRoute | BuiltinToolRoute]:
        """The tool's interface, reference text, name and route."""
        reference = step.tool_reference
        if isinstance(reference, BuiltinToolRef):
            interface = BUILTIN_TOOLS.get(reference)
            if interface is None:
                raise DmwError(
                    ErrorCode.TOOL_RUNTIME_UNAVAILABLE,
                    "This server has no such built-in tool.",
                    details={"tool": str(reference)},
                )
            return interface, str(reference), reference.name, BuiltinToolRoute(kind="built_in")
        return await self._item_tool(reference)

    async def _item_tool(
        self, reference: VersionRef
    ) -> tuple[ToolInterface, str, str, ToolRuntimeRoute]:
        """A tool item version that runs on the host's connector: only one merged into
        `main` (P-5)."""
        process_items = self._content.process_items
        if not await process_items.is_reviewed(reference, ProjectItemKind.TOOL):
            raise DmwError(
                ErrorCode.TOOL_NOT_REVIEWED,
                "This tool version was never merged into the project's main content, so it "
                "does not run. Merge its change set first.",
                details={"tool": str(reference)},
            )
        tool = await process_items.open_tool(reference)
        route = ToolRuntimeRoute(kind="tool_runtime", runtime=ToolRuntimeKind(tool.runtime.value))
        return tool.interface(), str(reference), tool.name, route

    async def _inputs(  # noqa: PLR0913 - the path, then the step and its tool
        self,
        view: PathView,
        *,
        outline: WorkflowOutline | None,
        path: Sequence[ThreadEntry],
        plan: TurnPlan,
        step: ToolStepDefinition,
        interface: ToolInterface,
        held: Mapping[str, frozenset[ProjectItemKind] | None] | None,
    ) -> dict[str, _Input]:
        """`held`, for an item tool, the item kinds each slot's change set holds (`None`:
        any): it reads a given change set's items from its value (`change_set_inputs.py`);
        `None` for a built-in, which reads module B itself."""
        subject = await self._selectors.subject(view.bindings)
        inputs: dict[str, _Input] = {}
        records: dict[str, DerivedRecordsSelector] = {}
        for name, source in sorted(step.inputs.items()):
            declared = interface.inputs.get(name)
            if declared is None:
                continue  # a definition check refuses this; nothing to send
            if isinstance(source, SelectorSource) and isinstance(
                source.selector, DerivedRecordsSelector
            ):
                records[name] = source.selector  # read once the inputs it names are ready
            elif isinstance(source, SelectorSource):
                rendered = await self._values.render(
                    source.selector,
                    view.bindings,
                    subject,
                    project_id=ProjectId.parse(view.project_id),
                )
                inputs[name] = _Input(
                    value=tool_value(rendered.kind, rendered.value),
                    use=ToolInputUse(
                        input=name,
                        source="selector",
                        selector_kind=source.selector.kind,
                        selector_version=source.selector.version,
                        references_read=rendered.references_read,
                        input_entry=None,
                    ),
                )
            elif isinstance(source, InputSource):
                bound = (
                    given_value(name, declared.accepts, plan.input_values[source.input])
                    if source.input in plan.input_values
                    else slot_value(
                        InputContext(view=view, outline=outline, path=path, plan=plan),
                        source.input,
                    )
                )
                if bound is None:
                    if step.input_slots[source.input].required or declared.required:
                        raise missing_input(
                            source.input, "A required input of the step has no output yet."
                        )
                    continue
                kind, value, entry = bound
                if kind not in declared.accepts:
                    raise DmwError(
                        ErrorCode.DEFINITION_INVALID,
                        f"Input '{name}' got a '{kind}' value, which the tool does not accept.",
                        details={"input": name, "value_kind": kind.value},
                    )
                if kind is ValueKind.CHANGE_SET and held is not None:
                    value = await change_set_with_items(
                        self._content,
                        CollectionVersionRef.parse(view.bindings.content_version),
                        value,
                        project_id=plan.project_id,
                        kinds=held.get(source.input),
                    )
                inputs[name] = _Input(
                    value=tool_value(kind, value),
                    use=ToolInputUse(
                        input=name,
                        source="input",
                        selector_kind=None,
                        selector_version=None,
                        references_read=(),
                        input_entry=entry,
                    ),
                )
        for name, selector in sorted(records.items()):
            named = inputs.get(selector.documents_of)
            value, use = (named.value.value, named.use) if named is not None else (None, None)
            rendered = await self._values.records(
                selector, view.bindings, subject, value, use, project_id=plan.project_id
            )
            inputs[name] = _Input(
                value=tool_value(rendered.kind, rendered.value),
                use=ToolInputUse(
                    input=name,
                    source="selector",
                    selector_kind=selector.kind,
                    selector_version=selector.version,
                    references_read=rendered.references_read,
                    input_entry=None,
                ),
            )
        return inputs

    async def _held_kinds(
        self, view: PathView, declarations: Sequence[InputDeclaration]
    ) -> dict[str, frozenset[ProjectItemKind] | None]:
        """Each slot's held item kinds, by the project's type model; read only when a slot
        names any."""
        if not any(reference.holds for each in declarations for reference in each.accepts):
            return {}
        types = await self._content.process_contracts.type_model(
            CollectionVersionRef.parse(view.bindings.content_version)
        )
        return {each.name: held_item_kinds(each, types) for each in declarations}

    def _limits(
        self, interface: ToolInterface, overrides: ToolStepLimits | None
    ) -> ToolRunLimits | None:
        own = interface.limits
        if own is None:
            return None

        def lower(value: int, override: int | None) -> int:
            return value if override is None else min(value, override)

        return ToolRunLimits(
            timeout_seconds=lower(
                own.timeout_seconds, overrides.timeout_seconds if overrides else None
            ),
            memory_megabytes=lower(
                own.memory_megabytes, overrides.memory_megabytes if overrides else None
            ),
            output_megabytes=lower(
                own.output_megabytes, overrides.output_megabytes if overrides else None
            ),
        )

    def _check_inline_size(self, inputs: Mapping[str, _Input]) -> None:
        """The inputs fit the connector's `turn.start` frame."""
        size = sum(len(jcs_text(entry.value.value).encode()) for entry in inputs.values())
        if size > self._policy.maximum_inline_input_bytes:
            raise DmwError(
                ErrorCode.CONTEXT_LIMIT_EXCEEDED,
                "The tool's inputs are larger than the server sends inline.",
                details={
                    "input_bytes": size,
                    "setting": "threads.tools.maximum_inline_input_bytes",
                },
            )
