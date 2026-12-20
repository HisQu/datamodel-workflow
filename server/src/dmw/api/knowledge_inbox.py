"""Compose module D proposals into the API review inbox (K-9a): what waits for one person to
decide, and their own proposals (`composition/persons_inbox`)."""

from datetime import datetime

from pydantic import BaseModel, Field

from dmw.accounts import Principal
from dmw.api.composition.result_curation import principal_curates
from dmw.api.resources import ApplicationResources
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
    runs: list[str] = Field(
        default_factory=list,
        description="The Run it belongs to, the one that made it and whose step decides it.",
    )


class KnowledgeInboxBody(BaseModel):
    waiting_for_me: list[KnowledgeInboxEntryBody] = Field(default_factory=list)
    my_proposals: list[KnowledgeInboxEntryBody] = Field(default_factory=list)


async def knowledge_inbox(
    resources: ApplicationResources, principal: Principal, project: ProjectId
) -> KnowledgeInboxBody:
    knowledge = resources.knowledge
    records = await knowledge.extractions.list_of_project(
        project, state=CurationState.PROPOSED, instance_data_only=True
    )
    result = KnowledgeInboxBody()
    for record in records:
        facts = record.facts
        if facts.instance_data is None:
            continue
        generation = facts.generation
        reviewer = generation.reviewer if isinstance(generation, HumanGeneration) else None
        lineage = await knowledge.extractions.lineage(facts.key)
        entry = KnowledgeInboxEntryBody(
            source=str(facts.key),
            iri=knowledge.iris.extraction(facts.key).value,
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
        if await principal_curates(resources.accounts, principal, record):
            result.waiting_for_me.append(entry)
        if reviewer == str(principal.user_id):
            result.my_proposals.append(entry)
    return result
