"""Personal workspace presentation, thread ordering and observed read revisions."""

from collections.abc import Awaitable, Callable
from typing import Annotated, Literal, Protocol, Self

from pydantic import Field, model_validator

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.scopes import ThreadScope
from .administration import ProjectConflict


class UserWorkspacePreferencesPolicy(FrozenModel):
    max_thread_references: int = Field(default=1000, ge=1, le=10000)
    max_read_markers: int = Field(default=1000, ge=1, le=10000)
    operation_history_limit: int = Field(default=32, ge=1, le=256)
    max_reference_characters: int = Field(default=500, ge=1, le=4000)
    max_search_characters: int = Field(default=200, ge=1, le=2000)
    max_page_size: int = Field(default=200, ge=1, le=1000)
    max_thread_name_characters: int = Field(default=200, ge=1, le=2000)
    max_cursor_characters: int = Field(default=8192, ge=512, le=65536)
    max_preferences_bytes: int = Field(default=65536, ge=1024, le=262144)
    max_aggregate_bytes: int = Field(default=8388608, ge=1024, le=8388608)


class DocumentPin(FrozenModel):
    view: Literal["document"] = "document"
    document_id: str
    corpus_id: str | None = Field(default=None, exclude_if=lambda value: value is None)
    source_revision: str | None = None


class OntologyPin(FrozenModel):
    view: Literal["ontology"] = "ontology"
    branch: str | None = None
    release_sha256: str | None = None
    term_iri: str | None = None
    result_reference: ArtifactRef | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def candidate_is_model(self) -> Self:
        if self.result_reference is not None and self.result_reference.kind != "model":
            raise ValueError("An ontology candidate pin requires an exact model result")
        return self


class PipelinePin(FrozenModel):
    view: Literal["pipeline"] = "pipeline"
    recipe_id: str | None = Field(
        default=None, min_length=1, exclude_if=lambda value: value is None
    )
    thread_id: str | None = None
    run_id: str | None = Field(default=None, exclude_if=lambda value: value is None)
    result_reference: ArtifactRef | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def has_target(self) -> Self:
        if self.recipe_id is not None and not self.recipe_id.strip():
            raise ValueError("A pipeline recipe identity must not be blank")
        if (
            self.recipe_id is None
            and self.thread_id is None
            and self.result_reference is None
        ):
            raise ValueError("A pipeline pin requires a recipe, thread or exact result")
        if self.run_id is not None and self.thread_id is None:
            raise ValueError("A pipeline run pin requires its thread")
        return self


class ThreadPin(FrozenModel):
    view: Literal["thread"] = "thread"
    thread_id: str | None = Field(default=None, exclude_if=lambda value: value is None)
    result_reference: ArtifactRef | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def has_target(self) -> Self:
        if self.thread_id is None and self.result_reference is None:
            raise ValueError("A thread pin requires a thread or exact result reference")
        return self


PanePin = Annotated[
    DocumentPin | OntologyPin | PipelinePin | ThreadPin, Field(discriminator="view")
]


def _reference_strings(value: object) -> tuple[str, ...]:
    """Apply the installed reference limit to nested artifact identities too."""
    if isinstance(value, str):
        return (value,)
    if isinstance(value, dict):
        return tuple(
            text for child in value.values() for text in _reference_strings(child)
        )
    if isinstance(value, (tuple, list)):
        return tuple(text for child in value for text in _reference_strings(child))
    return ()


class WorkspacePane(FrozenModel):
    view: Literal["document", "ontology", "pipeline", "thread"] = "document"
    pin: PanePin | None = None

    @model_validator(mode="after")
    def pin_matches_view(self) -> Self:
        if self.pin is not None and self.pin.view != self.view:
            raise ValueError("A pane pin must use the pane's view")
        return self


class UserWorkspacePreferences(FrozenModel):
    thread_order: tuple[str, ...] = ()
    read_revisions: dict[str, int] = Field(default_factory=dict)
    left: WorkspacePane | None = Field(default_factory=WorkspacePane)
    right: WorkspacePane | None = None
    left_fraction: float = Field(default=0.5, gt=0, lt=1, allow_inf_nan=False)
    thread_bar_fraction: float = Field(default=0.25, gt=0, lt=1, allow_inf_nan=False)
    thread_sort: Literal["date", "name", "manual"] = "date"

    @model_validator(mode="after")
    def valid_state(self) -> Self:
        if self.left is None and self.right is None:
            raise ValueError("At least one workspace pane must be open")
        if len(self.thread_order) != len(set(self.thread_order)):
            raise ValueError("Thread order must not contain duplicate identities")
        if any(revision < 0 for revision in self.read_revisions.values()):
            raise ValueError("Read revisions must be nonnegative")
        return self

    def direct_threads(self) -> tuple[str, ...]:
        identities = [*self.thread_order, *self.read_revisions]
        for pane in (self.left, self.right):
            if (
                pane is not None
                and isinstance(pane.pin, (ThreadPin, PipelinePin))
                and pane.pin.thread_id is not None
            ):
                identities.append(pane.pin.thread_id)
        return tuple(dict.fromkeys(identities))

    def result_references(self) -> tuple[ArtifactRef, ...]:
        return tuple(
            dict.fromkeys(
                pane.pin.result_reference
                for pane in (self.left, self.right)
                if pane is not None
                and isinstance(pane.pin, (ThreadPin, OntologyPin, PipelinePin))
                and pane.pin.result_reference is not None
            )
        )

    def referenced_threads(self) -> tuple[str, ...]:
        return tuple(
            dict.fromkeys(
                (
                    *self.direct_threads(),
                    *(
                        reference.origin.thread_id
                        for reference in self.result_references()
                        if reference.origin is not None
                    ),
                )
            )
        )

    def require_bounds(self, policy: UserWorkspacePreferencesPolicy) -> None:
        if len(self.model_dump_json().encode()) > policy.max_preferences_bytes:
            raise InvalidRequest(
                "Workspace preferences exceed the installed byte limit",
                code="preferences.limit",
            )
        if (
            len(self.referenced_threads()) > policy.max_thread_references
            or len(self.read_revisions) > policy.max_read_markers
        ):
            raise InvalidRequest(
                "Workspace thread preferences exceed the installed limit",
                code="preferences.limit",
            )
        strings = [*self.referenced_threads()]
        for pane in (self.left, self.right):
            if pane is not None and pane.pin is not None:
                strings.extend(_reference_strings(pane.pin.model_dump()))
        if any(
            not value.strip() or len(value) > policy.max_reference_characters
            for value in strings
        ):
            raise InvalidRequest(
                "Workspace reference is empty or too long", code="preferences.reference"
            )


class UserWorkspaceRevision(ThreadScope):
    revision: int = Field(default=0, ge=0)
    preferences: UserWorkspacePreferences = Field(
        default_factory=UserWorkspacePreferences
    )


class WorkspaceSave(FrozenModel):
    expected_revision: int = Field(ge=0)
    operation_id: str = Field(min_length=1)
    preferences: UserWorkspacePreferences


class WorkspaceOperation(FrozenModel):
    operation_id: str
    request_sha256: str
    saved: UserWorkspaceRevision


class WorkspaceAggregate(FrozenModel):
    current: UserWorkspaceRevision
    operations: tuple[WorkspaceOperation, ...] = ()

    def replay(self, command: WorkspaceSave) -> UserWorkspaceRevision | None:
        for operation in self.operations:
            if operation.operation_id == command.operation_id:
                if operation.request_sha256 != json_sha256(
                    command.model_dump(mode="json")
                ):
                    raise ProjectConflict(
                        "Operation identity was used for another request",
                        code="preferences.operation_conflict",
                    )
                return operation.saved
        return None


class UserPreferencesStore(Protocol):
    async def read(self, scope: ThreadScope) -> WorkspaceAggregate: ...
    async def save(
        self,
        current: WorkspaceAggregate,
        command: WorkspaceSave,
        saved: UserWorkspaceRevision,
    ) -> UserWorkspaceRevision: ...


class UserPreferencesService:
    def __init__(
        self,
        store: UserPreferencesStore,
        thread_revisions: Callable[
            [ThreadScope, tuple[str, ...]], Awaitable[dict[str, int]]
        ],
        policy: UserWorkspacePreferencesPolicy = UserWorkspacePreferencesPolicy(),
        *,
        check_result: Callable[[ArtifactRef, ThreadScope], Awaitable[object]],
    ) -> None:
        self.store, self.thread_revisions, self.policy = store, thread_revisions, policy
        self.check_result = check_result

    async def read(self, scope: ThreadScope) -> UserWorkspaceRevision:
        return (await self.store.read(scope)).current

    async def save(
        self, scope: ThreadScope, command: WorkspaceSave
    ) -> UserWorkspaceRevision:
        command.preferences.require_bounds(self.policy)
        if (
            not command.operation_id.strip()
            or len(command.operation_id) > self.policy.max_reference_characters
        ):
            raise InvalidRequest(
                "Preference operation identity is too long", code="preferences.limit"
            )
        current = await self.store.read(scope)
        if replay := current.replay(command):
            return replay
        if command.expected_revision != current.current.revision:
            raise ProjectConflict(
                "Workspace preferences revision changed",
                code="preferences.revision_conflict",
            )
        observed = await self.thread_revisions(
            scope, command.preferences.direct_threads()
        )
        for reference in command.preferences.result_references():
            await self.check_result(reference, scope)
        for identity, revision in command.preferences.read_revisions.items():
            if revision > observed[identity]:
                raise InvalidRequest(
                    "Read marker exceeds the observed thread revision",
                    code="preferences.future_read_revision",
                )
        markers = {}
        for identity, revision in command.preferences.read_revisions.items():
            markers[identity] = max(
                current.current.preferences.read_revisions.get(identity, 0), revision
            )
        preferences = command.preferences.model_copy(update={"read_revisions": markers})
        preferences.require_bounds(self.policy)
        saved = UserWorkspaceRevision(
            **scope.model_dump(),
            revision=current.current.revision + 1,
            preferences=preferences,
        )
        return await self.store.save(current, command, saved)
