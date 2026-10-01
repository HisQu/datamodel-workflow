"""Freeze explicit preparation units in the existing immutable snapshot byte store."""

from __future__ import annotations

import json
import hashlib
from typing import TYPE_CHECKING, Annotated, Any, Literal, Protocol

from pydantic import Field, TypeAdapter

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import IntegrityViolation, stored_data_errors
from datamodel_workflow.core.models import FrozenModel
from ..generation.prompts import PromptSource
from datamodel_workflow.core.text_references import DocumentRef, ReferenceId, TextSha256

if TYPE_CHECKING:
    from .prepared import PreparedWork


class FrozenBlobRef(FrozenModel):
    path: ReferenceId
    sha256: TextSha256


class PreparationBlobs(Protocol):
    async def put_blob(self, content: bytes) -> str: ...
    async def get_blob(self, sha256: str) -> bytes | None: ...


class RecipeSourceIdentity(FrozenModel):
    repository: str
    commit_sha: str
    path: str
    sha256: TextSha256


class StoredCandidateIdentity(FrozenModel):
    candidate_sha256: TextSha256
    prompt_source: PromptSource | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    recipe_source: RecipeSourceIdentity | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


class PreparedSourceIdentity(FrozenModel):
    source_id: str
    document: DocumentRef


class StoredPreparation(FrozenModel):
    payload: FrozenBlobRef
    input_sha256: TextSha256


class StoredAnnotationPreparation(StoredPreparation):
    kind: Literal["annotation"] = "annotation"
    prompt_source: PromptSource
    prompt_sha256: TextSha256


class StoredModellingPreparation(StoredPreparation):
    kind: Literal["datamodel"] = "datamodel"
    prompt_source: PromptSource
    prompt_sha256: TextSha256


class StoredExtractionPreparation(StoredPreparation):
    kind: Literal["extraction"] = "extraction"
    candidate: StoredCandidateIdentity
    source: PreparedSourceIdentity


StoredPreparedWork = Annotated[
    StoredAnnotationPreparation
    | StoredModellingPreparation
    | StoredExtractionPreparation,
    Field(discriminator="kind"),
]
STORED_PREPARATION: TypeAdapter[StoredPreparedWork] = TypeAdapter(StoredPreparedWork)


class PreparationStorage:
    """Specific codecs retain executable facts; references never trigger network fetches."""

    def __init__(self, blobs: PreparationBlobs) -> None:
        self.blobs = blobs

    async def freeze_text(self, text: str, path: str) -> dict[str, Any]:
        content = text.encode("utf-8")
        try:
            address = await self.blobs.put_blob(content)
        except ValueError:
            raise IntegrityViolation(
                "Immutable preparation bytes could not be verified"
            ) from None
        return FrozenBlobRef(path=path, sha256=address).model_dump(mode="json")

    async def thaw_text(self, value: dict[str, Any]) -> str:
        reference = FrozenBlobRef.model_validate(value)
        content = await self.blobs.get_blob(reference.sha256)
        if content is None:
            raise IntegrityViolation("Frozen preparation bytes are missing")
        # Every byte owner validates the address. Validate injected adapters as well.
        if hashlib.sha256(content).hexdigest() != reference.sha256:
            raise IntegrityViolation(
                "Frozen preparation bytes disagree with their reference"
            )
        return content.decode("utf-8")

    async def freeze_file(self, value: dict[str, Any]) -> None:
        reference = await self.freeze_text(value["content"], value["path"])
        if reference["sha256"] != value["sha256"]:
            raise IntegrityViolation("Frozen file differs from its recorded hash")
        value["content"] = reference

    async def thaw_file(self, value: dict[str, Any]) -> None:
        reference = FrozenBlobRef.model_validate(value["content"])
        if reference.path != value["path"] or reference.sha256 != value["sha256"]:
            raise IntegrityViolation(
                "Frozen file reference differs from its recorded identity"
            )
        value["content"] = await self.thaw_text(value["content"])

    async def validation_units(self, base: dict[str, Any], *, freeze: bool) -> None:
        file_codec = self.freeze_file if freeze else self.thaw_file
        for key in ("modules", "candidate_shape_modules"):
            for value in base.get(key, ()):
                await file_codec(value)
        for key in ("abox", "shapes"):
            if base.get(key) is not None:
                await file_codec(base[key])
        for value in base.get("cq_catalogues", {}).values():
            await file_codec(value)
        for fixture in base.get("accepted_examples", ()):
            await file_codec(fixture["abox"])
        if base.get("manifest_json") is not None:
            base["manifest_json"] = (
                await self.freeze_text(base["manifest_json"], "@frozen/manifest.json")
                if freeze
                else await self.thaw_text(base["manifest_json"])
            )
        if "cqs" in base:
            base["cqs"] = (
                await self.freeze_text(
                    json.dumps(base["cqs"], ensure_ascii=False), "@frozen/cqs.json"
                )
                if freeze
                else json.loads(await self.thaw_text(base["cqs"]))
            )

    async def message_units(
        self, messages: list[dict[str, Any]], *, freeze: bool
    ) -> None:
        for message in messages:
            if message.get("content") is not None:
                message["content"] = (
                    await self.freeze_text(message["content"], "@frozen/message.txt")
                    if freeze
                    else await self.thaw_text(message["content"])
                )
            if message.get("provider_state") is not None:
                message["provider_state"] = (
                    await self.freeze_text(
                        json.dumps(message["provider_state"], ensure_ascii=False),
                        "@frozen/provider-state.json",
                    )
                    if freeze
                    else json.loads(await self.thaw_text(message["provider_state"]))
                )

    async def modelling_units(self, value: dict[str, Any], *, freeze: bool) -> None:
        inputs = value["inputs"]
        await self.validation_units(inputs["target"]["base"], freeze=freeze)
        for file in inputs["target"].get("shape_modules", ()):
            await (self.freeze_file(file) if freeze else self.thaw_file(file))
        for key in ("context_text", "guidelines"):
            inputs["context"][key] = (
                await self.freeze_text(inputs["context"][key], f"@frozen/{key}.txt")
                if freeze
                else await self.thaw_text(inputs["context"][key])
            )
        value["prompt_yaml"] = (
            await self.freeze_text(value["prompt_yaml"], "@frozen/prompt.yaml")
            if freeze
            else await self.thaw_text(value["prompt_yaml"])
        )
        rendered = value["resolved_workflow"]["rendered_inputs"]
        for key, text in rendered["common_values"].items():
            rendered["common_values"][key] = (
                await self.freeze_text(text, "@frozen/rendered.txt")
                if freeze
                else await self.thaw_text(text)
            )
        for key, texts in rendered["example_groups"].items():
            rendered["example_groups"][key] = [
                await self.freeze_text(text, "@frozen/example.txt")
                if freeze
                else await self.thaw_text(text)
                for text in texts
            ]

    async def extraction_units(self, value: dict[str, Any], *, freeze: bool) -> None:
        candidate = value["candidate"]
        await self.validation_units(candidate["contract"], freeze=freeze)
        if "prompt_text" in candidate:
            candidate["prompt_text"] = (
                await self.freeze_text(candidate["prompt_text"], "@frozen/prompt.txt")
                if freeze
                else await self.thaw_text(candidate["prompt_text"])
            )
        source = candidate.get("recipe_source")
        if source is not None:
            source["content"] = (
                await self.freeze_text(source["content"], source["path"])
                if freeze
                else await self.thaw_text(source["content"])
            )
        if value.get("messages") is not None:
            await self.message_units(value["messages"], freeze=freeze)

    async def preparation_units(
        self, value: dict[str, Any], kind: str, *, freeze: bool
    ) -> None:
        if kind == "datamodel":
            await self.modelling_units(value, freeze=freeze)
        elif kind == "extraction":
            await self.extraction_units(value, freeze=freeze)
        else:
            for key in ("messages", "finish"):
                if key in value:
                    await self.message_units(value[key], freeze=freeze)

    async def store(self, prepared: PreparedWork) -> StoredPreparedWork:
        # The import avoids coupling pure item schemas to executable workflow imports.
        from .prepared import prepared_payload, prepared_run

        payload = prepared_payload(prepared)
        prepared = prepared_run(payload)
        kind = payload.get("kind", "annotation")
        identity = self.identity(prepared, payload)
        await self.preparation_units(payload, kind, freeze=True)
        reference = await self.freeze_text(
            json.dumps(payload, ensure_ascii=False), "@frozen/preparation.json"
        )
        return STORED_PREPARATION.validate_json(
            json.dumps({**identity, "payload": reference})
        )

    @staticmethod
    def identity(prepared: PreparedWork, payload: dict[str, Any]) -> dict[str, Any]:
        kind = payload.get("kind", "annotation")
        identity: dict[str, Any] = {
            "kind": kind,
            "input_sha256": (
                json_sha256(payload)
                if kind == "annotation"
                else payload.get("input_sha256")
            ),
        }
        if kind != "extraction":
            identity.update(
                prompt_source=payload["prompt_source"],
                prompt_sha256=payload["prompt_sha256"],
            )
        else:
            candidate = payload["candidate"]
            source = candidate.get("recipe_source")
            recipe = (
                (
                    {key: source[key] for key in ("repository", "commit_sha", "path")}
                    | {"sha256": candidate["recipe_sha256"]}
                )
                if source
                else None
            )
            from ..extraction.prepared import PreparedExtractionRun

            assert isinstance(prepared, PreparedExtractionRun)
            identity["input_sha256"] = prepared.input_sha256
            identity.update(
                candidate={
                    "candidate_sha256": candidate["candidate_sha256"],
                    **(
                        {"prompt_source": candidate["prompt_source"]}
                        if "prompt_source" in candidate
                        else {}
                    ),
                    **({"recipe_source": recipe} if recipe else {}),
                },
                source={
                    key: payload["source"][key] for key in ("source_id", "document")
                },
            )
        return identity

    async def load(self, stored: StoredPreparedWork) -> PreparedWork:
        from .prepared import prepared_run

        with stored_data_errors():
            payload = json.loads(
                await self.thaw_text(stored.payload.model_dump(mode="json"))
            )
            await self.preparation_units(payload, stored.kind, freeze=False)
            prepared = prepared_run(payload)
            identity = self.identity(prepared, payload)
            recorded = stored.model_dump(mode="json", exclude={"payload"})
            if identity != recorded:
                raise IntegrityViolation(
                    "Preparation identity metadata disagrees with its frozen payload"
                )
        return prepared
