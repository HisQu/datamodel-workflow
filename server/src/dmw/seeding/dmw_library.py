"""The DMW library as the server loads it at every start (ADR-0037 D1): the seed this release
ships, into the installation's project "DMW", through the API, signed in as the installation.

The composition root (`dmw.entry_point`) reads it and hands it to the application with a
transport that answers in the server's process. Seeding stays an API client: the load passes
the change sets and merges any client's would, and adds only what is missing. Of the versions
its history records, only the last has its process graph checked (amendment 4, PRV-197).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Self

from dmw.kernel.ids import ItemId
from dmw.seeding.api_client import DMW_LIBRARY_NAME, DmwApiClient
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.library_pins import seed_bindings
from dmw.seeding.process_seed import read_process_seed
from dmw.seeding.process_seeding import seed_processes

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.seeding.http_wire import HttpTransport
    from dmw.seeding.process_seed import ProcessSeed
    from dmw.seeding.process_seeding import SeedReport


@dataclass(frozen=True, slots=True)
class ShippedDmwLibrary:
    seed: ProcessSeed
    declaring_item: ItemId
    """Its bindings artifact: whichever project holds it holds the DMW library."""
    check_every_version: bool = False
    """Check the process graph of every recorded version, for the test that proves they pass."""

    @classmethod
    def read(cls, directory: Path) -> Self:
        """The library seed in `directory`; `SeedingFailedError` if it is none."""
        seed = read_process_seed(directory)
        bindings = seed_bindings(seed)
        if bindings is None:
            message = f"The DMW library seed {directory} has no bindings artifact."
            raise SeedingFailedError(message)
        return cls(seed=seed, declaring_item=ItemId.parse(str(bindings.file.item_id)))

    def load(self, transport: HttpTransport, project_id: str) -> SeedReport:
        """Load it into the project over `transport`, which signs in as the installation."""
        api = DmwApiClient(transport)
        return seed_processes(
            api,
            self.seed,
            project_name=DMW_LIBRARY_NAME,
            user=api.signed_in_user(),
            project_id=project_id,
            only_last_version_checks_process=not self.check_every_version,
        )
