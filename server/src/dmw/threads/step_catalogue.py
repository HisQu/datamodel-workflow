"""What steps may name in M3: DMW tools, selector versions and compaction methods.

Module B checks definitions against this through its `StepCatalogue` port (workflows.md
W-12) and never imports module C. The tool list is the MCP endpoint's M3 list
(mcp-endpoint.md, Tools); the selector versions and compaction methods are what Thread
preparation renders (threads.md T-4, workflows.md W-4 and W-9). When preparation and the
endpoint are built, they declare these themselves and this catalogue reads them there.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final, final

from dmw.content import CatalogueTool, PartKind, SelectorKind

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

M3_DMW_TOOLS: Final[Mapping[str, CatalogueTool]] = MappingProxyType(
    {
        tool.name: tool
        for tool in (
            CatalogueTool("read_source_text", submits=None),
            CatalogueTool("search_corpus", submits=None),
            CatalogueTool("search_ontology_terms", submits=None),
            CatalogueTool("read_ontology_slice", submits=None),
            CatalogueTool("read_competency_questions", submits=None),
            CatalogueTool("search_threads", submits=None),
            CatalogueTool("read_thread_entries", submits=None),
            CatalogueTool("propose_change_set", submits=PartKind.CHANGE_SET),
            CatalogueTool("run_checks", submits=None),
            CatalogueTool("submit_annotations", submits=PartKind.ANNOTATIONS),
        )
    }
)
M3_SELECTOR_VERSIONS: Final[Mapping[SelectorKind, frozenset[int]]] = MappingProxyType(
    {kind: frozenset({1}) for kind in SelectorKind}
)
NO_COMPACTION: Final = "none"
FIT_TO_BUDGET: Final = "fit_to_budget"
_MAXIMUM_INPUT_TOKENS: Final = "maximum_input_tokens"
_REDUCE_IN_ORDER: Final = "reduce_in_order"


@final
class M3StepCatalogue:
    """`StepCatalogue` of M3."""

    __slots__ = ()

    def tool(self, name: str) -> CatalogueTool | None:
        return M3_DMW_TOOLS.get(name)

    def selector_versions(self, kind: SelectorKind) -> frozenset[int]:
        return M3_SELECTOR_VERSIONS.get(kind, frozenset())

    def compaction_parameter_problems(
        self,
        method: str,
        version: int,
        parameters: Mapping[str, JsonValue],
        placeholder_names: frozenset[str],
    ) -> Sequence[str] | None:
        if (method, version) == (NO_COMPACTION, 1):
            return [f"'{name}' is no parameter of none@1." for name in sorted(parameters)]
        if (method, version) == (FIT_TO_BUDGET, 1):
            return _fit_to_budget_problems(parameters, placeholder_names)
        return None


def _fit_to_budget_problems(
    parameters: Mapping[str, JsonValue], placeholder_names: frozenset[str]
) -> list[str]:
    problems = [
        f"'{name}' is no parameter of fit_to_budget@1."
        for name in sorted(set(parameters) - {_MAXIMUM_INPUT_TOKENS, _REDUCE_IN_ORDER})
    ]
    budget = parameters.get(_MAXIMUM_INPUT_TOKENS)
    if not isinstance(budget, int) or isinstance(budget, bool) or budget < 1:
        problems.append(f"'{_MAXIMUM_INPUT_TOKENS}' must be a whole number of at least 1.")
    order = parameters.get(_REDUCE_IN_ORDER)
    if not isinstance(order, list) or not all(isinstance(name, str) for name in order):
        problems.append(f"'{_REDUCE_IN_ORDER}' must be a list of placeholder names.")
        return problems
    if len(set(order)) != len(order):
        problems.append(f"'{_REDUCE_IN_ORDER}' names a placeholder twice.")
    problems.extend(
        f"'{_REDUCE_IN_ORDER}' names '{name}', which is no placeholder of the step."
        for name in order
        if name not in placeholder_names
    )
    return problems
