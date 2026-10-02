"""Reserved prepared-input identities; result types belong to the step registry."""

PREPARED_CQS = "prepared.cqs"

PREPARED_ANNOTATIONS = "prepared.annotations"

PREPARED_INPUT_KINDS: dict[str, str] = {
    PREPARED_CQS: "cqs",
    PREPARED_ANNOTATIONS: "annotations",
}
