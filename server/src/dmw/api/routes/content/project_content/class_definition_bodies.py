"""A class's definition as nested class expressions, as a review shows it before and after."""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.api.routes.content.project_content.ontology_bodies import TermLabelBody
from dmw.content.public.project import ClassAxiom, ExpressionKind

if TYPE_CHECKING:
    from dmw.content.public.project import ClassDefinition, ClassExpression, DefinitionChange


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ClassExpressionBody(_Body):
    kind: ExpressionKind = Field(
        description="`unreadable`: a part DMW can't put into words (shown as not readable)."
    )
    iri: str | None = Field(description="For `named`: a class or an individual.")
    text: str | None = Field(description="For `literal`: its text as written.")
    language: str | None = Field(description="For a `literal` in a language: its tag.")
    datatype: str | None = Field(
        description="For a typed `literal`: its datatype, other than a plain or language string's."
    )
    on_property: str | None = Field(description="For a restriction.")
    cardinality: int | None = Field(description="For `min`, `max` and `exactly`.")
    operands: list[ClassExpressionBody] = Field(
        description="The parts of `and`, `or`, `one_of`; the one of `not`; a restriction's filler."
    )

    @classmethod
    def of(cls, expression: ClassExpression) -> Self:
        return cls(
            kind=expression.kind,
            iri=expression.iri,
            text=expression.text,
            language=expression.language,
            datatype=expression.datatype,
            on_property=expression.on_property,
            cardinality=expression.cardinality,
            operands=[cls.of(operand) for operand in expression.operands],
        )


class DefinitionStatementBody(_Body):
    axiom: ClassAxiom
    expression: ClassExpressionBody


class ClassDefinitionBody(_Body):
    statements: list[DefinitionStatementBody]
    labels: dict[str, list[TermLabelBody]] = Field(
        description="The labels of every term the statements name, by IRI."
    )

    @classmethod
    def of(cls, definition: ClassDefinition | None) -> Self | None:
        if definition is None:
            return None
        return cls(
            statements=[
                DefinitionStatementBody(
                    axiom=statement.axiom,
                    expression=ClassExpressionBody.of(statement.expression),
                )
                for statement in definition.statements
            ],
            labels={
                iri: [TermLabelBody(text=label.text, language=label.language) for label in labels]
                for iri, labels in definition.labels.items()
            },
        )


class DefinitionChangeBody(_Body):
    before: ClassDefinitionBody | None = Field(description="Null: no axioms at the base.")
    after: ClassDefinitionBody | None = Field(description="Null: no axioms at the head.")

    @classmethod
    def of(cls, change: DefinitionChange) -> Self:
        return cls(
            before=ClassDefinitionBody.of(change.before),
            after=ClassDefinitionBody.of(change.after),
        )
