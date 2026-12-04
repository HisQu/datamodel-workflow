"""The attached-data filters name the DMW process ontology's terms (F88: "mapped with the
DMW internal Ontology"); the ontology, not the code, orders the kinds."""

from __future__ import annotations

import pytest

from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.public.corpus import AttachedKind, AttachedState, LabelRef
from dmw.content.search.attached import DEVELOPMENT_ORDER
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId


def test_the_ontology_orders_the_kinds_and_names_the_states() -> None:
    assert DMWP.development_stages == {"Annotation": 1, "ExtractionResult": 2}
    assert DEVELOPMENT_ORDER == (AttachedKind.EXTRACTION_RESULT, AttachedKind.ANNOTATION)
    assert {state.iri for state in AttachedState} == {DMWP.term("Accepted"), DMWP.term("Proposed")}


def test_a_kind_is_named_by_its_ontology_class_only() -> None:
    assert AttachedKind.of_iri(DMWP.term("Annotation").value) is AttachedKind.ANNOTATION
    with pytest.raises(DmwError) as refused:
        AttachedKind.of_iri(DMWP.term("Document").value)
    assert refused.value.code is ErrorCode.INVALID_VALUE


def test_a_label_is_named_by_its_list_and_key() -> None:
    label = LabelRef(ItemId.generate(), "person")
    assert LabelRef.parse(str(label)) == label
    with pytest.raises(DmwError):
        LabelRef.parse("person")
