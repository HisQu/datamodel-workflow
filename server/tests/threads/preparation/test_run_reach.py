"""Spec: threads.md T-3a, "Reading is not a choice" (Johannes, 30 Nov 13:59: agents "often
don'T have access to tools or documents by default and they would have to manually pick that
for every single step ... it should be workign more like t3 code here"). Every agent turn of a
Run may read what its host may read: the documents, the ontology, the process items and the
Run's history, whatever its step names. Writing stays with the step. A route reported to lack
tool calls gets nothing added. Pure; the library's own extraction step."""

from __future__ import annotations

from pathlib import Path

from dmw.content.process.steps import AgentStepDefinition, StepContent
from dmw.content.project.item_files import read_item_file
from dmw.threads.preparation.step_catalogue.catalogue import DMW_TOOLS, step_dmw_tools
from dmw.threads.preparation.turn_policy import with_read_reach
from dmw.threads.protocol.turns import TurnTools

LIBRARY_STEPS = Path(__file__).resolve().parents[3] / "seed" / "library" / "items" / "steps"
SKILL_READS = ("list_skills", "read_skill", "read_skill_file")
"""A turn's own skills (P-10), not the Run's reach."""
MEMORY_READS = ("search_memories", "read_memories")
"""Personal memories, the memory setting's (MEM-3), not the Run's reach."""


def _definition(file_name: str) -> AgentStepDefinition:
    content = read_item_file((LIBRARY_STEPS / file_name).read_bytes()).content
    assert isinstance(content, StepContent)
    assert isinstance(content.definition, AgentStepDefinition)
    return content.definition


def _named(*dmw: str) -> TurnTools:
    return TurnTools(dmw=list(dmw), skill_servers=[], agent_skills=[])


def test_every_turn_reads_documents_ontology_process_items_and_history_without_naming_them() -> (
    None
):
    reached = with_read_reach(_named("submit_annotations"), may_call_tools=True).dmw

    for read in (
        "read_source_text",
        "search_corpus",
        "search_ontology_terms",
        "list_ontology_modules",
        "read_process_item",
        "find_process_items",
        "read_thread_entries",
        "read_change_set",
    ):
        assert read in reached
    assert "submit_annotations" in reached, "the step's own tools stay"


def test_the_reach_adds_no_write_and_none_of_the_settings_of_their_own() -> None:
    reached = with_read_reach(_named(), may_call_tools=True).dmw

    assert not [name for name in reached if DMW_TOOLS[name].writes]
    assert "run_checks" not in reached, "it stores a check report on the change set"
    assert not set(reached) & {*SKILL_READS, *MEMORY_READS}
    named = with_read_reach(_named("propose_change_set"), may_call_tools=True).dmw
    assert named.count("propose_change_set") == 1


def test_a_route_without_tool_calls_gets_no_reads_added() -> None:
    assert with_read_reach(_named(), may_call_tools=False).dmw == []
    assert with_read_reach(_named("read_memories"), may_call_tools=False).dmw == ["read_memories"]


def test_a_step_names_only_what_it_writes_or_submits_and_still_reads_the_ontology() -> None:
    """The library's extraction step reads the ontology; the Run's reach, not a rule per
    tool, gives it the module list (Daniel's D-4, issue #247)."""
    step = _definition("extract-instance-data-from-the-entry.json")
    assert "list_ontology_modules" not in step_dmw_tools(step)

    reached = with_read_reach(_named(*step_dmw_tools(step)), may_call_tools=True).dmw
    assert "list_ontology_modules" in reached
