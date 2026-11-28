"""The stored format of a host change (threads.md T-8, T-9): a host change and the settings
it goes with are one stored entry, so no crash between two writes can leave a Run on its new
host with stale settings, and no paid turn can start between them (Johannes, 26 Nov 2026,
10:50, "One stored event")."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from dmw.threads.domain.settings import ThreadBindings, ThreadSettings
from dmw.threads.domain.values import ThreadsModel


class CarriedSettings(ThreadsModel):
    """The new host's complete settings and bindings, stored in the host change itself."""

    settings: ThreadSettings
    bindings: ThreadBindings


class CarriesSettings(ThreadsModel):
    """A host change that may carry the settings it goes with: one stored event, so no
    crash between two writes can leave a Run on its new host with stale settings, and no
    paid turn can start between them (Johannes, 26 Nov 10:50, "One stored event").

    `format` 1 is the host change alone: every entry stored before, read as written, with
    no migration. `format` 2 carries `settings`, which take effect with the host change."""

    format: Literal[1, 2] = Field(default=1, exclude_if=lambda value: value == 1)
    settings: CarriedSettings | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def _settings_match_format(self) -> CarriesSettings:
        if (self.settings is None) != (self.format == 1):
            msg = "A host change carries settings exactly in format 2."
            raise ValueError(msg)
        return self
