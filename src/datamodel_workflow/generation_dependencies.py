from __future__ import annotations

import json
import logging
from functools import lru_cache
from importlib import metadata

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
    *, include_ner: bool = False, include_opa: bool = False
) -> dict[str, str]:
    dependency: dict[str, str] = {}

    if include_ner:
        ner_commit = _get_installed_vcs_commit("ner")
        if ner_commit:
            dependency["ner_commit"] = ner_commit

    if include_opa:
        opa_commit = _get_installed_vcs_commit("opa")
        if opa_commit:
            dependency["opa_commit"] = opa_commit

    return dependency


def build_annotation_dependency() -> dict[str, str]:
    return build_generation_dependency(include_ner=True)


def build_ontology_dependency() -> dict[str, str]:
    return build_generation_dependency(include_ner=True, include_opa=True)
