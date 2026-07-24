from __future__ import annotations

import json
import logging
from functools import lru_cache
from importlib import metadata

from MongoDBAPI.provenance import GenerationDependency

logger = logging.getLogger(__name__)


@lru_cache(maxsize=None)
def _get_installed_vcs_commit(distribution_name: str) -> str | None:
    try:
        # returns details about the installed distribution
        distribution = metadata.distribution(distribution_name)
    except metadata.PackageNotFoundError:
        logger.warning(
            "Could not resolve installed distribution '%s' for generation dependency.",
            distribution_name,
        )
        return None

    # this is in the .dist-info dir next to the installed dependency
    direct_url = distribution.read_text("direct_url.json")
    if not direct_url:
        logger.warning(
            "Installed distribution '%s' has no direct_url.json metadata.",
            distribution_name,
        )
        return None

    try:
        payload = json.loads(direct_url)
    except json.JSONDecodeError:
        logger.warning(
            "Installed distribution '%s' has invalid direct_url.json metadata.",
            distribution_name,
        )
        return None

    vcs_info = payload.get("vcs_info")
    if not isinstance(vcs_info, dict):
        return None

    commit_id = vcs_info.get("commit_id")
    if isinstance(commit_id, str) and commit_id.strip():
        return commit_id.strip()
    return None


def build_generation_dependency(
    *,
    include_ner: bool = False,
    include_opa: bool = False,
    include_gta: bool = False,
    include_haiu: bool = False,
) -> dict[str, str]:
    """Report install-time commits for generation dependencies.

    Editable installations without VCS metadata are omitted. This keeps the
    runtime contract portable while allowing pinned installations to identify
    their exact source revisions.

    :param include_ner: Include the annotation package revision.
    :param include_opa: Include the ontology pipeline revision.
    :param include_gta: Include the provider adapter revision.
    :param include_haiu: Include the ontology retrieval revision.
    :return: Available dependency names mapped to full commit hashes.
    """
    dependency: dict[str, str] = {}

    requested_distributions = (
        ("ner", include_ner),
        ("opa", include_opa),
        ("gta", include_gta),
        ("haiu", include_haiu),
    )
    for distribution_name, included in requested_distributions:
        if not included:
            continue
        commit = _get_installed_vcs_commit(distribution_name)
        if commit:
            dependency[f"{distribution_name}_commit"] = commit

    return dependency


def build_annotation_dependency() -> dict[str, str]:
    return build_generation_dependency(include_ner=True, include_gta=True)


def build_ontology_dependency() -> dict[str, str]:
    return build_generation_dependency(
        include_ner=True,
        include_opa=True,
        include_gta=True,
        include_haiu=True,
    )


def serialize_generation_dependency(
    dependency: GenerationDependency | None,
) -> dict[str, str] | None:
    """Convert stored generation revisions to a JSON response value.

    :param dependency: Validated MongoDBAPI provenance model.
    :return: Populated revision fields, or ``None`` when unavailable.
    """
    if dependency is None:
        return None
    return dependency.model_dump(exclude_none=True)
