"""Finite immutable codecs for saved outputs and their pending reservations."""

from __future__ import annotations

import json
from copy import deepcopy
from typing import Annotated, Any

from pydantic import Field

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import IntegrityViolation, stored_data_errors
from datamodel_workflow.core.models import FrozenModel
from ..generation.modelling_output import (
    MAX_ASSISTANT_SUMMARY_CHARACTERS,
    ModellingOutput,
)
from datamodel_workflow.core.text_references import ReferenceId, TextSha256
from .models import DraftMetadata
from .preparation_storage import FrozenBlobRef, PreparationStorage
from .records import ThreadItemRecord, ThreadRecord, stored_item, stored_thread


class StoredDraftBody(DraftMetadata):
    content: FrozenBlobRef
    content_sha256: TextSha256
    assistant_texts: (
        tuple[Annotated[str, Field(max_length=MAX_ASSISTANT_SUMMARY_CHARACTERS)], ...]
        | None
    ) = Field(default=None, exclude_if=lambda value: value is None)


class StoredCheckpointBody(FrozenModel):
    run_id: ReferenceId
    ordinal: int = Field(strict=True, ge=0)
    input_sha256: TextSha256
    prompt_sha256: TextSha256
    checkpoint_sha256: TextSha256
    checkpoint: FrozenBlobRef


class ItemStorage:
    """Hydrate complete domain contracts once, retaining compact persistence bytes."""

    def __init__(self, preparations: PreparationStorage) -> None:
        self.units = preparations

    async def stage_units(self, stage: dict[str, Any], *, freeze: bool) -> None:
        candidate = stage.get("candidate")
        if candidate is not None:
            codec = self.units.freeze_file if freeze else self.units.thaw_file
            for key in ("modules", "shape_modules"):
                for file in candidate[key]:
                    await codec(file)
            if candidate.get("shapes") is not None:
                await codec(candidate["shapes"])
            for key in ("tbox_patch", "shape_patch"):
                if candidate.get(key) is not None:
                    await self.rdf_text_units(
                        candidate[key], ("additions_nt", "removals_nt"), freeze=freeze
                    )
        proposal = stage.get("proposal")
        if proposal is not None and stage["proposal_kind"] in {
            "model",
            "tbox",
            "abox",
            "shacl",
        }:
            await self.rdf_text_units(
                proposal,
                ("tbox", "abox", "shapes", "tbox_removals_nt", "shape_removals_nt"),
                freeze=freeze,
            )
        await self.units.message_units(stage["transcript"], freeze=freeze)

    async def rdf_text_units(
        self, value: dict[str, Any], fields: tuple[str, ...], *, freeze: bool
    ) -> None:
        for key in fields:
            if key in value:
                value[key] = (
                    await self.units.freeze_text(value[key], f"@frozen/{key}.rdf")
                    if freeze
                    else await self.units.thaw_text(value[key])
                )

    async def output_units(self, content: dict[str, Any], *, freeze: bool) -> None:
        for stage in content.get("stages", ()):
            await self.stage_units(stage, freeze=freeze)
        for turn in content.get("turns", ()):
            await self.units.message_units(turn["messages"], freeze=freeze)
            if turn.get("assistant_message") is not None:
                await self.units.message_units(
                    [turn["assistant_message"]], freeze=freeze
                )
            turn["raw_response"] = (
                await self.units.freeze_text(
                    turn["raw_response"], "@frozen/response.txt"
                )
                if freeze
                else await self.units.thaw_text(turn["raw_response"])
            )

    async def freeze(self, item: ThreadItemRecord) -> dict[str, Any]:
        document = item.storage_document()
        if item._stored_body is not None or item.type not in {
            "draft",
            "stage_checkpoint",
        }:
            return document
        body = document["body"]
        if item.type == "draft":
            content = body["content"]
            identity = json_sha256(content)
            if content.get("assistant_messages"):
                body["assistant_texts"] = [
                    message["text"] for message in content["assistant_messages"]
                ]
            await self.output_units(content, freeze=True)
            reference = await self.units.freeze_text(
                json.dumps(content, ensure_ascii=False), "@frozen/output.json"
            )
            body["content"] = reference
            body["content_sha256"] = identity
            StoredDraftBody.model_validate_json(json.dumps(body))
        elif item.type == "stage_checkpoint":
            payload = deepcopy(body)
            await self.stage_units(payload["stage"], freeze=True)
            reference = await self.units.freeze_text(
                json.dumps(payload, ensure_ascii=False), "@frozen/checkpoint.json"
            )
            body = {
                key: body[key]
                for key in (
                    "run_id",
                    "ordinal",
                    "input_sha256",
                    "prompt_sha256",
                    "checkpoint_sha256",
                )
            }
            body["checkpoint"] = reference
            StoredCheckpointBody.model_validate_json(json.dumps(body))
        document["body"] = body
        return document

    async def item(self, document: dict[str, Any]) -> ThreadItemRecord:
        with stored_data_errors():
            raw_body = document["body"]
            body = deepcopy(raw_body)
            kind = document["type"]
            if kind == "draft":
                stored = StoredDraftBody.model_validate_json(json.dumps(body))
                content = json.loads(
                    await self.units.thaw_text(stored.content.model_dump(mode="json"))
                )
                await self.output_units(content, freeze=False)
                if json_sha256(content) != stored.content_sha256:
                    raise IntegrityViolation(
                        "Saved output differs from its recorded identity"
                    )
                if stored.assistant_texts is not None and list(
                    stored.assistant_texts
                ) != [
                    message["text"] for message in content.get("assistant_messages", [])
                ]:
                    raise IntegrityViolation(
                        "Output discovery messages differ from the frozen output"
                    )
                body.pop("content_sha256")
                body.pop("assistant_texts", None)
                body["content"] = content
            elif kind == "stage_checkpoint":
                checkpoint = StoredCheckpointBody.model_validate_json(json.dumps(body))
                body = json.loads(
                    await self.units.thaw_text(
                        checkpoint.checkpoint.model_dump(mode="json")
                    )
                )
                await self.stage_units(body["stage"], freeze=False)
                for key in (
                    "run_id",
                    "ordinal",
                    "input_sha256",
                    "prompt_sha256",
                    "checkpoint_sha256",
                ):
                    if body[key] != getattr(checkpoint, key):
                        raise IntegrityViolation(
                            "Checkpoint metadata differs from its frozen payload"
                        )
            item = stored_item({**document, "body": body})
            if kind in {"draft", "stage_checkpoint"}:
                item._stored_body = deepcopy(raw_body)
                item._hydrated_body_sha256 = json_sha256(
                    item.body.model_dump(mode="json", exclude_unset=True)
                )
            return item

    def publication(self, item: ThreadItemRecord) -> dict[str, Any]:
        """Derive indexed summaries for the audit row, keeping reservations small."""
        document = item.storage_document()
        if item.type == "draft" and isinstance(item.body.content, ModellingOutput):
            document["body"]["assistant_texts"] = [
                message.text for message in item.body.content.assistant_messages
            ]
        return document

    async def thread(self, document: dict[str, Any]) -> ThreadRecord:
        pending = document.get("pending_item")
        if pending is not None:
            document = {**document, "pending_item": await self.item(pending)}
        return stored_thread(document)
