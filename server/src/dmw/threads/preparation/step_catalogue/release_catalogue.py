"""The built-in tools of the Workflow "Release the knowledge data" (ADR-0026-D1 and D2, slice
3b): the effects that follow a person's confirmed release request. Module D makes the release
and publishes it; the tools only run its services as the person who confirmed."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from dmw.content.public.process import BuiltinToolRef, ModelUse, ToolInput, ToolInterface, ValueKind
from dmw.threads.domain.path_types import RunPermission

RELEASE_DATASET: Final = BuiltinToolRef(name="release_dataset", version=1)
EXPORT_RELEASE: Final = BuiltinToolRef(name="export_release", version=1)
CONFIRMED_REQUEST_INPUT: Final = "request"
MADE_RELEASE_INPUT: Final = "release"
RELEASE_OUTPUT: Final = "release"
PUBLICATION_OUTPUT: Final = "publication"
NOT_ASKED_TO_PUBLISH: Final = "not asked to go to ResearchSpace"
"""Ends the export step's text when the request kept the release in DMW."""


def publication_status(text: str) -> str:
    """The export step's outcome for its call line: `published`, or `skipped` when the
    request did not ask for ResearchSpace."""
    return "skipped" if text.endswith(f"{NOT_ASKED_TO_PUBLISH}.") else "published"


_CONFIRMED_REQUEST: Final = ToolInput(
    accepts=(ValueKind.RELEASE_REQUEST,),
    required=True,
    description=(
        "The release request a person confirmed in the review step before it: the release is "
        "made, and published, as that person."
    ),
)

RELEASE_TOOLS: Final = MappingProxyType(
    {
        RELEASE_DATASET: ToolInterface(
            inputs=MappingProxyType({CONFIRMED_REQUEST_INPUT: _CONFIRMED_REQUEST}),
            parameters=MappingProxyType({}),
            outputs=MappingProxyType({RELEASE_OUTPUT: ValueKind.RELEASE}),
            model_use=ModelUse.NONE,
            limits=None,
        ),
        EXPORT_RELEASE: ToolInterface(
            inputs=MappingProxyType(
                {
                    CONFIRMED_REQUEST_INPUT: _CONFIRMED_REQUEST,
                    MADE_RELEASE_INPUT: ToolInput(
                        accepts=(ValueKind.RELEASE,),
                        required=True,
                        description="The release the release step made from that request.",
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

RELEASE_PERMISSIONS: Final = MappingProxyType(
    {
        RELEASE_DATASET: RunPermission.MAKE_RELEASE,
        EXPORT_RELEASE: RunPermission.MAKE_RELEASE,
    }
)

RELEASE_DESCRIPTIONS: Final = MappingProxyType(
    {
        RELEASE_DATASET: "Release the accepted results a person confirmed, after module D checks "
        "the release as a whole: the project's first release creates its dataset, later ones "
        "are its next versions (knowledge-data.md K-12).",
        EXPORT_RELEASE: "Publish the release to the installation's ResearchSpace if the request "
        "asked for it, as the person who confirmed it; otherwise say that it stays unpublished.",
    }
)
