"""Public historical ontology file, reference and viewer reads."""

from typing import Literal

from pydantic import BaseModel

from .ontology_responses import OntologyViewerModel
from ..ontology_file_manifest import OntologyFileManifestEntry
from ..ontology_refs import OntologyRef


class OntologyManifestView(BaseModel):
    success: Literal[True]
    files: list[OntologyFileManifestEntry]


class OntologyTag(BaseModel):
    name: str
    scoped_name: str
    commit: str


class OntologyTagPage(BaseModel):
    success: Literal[True]
    tags: list[OntologyTag]


class OntologyRefChoice(BaseModel):
    ref_type: Literal["branch", "tag"]
    ref_name: str
    branch_slug: str
    branch_name: str
    base_ref_name: str | None
    latest_version: str | None = None
    version: str | None = None
    commit_sha: str | None


class OntologyRefPage(BaseModel):
    success: Literal[True]
    repo: str
    refs: list[OntologyRefChoice]


class OntologyFileContent(BaseModel):
    content: str
    path: str
    commit_sha: str | None
    blob_sha: str | None
    ttl_sha256: str


class OntologySourceFiles(BaseModel):
    ttl_raw: OntologyFileContent | None
    ttl_processed: OntologyFileContent | None


class OntologyFilesView(BaseModel):
    success: Literal[True]
    ref_type: Literal["branch", "tag", "commit"]
    ref_name: str
    base_ref_name: str | None
    files: OntologySourceFiles
    ontology_ref: OntologyRef | None


class OntologyVersionFilesView(OntologyFilesView):
    version: str
    changelog_entry: str


class OntologyViewerFile(BaseModel):
    id: str
    label: str
    filename: str
    raw_path: str
    processed_path: str
    raw_ttl: str | None
    processed_ttl_sha256: str
    blob_sha: str | None
    commit_sha: str
    model: OntologyViewerModel


class OntologyViewerView(BaseModel):
    success: Literal[True]
    version: str
    files: list[OntologyViewerFile]
    ontology_ref: OntologyRef
