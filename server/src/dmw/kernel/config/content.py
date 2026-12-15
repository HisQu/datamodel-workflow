"""Settings of project content (module B)."""

from __future__ import annotations

import pathlib
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import Field, PositiveInt, model_validator

from dmw.kernel.capability_vocabulary import (
    CapabilityDefinition,
    CapabilityValueType,
    CapabilityVocabulary,
)
from dmw.kernel.config.section import SettingsSection

type ConflictLevelName = Literal["conflict", "check", "info"]


class ConflictRuleSettings(SettingsSection):
    """The levels of the conflict check (requirements §6.10). See
    docs/components/reviews.md, R-5."""

    rules_version: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._@-]{0,99}$")
    term_removed: ConflictLevelName
    term_renamed: ConflictLevelName
    term_signature_changed: ConflictLevelName
    term_hierarchy_changed: ConflictLevelName
    term_definition_changed: ConflictLevelName
    term_other_changed: ConflictLevelName
    term_added: ConflictLevelName
    check_regressed: ConflictLevelName
    unused_term_changed: ConflictLevelName


class SearchEngine(StrEnum):
    """The engine behind DMW's one corpus search (content.md D-16)."""

    MONGODB_SEARCH = "mongodb_search"
    """MongoDB Search: `$search`, served by `mongot` beside `mongod` (needs Java)."""
    SQLITE_FTS5 = "sqlite_fts5"
    """Light mode: SQLite FTS5 files in the server, without fuzzy matching."""


class CandidateFieldAction(StrEnum):
    ADD = "add"
    REPLACE = "replace"
    SKIP = "skip"


class CandidateSettings(SettingsSection):
    """Candidate proposals: possible duplicates of new terms (curation-ui.md CU-6)."""

    proposal_threshold: float = Field(ge=0, le=1)
    review_threshold: float = Field(ge=0, le=1)
    suggest_merge_threshold: float = Field(ge=0, le=1)
    bulk_keep_threshold: float = Field(ge=0, le=1)
    structural_bonus: float = Field(ge=0, le=1)
    maximum_per_term: PositiveInt
    field_defaults: dict[str, CandidateFieldAction]
    """Field choice defaults by predicate IRI, when merging a new term into another."""
    other_fields: CandidateFieldAction
    """The default for predicates `field_defaults` does not name."""


class CapabilitySetting(SettingsSection):
    """One key of the capability vocabulary (capabilities.md CAP-5)."""

    type: CapabilityValueType
    description: str = Field(min_length=1, max_length=500)
    met_by_any: tuple[str, ...] = ()


CapabilityKeySetting = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,62}$")]


class HostingSettings(SettingsSection):
    """DMW's Git host (docs/components/content.md, ADR-0022). Built provisionally,
    awaiting acceptance."""

    git_executable: str = Field(min_length=1, max_length=500)
    """The `git` that runs `git http-backend`; a name on the PATH or a full path."""
    maximum_push_bytes: PositiveInt
    """Largest push request; a bigger one is refused before Git sees it."""
    maximum_command_bytes: PositiveInt
    """Largest list of ref commands opening a push."""
    request_timeout_seconds: PositiveInt
    """Longest a clone, fetch or push may run."""
    allow_local_mirrors: bool
    """Whether a mirror's upstream may be a local path or file:// address. Tests only."""
    mirror_check_interval_seconds: PositiveInt
    """How often the server looks for mirrors whose interval has passed."""
    upstream_follow_interval_seconds: Annotated[int, Field(ge=0)]
    """How often the server reads the branch or tag each project's pinned upstream modules
    follow and proposes a newer commit for review; 0: never."""
    mirror_fetch_deadline_seconds: PositiveInt
    """Longest one fetch of an upstream may run; then its `git` is killed and nothing it
    brought is kept."""
    mirror_fetch_stall_seconds: PositiveInt
    """Longest an upstream may send (next to) nothing during a fetch; then the fetch stops."""
    token_lifetime_hours: PositiveInt
    """How long a Git token for a connector or a person works."""
    maximum_source_version_bytes: PositiveInt
    """Most bytes a tool input of kind `source_version` may select from one commit."""
    maximum_upload_bytes: PositiveInt
    """Largest local folder upload; streamed to disk and refused past this size."""
    upload_staging_bytes: PositiveInt
    """All local folder uploads being received at once, staged on disk together."""
    maximum_active_uploads: PositiveInt
    """Local folder uploads received at once; one more is refused before it is staged."""
    upload_receive_deadline_seconds: PositiveInt
    """Longest one upload's body may take to arrive; then it is refused and its file removed."""
    minimum_free_disk_bytes: int = Field(ge=0)
    """Free space the installation's data volume keeps (`DataVolume`), which other apps
    share: an upload that would go below it is refused before anything is written, and
    below it no new accounts, members' projects or imports are taken on."""
    maximum_upload_folders: PositiveInt
    """Folders one upload may hold."""
    maximum_upload_path_segments: PositiveInt
    """All path components of one upload's files together; bounds its tree writes."""


class ContentSettings(SettingsSection):
    """Project content (module B). See docs/components/content.md and reviews.md,
    Configuration."""

    repositories_root_directory: pathlib.Path
    main_branch_name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$")
    committer_name: str = Field(min_length=1, max_length=200)
    committer_email: str = Field(min_length=3, max_length=200, pattern=r"^[^<>\s]+@[^<>\s]+$")
    synchronise_writes_to_disk: bool
    maximum_import_bytes: PositiveInt
    maximum_documents_per_import: PositiveInt
    maximum_document_characters: PositiveInt
    maximum_segment_depth: int = Field(ge=1, le=32)
    maximum_boundary_pattern_length: PositiveInt
    maximum_listed_items: PositiveInt
    maximum_item_bytes: PositiveInt
    maximum_item_triples: PositiveInt
    maximum_edits_per_commit: PositiveInt
    maximum_listed_diff_triples: PositiveInt
    maximum_prompt_characters: PositiveInt
    maximum_labels_per_list: PositiveInt
    maximum_workflow_steps: PositiveInt
    maximum_workflow_depth: int = Field(ge=1, le=8)
    maximum_tool_file_bytes: PositiveInt
    maximum_skill_description_characters: int = Field(ge=1, le=1024)
    search_engine: SearchEngine
    search_index_directory: pathlib.Path
    search_ready_timeout_seconds: PositiveInt
    maximum_search_query_characters: PositiveInt
    maximum_listed_conflict_findings: PositiveInt
    possible_duplicate_similarity: float = Field(ge=0, le=1)
    maximum_comment_characters: PositiveInt
    maximum_listed_discussion_entries: PositiveInt
    conflict_rules: ConflictRuleSettings
    candidates: CandidateSettings
    hosting: HostingSettings
    capability_vocabulary: dict[CapabilityKeySetting, CapabilitySetting]
    """The capability keys steps may require and overrides may assert (CAP-5)."""

    @model_validator(mode="after")
    def _vocabulary_alternatives_exist(self) -> Self:
        for key, setting in self.capability_vocabulary.items():
            if setting.met_by_any and setting.type is not CapabilityValueType.BOOLEAN:
                message = f"capability_vocabulary.{key}: met_by_any needs a boolean capability"
                raise ValueError(message)
            for alternative in setting.met_by_any:
                known = self.capability_vocabulary.get(alternative)
                if known is None or known.type is not CapabilityValueType.BOOLEAN:
                    message = f"capability_vocabulary.{key}: {alternative} is no boolean capability"
                    raise ValueError(message)
        return self

    def vocabulary(self) -> CapabilityVocabulary:
        return CapabilityVocabulary(
            definitions={
                key: CapabilityDefinition(
                    key=key,
                    value_type=setting.type,
                    description=setting.description,
                    met_by_any=setting.met_by_any,
                )
                for key, setting in self.capability_vocabulary.items()
            }
        )
