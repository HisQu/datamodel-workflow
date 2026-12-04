"""The provenance mapping: which core-ontology terms the graphs use, and which ontology
version they conform to (K-3, assumption A-5). Configuration, never code: a project gives
its file through `data.knowledge.project_provenance_mapping_files`; the default is neutral."""

from __future__ import annotations

import tomllib
from importlib import resources
from pathlib import Path
from typing import Annotated, Final

from pydantic import StringConstraints, ValidationError

from dmw.data.knowledge.domain.facts import AbsoluteIri
from dmw.data.knowledge.domain.values import KnowledgeModel
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms import jcs_digest

SHIPPED_MAPPING_FILE: Final = "provenance-mapping.toml"
_SHIPPED_MAPPING_PACKAGE: Final = "dmw.data.knowledge.graphs"


class CoreOntology(KnowledgeModel):
    iri: AbsoluteIri
    version_iri: AbsoluteIri
    repository: AbsoluteIri
    branch: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    commit: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}$|^[0-9a-f]{64}$")]


class CoreTerms(KnowledgeModel):
    assertion_class: AbsoluteIri
    """What each annotation is, besides `oa:Annotation`."""
    source_property: AbsoluteIri
    """Links an annotation to the fragment of text it is about."""
    fragment_class: AbsoluteIri
    """What an annotation's target is, besides `oa:SpecificResource`."""


class ProvenanceMapping(KnowledgeModel):
    mapping_version: Annotated[
        str, StringConstraints(pattern=r"^[a-z][a-z0-9_.-]{0,62}@[1-9][0-9]{0,5}$")
    ]
    core_ontology: CoreOntology | None = None
    terms: CoreTerms

    @property
    def digest(self) -> str:
        return jcs_digest(self.model_dump(mode="json"))


def load_provenance_mapping(file: str) -> ProvenanceMapping:
    """The mapping in `file`, or the shipped one when `file` is empty."""
    if file:
        try:
            text = Path(file).read_text(encoding="utf-8")
        except OSError as error:
            raise _invalid(file, "cannot be read", error) from error
    else:
        text = (
            resources.files(_SHIPPED_MAPPING_PACKAGE)
            .joinpath(SHIPPED_MAPPING_FILE)
            .read_text(encoding="utf-8")
        )
    try:
        return ProvenanceMapping.model_validate(tomllib.loads(text))
    except (tomllib.TOMLDecodeError, ValidationError) as error:
        raise _invalid(file or SHIPPED_MAPPING_FILE, "is not a valid mapping", error) from error


def _invalid(file: str, problem: str, error: Exception) -> DmwError:
    return DmwError(
        ErrorCode.CONFIGURATION_INVALID,
        f"The provenance mapping '{file}' {problem}.",
        details={"setting": "data.knowledge.provenance_mapping_file"},
        cause=error,
    )
