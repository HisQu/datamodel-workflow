"""Compose module D proposals into the API review inbox (K-9a)."""

from datetime import datetime

from pydantic import BaseModel, Field

from dmw.api.routes.data.dependencies import DataCaller
from dmw.data import CurationState, HumanGeneration
from dmw.kernel.ids import ProjectId


class KnowledgeInboxEntryBody(BaseModel):
    source: str
    iri: str
    document: str
    statements: int
    by: str
    recorded_at: datetime
    newer_pending_count: int
    set_aside: bool = Field(
        default=False,
        description="The caller settled the Run that made it: it doesn't count as waiting for "
        "them until that Run asks them again (module C's rule).",
    )


class KnowledgeInboxBody(BaseModel):
    waiting_for_me: list[KnowledgeInboxEntryBody] = Field(default_factory=list)
    my_proposals: list[KnowledgeInboxEntryBody] = Field(default_factory=list)


async def knowledge_inbox(caller: DataCaller, project: ProjectId) -> KnowledgeInboxBody:
    records = await caller.knowledge.extractions.list_of_project(
        project, state=CurationState.PROPOSED, instance_data_only=True
    )
    result = KnowledgeInboxBody()
    for record in records:
        facts = record.facts
        if facts.instance_data is None:
            continue
        generation = facts.generation
        reviewer = generation.reviewer if isinstance(generation, HumanGeneration) else None
        lineage = await caller.knowledge.extractions.lineage(facts.key)
        entry = KnowledgeInboxEntryBody(
            source=str(facts.key),
            iri=caller.knowledge.iris.extraction(facts.key).value,
            document=facts.document,
            statements=len(facts.instance_data.statements),
            by=generation.reviewer
            if isinstance(generation, HumanGeneration)
            else (generation.curator if generation.kind == "carried_forward" else generation.host),
            recorded_at=facts.recorded_at,
            newer_pending_count=sum(
                other.state is CurationState.PROPOSED
                and other.facts.recorded_at > facts.recorded_at
                for other in lineage
            ),
        )
        if await caller.curates(record):
            result.waiting_for_me.append(entry)
        if reviewer == str(caller.principal.user_id):
            result.my_proposals.append(entry)
    return result
