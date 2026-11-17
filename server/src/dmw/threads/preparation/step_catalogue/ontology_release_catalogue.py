"""The built-in tool of the Workflow "Release an ontology module" (V14; ADR-0037 D8, built
provisionally, awaiting acceptance): publishing the release a person confirmed. Module B
makes the release's files at the Thread's model version, module A writes them; the tool only
runs them as the person who confirmed."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from dmw.content.public.process import BuiltinToolRef, ModelUse, ToolInput, ToolInterface, ValueKind
from dmw.threads.domain.path_types import RunPermission

PUBLISH_ONTOLOGY_RELEASE: Final = BuiltinToolRef(name="publish_ontology_release", version=1)
CONFIRMED_DOCUMENTATION_INPUT: Final = "documentation"
RELEASED_MODULE_INPUT: Final = "module"
PUBLICATION_TARGET_INPUT: Final = "target"
PUBLICATION_OUTPUT: Final = "publication"
DRY_RUN_MARK: Final = "**Dry run**"
"""Starts the publish step's text when the target is a dry run."""


def ontology_publication_status(text: str) -> str:
    """The publish step's outcome for its call line: `dry run` or `draft opened`."""
    return "dry run" if text.startswith(DRY_RUN_MARK) else "draft opened"


ONTOLOGY_RELEASE_TOOLS: Final = MappingProxyType(
    {
        PUBLISH_ONTOLOGY_RELEASE: ToolInterface(
            inputs=MappingProxyType(
                {
                    CONFIRMED_DOCUMENTATION_INPUT: ToolInput(
                        accepts=(ValueKind.HTML_PAGE,),
                        required=True,
                        description=(
                            "The documentation a person who may make releases confirmed in "
                            "the review step before it: the release is published as that "
                            "person, with that page."
                        ),
                    ),
                    RELEASED_MODULE_INPUT: ToolInput(
                        accepts=(ValueKind.ITEM,),
                        required=True,
                        description="The ontology module at the Thread's model version.",
                    ),
                    PUBLICATION_TARGET_INPUT: ToolInput(
                        accepts=(ValueKind.ITEM,),
                        required=True,
                        description=(
                            "Where the release goes: the project's dmw-ontology-publication/1 "
                            "artifact."
                        ),
                    ),
                }
            ),
            parameters=MappingProxyType({}),
            outputs=MappingProxyType({PUBLICATION_OUTPUT: ValueKind.TEXT}),
            model_use=ModelUse.NONE,
            limits=None,
        ),
    }
)

ONTOLOGY_RELEASE_PERMISSIONS: Final = MappingProxyType(
    {PUBLISH_ONTOLOGY_RELEASE: RunPermission.MAKE_RELEASE}
)

ONTOLOGY_RELEASE_DESCRIPTIONS: Final = MappingProxyType(
    {
        PUBLISH_ONTOLOGY_RELEASE: "Publish the confirmed release of an ontology module: its "
        "base, full and main artefacts, shapes, competency questions, report and "
        "documentation, as a draft pull request on the project's publication target, or, in a "
        "dry run, as this step's output only.",
    }
)
