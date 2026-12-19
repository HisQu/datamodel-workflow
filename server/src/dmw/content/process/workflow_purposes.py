"""The jobs a shipped Workflow does for the web app's entry points (ADR-0031 D3), each a
class under `dmwp:Workflow` (`item_classes.WORKFLOW_PURPOSE_CLASSES`). Its own module, so the
graph's class mapping reads it without importing the Workflow format."""

from __future__ import annotations

from enum import StrEnum


class WorkflowPurpose(StrEnum):
    """The job a shipped Workflow does, so the web app finds it without knowing its name or
    ID (ADR-0031 D3: until ADR-0032's open types are built, the library marks these
    Workflows explicitly; built provisionally, awaiting acceptance)."""

    EDIT_ITEM = "edit_item"
    """"Edit an item": a person edits one item version; its review tail decides (D2)."""
    CHANGE_PROCESS = "change_process"
    """"Improve this process": a person says what should change, an agent proposes it as one
    change set, and its review tail decides; what "Ask the agent" on an item or a form starts
    (D3, F37)."""
    KEEP_MEMORY = "keep_memory"
    """"Keep a memory": a person keeps passages as a memory; the policy decides a review
    (D5)."""
    REVIEW_MEMORIES = "review_memories"
    """"Review memories": a person confirms or discards a proposed memory (D5)."""
    DRAFT_QUESTIONS = "draft_questions"
    """"Draft competency questions": a Thread forked at reviewed annotations drafts questions
    from those entries (D-05; built provisionally, awaiting acceptance)."""
    ACCEPT_RESULTS = "accept_results"
    """"Accept the knowledge data": curators accept or reject one result that no Workflow's
    own acceptance step decides (ADR-0026 slice 3a, D3)."""
    IMPORT_DOCUMENT_RECORDS = "import_document_records"
    """"Update the corpus from document records": a corpus's uploaded JSON Lines file (content
    D-7, D-18) is imported as it is, for curator review; an upload of documents is refused for
    a corpus whose uploads run it (built provisionally, the orchestrator, 3 Dec)."""
    PRESENT_DOCUMENTS = "present_documents"
    """A project's presentation of a document with what was added to it, as the hosted HTML
    page its `page` output renders: an export run on request (F84 K-07, PC-2). Documents
    shows the document's regest itself (F94)."""
    IMPORT_UPSTREAM = "import_upstream"
    """"Import pinned upstream files": a newer version of the files the project's ontology
    modules are pinned to, proposed for review; what "Check for a new version" on the Data
    model page starts (built provisionally 3 Dec, awaiting acceptance)."""
    TAKE_OVER_VERSIONS = "take_over_versions"
    """"Take over new versions": the pins around one item move to the versions its project
    holds, proposed for review; what "Take over new versions" on an item's page starts (his
    19 Dec 12:20 word; built provisionally, awaiting acceptance)."""
