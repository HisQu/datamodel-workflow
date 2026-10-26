"""Admin seed source imports through the normal corpus proposal and merge path."""

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from dmw.accounts import Action, InstallationResource
from dmw.api.routes.content.dependencies import Caller
from dmw.content.public.corpus import SeedSource
from dmw.kernel.ids import CollectionId
from dmw.kernel.refs import GitObjectId, VersionRef

seed_sources_router = APIRouter(tags=["corpus change sets"])


class SeedSourceBody(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    source: SeedSource
    documents_json_lines: str
    expected_version: str


class SeedSourceResultBody(BaseModel):
    version: str


@seed_sources_router.post("/corpora/{corpus_id}/seed-source")
async def record_seed_source(
    corpus_id: str, body: SeedSourceBody, caller: Caller
) -> SeedSourceResultBody:
    """Built provisionally, awaiting acceptance (ADR-0027); no derivation is presumed."""
    corpus = CollectionId.parse(corpus_id)
    record = await caller.content.corpora.corpus(corpus)
    await caller.accounts.access.require(
        caller.principal, Action.MANAGE_ACCOUNTS, InstallationResource()
    )
    await caller.require_corpus_curation(record.project_id, corpus)
    converter = await caller.content.project_content.collection_of_item(
        VersionRef.parse(body.source.converter).item_id
    )
    await caller.require(Action.READ_PROJECT, converter.project_id)
    version = await caller.content.seed_sources.record(
        corpus,
        source=body.source,
        payload=body.documents_json_lines.encode(),
        expected=GitObjectId.parse(body.expected_version),
        actor=caller.principal.user_id,
    )
    return SeedSourceResultBody(version=str(version))
