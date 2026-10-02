"""A failed annotation accounting names the exact IDs a correction must use."""

from datamodel_workflow.annotation.models import AnnotationDraft, AnnotationEntity
from datamodel_workflow.steps.kinds.plan import annotation_ids, coverage_message


def test_coverage_message_names_expected_missing_unknown_and_repeated_ids():
    person = AnnotationEntity(type="Person", value="Petrus")
    draft = AnnotationDraft(header=(person, person), subentries=((person,),))
    expected = annotation_ids(draft)
    assert expected == ("header.entity_1", "header.entity_2", "subentry_1.entity_1")
    # A model counting from zero, as a real one did.
    message = coverage_message(
        expected, ("header.entity_0", "header.entity_1", "header.entity_1")
    )
    assert "expected: header.entity_1, header.entity_2, subentry_1.entity_1" in message
    assert "missing: header.entity_2, subentry_1.entity_1" in message
    assert "unknown: header.entity_0" in message
    assert "repeated: header.entity_1" in message
