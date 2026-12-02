"""Seeding: load a seed's processes into a project (`dmw-seed-processes`).

A client of the HTTP API, like the web app: it signs in as a curator, imports the seed's
fictional corpus, if it has one, and proposes and merges each layer of the seed's items
as one change set, so every permission, check and review rule of the server applies.
Items keep their IDs, and definitions their exact bytes, so the versions they pin resolve
(reviews.md R-8, processes-build-plan.md WP8b). Running it again changes nothing that is
already there.

Imports only project content (to read item files) and the kernel; no module imports it.
"""

from dmw.seeding.api_client import DmwApiClient
from dmw.seeding.corpus_loading import CorpusSeedReport
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.http_wire import HttpRequest, HttpResponse, HttpTransport
from dmw.seeding.process_seed import (
    CorpusSeed,
    ExistingItemPolicy,
    ProcessSeed,
    SeedItem,
    SeedLayer,
    read_process_seed,
)
from dmw.seeding.process_seeding import LayerReport, SeedReport, seed_processes
from dmw.seeding.urllib_transport import UrllibTransport

__all__ = [
    "CorpusSeed",
    "CorpusSeedReport",
    "DmwApiClient",
    "ExistingItemPolicy",
    "HttpRequest",
    "HttpResponse",
    "HttpTransport",
    "LayerReport",
    "ProcessSeed",
    "SeedItem",
    "SeedLayer",
    "SeedReport",
    "SeedingFailedError",
    "UrllibTransport",
    "read_process_seed",
    "seed_processes",
]
