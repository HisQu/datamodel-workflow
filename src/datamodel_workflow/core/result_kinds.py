"""Result names and reserved prepared-input identities; no recipe policy."""

from typing import Literal, get_args

PREPARED_CQS = "prepared.cqs"

PREPARED_ANNOTATIONS = "prepared.annotations"

SavedArtifactKind = Literal[
    "annotations",
    "cqs",
    "plan",
    "tbox",
    "abox",
    "shacl",
    "model",
    "verification",
    "assessment",
]

SAVED_ARTIFACT_KINDS = frozenset(get_args(SavedArtifactKind))


PREPARED_INPUT_KINDS: dict[str, SavedArtifactKind] = {
    PREPARED_CQS: "cqs",
    PREPARED_ANNOTATIONS: "annotations",
}
