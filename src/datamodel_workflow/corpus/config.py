"""Installation-owned corpus access and resource limits; no credential storage."""

from pydantic import BaseModel, ConfigDict, Field

from ..text_references import ReferenceId


class CorpusPolicy(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    # None follows the installation's authenticated-reader/approved-editor roles.
    # An explicit empty list denies access. These grants are not caller supplied.
    read_user_ids: tuple[ReferenceId, ...] | None = None
    edit_user_ids: tuple[ReferenceId, ...] | None = None
    max_characters: int = Field(default=200_000, ge=1, le=200_000)
    max_sections: int = Field(default=1000, ge=1, le=1000)

    def allows_read(self, user_id: str) -> bool:
        return bool(user_id) and (
            self.read_user_ids is None or user_id in self.read_user_ids
        )

    def allows_edit(self, user_id: str) -> bool:
        return self.allows_read(user_id) and (
            self.edit_user_ids is None or user_id in self.edit_user_ids
        )
