"""What a Workflow is for: the work area it serves (processes.md P-20, F123; built
provisionally, awaiting acceptance), each a `dmwp:WorkArea` (`item_classes.WORK_AREAS`), by
which every Workflow list groups its Workflows. Its own module, so the graph's class mapping
reads it without importing the Workflow format."""

from __future__ import annotations

from enum import StrEnum


class WorkArea(StrEnum):
    """The part of a project's work a Workflow serves (its `theme`, stated as `dcat:theme`)."""

    CORPUS = "corpus"
    """Bringing documents into a corpus and keeping it current."""
    ONTOLOGY = "ontology"
    """Developing, checking, importing and releasing the data model."""
    KNOWLEDGE_DATA = "knowledge_data"
    """Extracting knowledge data, and accepting, correcting and releasing it."""
    MEMORIES = "memories"
    """Keeping, reviewing and cleaning up the memories agents read."""
    PROCESS = "process"
    """Changing the project's own process items."""
