"""Response bodies of a change set's term alignments (checks.md TA-6): each term it adds,
its mappings with the reference concept beside it, and its recorded evidence."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.api.routes.content.project_content.ontology_bodies import TermCardBody

if TYPE_CHECKING:
    from dmw.content.public.reviews import TermAlignment, TermMapping, TriggerEvidence
    from dmw.content.public.services import ChangeSetAlignments


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ReferenceConceptBody(_Body):
    vocabulary: str = Field(description="The bound reference vocabulary that declares it.")
    term: TermCardBody


class TermMappingBody(_Body):
    relation: str = Field(description="`exactMatch`, `closeMatch`, `broadMatch` or `narrowMatch`.")
    target: str
    concept: ReferenceConceptBody | None = Field(
        description="The reference concept; null if no bound vocabulary declares the target."
    )

    @classmethod
    def of(cls, mapping: TermMapping) -> Self:
        concept = mapping.concept
        return cls(
            relation=mapping.relation,
            target=mapping.target,
            concept=(
                None
                if concept is None
                else ReferenceConceptBody(
                    vocabulary=concept.vocabulary, term=TermCardBody.of(concept.term)
                )
            ),
        )


class TriggerEvidenceBody(_Body):
    property: str
    form: str
    language: str | None
    attested_in: list[str] = Field(description="Segment references; empty if none is recorded.")

    @classmethod
    def of(cls, trigger: TriggerEvidence) -> Self:
        return cls(
            property=trigger.property,
            form=trigger.form,
            language=trigger.language,
            attested_in=list(trigger.attested_in),
        )


class TermAlignmentBody(_Body):
    term: TermCardBody
    mappings: list[TermMappingBody]
    no_reference_match: str | None
    parent_difference: str | None
    triggers: list[TriggerEvidenceBody]

    @classmethod
    def of(cls, alignment: TermAlignment) -> Self:
        return cls(
            term=TermCardBody.of(alignment.term),
            mappings=[TermMappingBody.of(mapping) for mapping in alignment.mappings],
            no_reference_match=alignment.no_reference_match,
            parent_difference=alignment.parent_difference,
            triggers=[TriggerEvidenceBody.of(trigger) for trigger in alignment.triggers],
        )


class ChangeSetAlignmentsBody(_Body):
    base: str
    head: str
    vocabularies: list[str] = Field(description="The reference vocabularies the project binds.")
    problems: list[str] = Field(description="Bound vocabularies that could not be read.")
    alignments: list[TermAlignmentBody] = Field(
        description="Every class and property the change set adds."
    )

    @classmethod
    def of(cls, alignments: ChangeSetAlignments) -> Self:
        return cls(
            base=str(alignments.base),
            head=str(alignments.head),
            vocabularies=list(alignments.vocabularies),
            problems=list(alignments.problems),
            alignments=[TermAlignmentBody.of(alignment) for alignment in alignments.alignments],
        )
