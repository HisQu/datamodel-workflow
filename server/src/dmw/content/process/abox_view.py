"""How a project's instance data is laid out on screen, as data (abox-view.md AB-5): an
`artifact` of schema `dmw-abox-view/1` (`application/json`), which the project binds to the role
`abox_view` (PG-5), for example:

    {"evidence": {"classes": ["https://example.invalid/terms#Mention"],
                  "properties": ["https://example.invalid/terms#status"]}}

`evidence` names the layer that anchors a statement in its text rather than saying what the
text says: an individual of one of `classes`, or of a class under one by the data model's
parents, and a row of one of `properties`. The web app's `layOutStatement` folds that layer
under the statement; a project that binds no profile sees every row, as before. DMW names no
project's classes: each project writes its own profile.

Pure: the model and the rules on its values.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated, Final, Literal, Self

from pydantic import Field, StringConstraints, model_validator

from dmw.content.ontology.model_graph import RDFS_SUBCLASS_OF
from dmw.content.process.definition_values import DefinitionModel, is_unset
from dmw.content.process.label_lists import AbsoluteIri
from dmw.content.process.translations import LanguageTag
from dmw.content.process.vocabulary_types import ancestors
from dmw.content.rdf.terms import Iri

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.content.ontology.model_graph import ModelGraph

ABOX_VIEW_SCHEMA: Final = "dmw-abox-view/1"
ABOX_VIEW_ROLE: Final = "abox_view"
"""The role a project binds its document view to (PG-5); unbound, documents read generically."""
MAXIMUM_EVIDENCE_TERMS: Final = 50

type TermRole = Literal["class", "property"]


@dataclass(frozen=True, slots=True)
class NamedTerm:
    """A term a view names in `field` (such as `dates.year`), as a class or a property;
    `place` is the field without list positions, which stays when a list is reordered."""

    field: str
    place: str
    iri: str
    role: TermRole


"""Classes, and properties, a profile names: a few layers of a data model, not its terms."""


class EvidenceLayer(DefinitionModel):
    classes: tuple[AbsoluteIri, ...] = Field(default=(), max_length=MAXIMUM_EVIDENCE_TERMS)
    properties: tuple[AbsoluteIri, ...] = Field(default=(), max_length=MAXIMUM_EVIDENCE_TERMS)

    @model_validator(mode="after")
    def _names_each_term_once_and_some(self) -> Self:
        if not self.classes and not self.properties:
            message = "the evidence layer names no class and no property"
            raise ValueError(message)
        for terms in (self.classes, self.properties):
            if len(set(terms)) != len(terms):
                message = "the evidence layer names a term twice"
                raise ValueError(message)
        return self


MAXIMUM_ENTITY_GROUPS: Final = 20
MAXIMUM_TITLE_LANGUAGES: Final = 10


class GroupTitle(DefinitionModel):
    language: LanguageTag
    text: str = Field(min_length=1, max_length=80)


class RoleWord(DefinitionModel):
    """The words for a role the data gives as an individual rather than a role term, in an event
    of class `event`: "as <words> <the role's name>", such as "as previous holder of" a benefice
    in a vacancy. One text per language."""

    event: AbsoluteIri
    role_class: AbsoluteIri
    words: tuple[GroupTitle, ...] = Field(min_length=1, max_length=MAXIMUM_TITLE_LANGUAGES)

    @model_validator(mode="after")
    def _words_each_language_once(self) -> Self:
        languages = [word.language for word in self.words]
        if len(set(languages)) != len(languages):
            message = "a role word has two texts in one language"
            raise ValueError(message)
        return self


class RoleWords(DefinitionModel):
    """Built provisionally, awaiting acceptance (Johannes, 4 Nov 16:37-16:39): the words belong
    to the data model, as labels of its role terms; until it has them, a project's profile words
    a role the data gives as an individual, and `interim` says so in the profile itself."""

    interim: str = Field(min_length=1, max_length=200)
    words: tuple[RoleWord, ...] = Field(min_length=1, max_length=MAXIMUM_ENTITY_GROUPS)

    @model_validator(mode="after")
    def _words_each_event_and_role_class_once(self) -> Self:
        pairs = [(word.event, word.role_class) for word in self.words]
        if len(set(pairs)) != len(pairs):
            message = "role words name an event and role class twice"
            raise ValueError(message)
        return self


class Participation(DefinitionModel):
    """Who takes part in what a statement says, in which role: read as one line, "actor as role".
    `role_words` words a role given as an individual, for now (`RoleWords`)."""

    property: AbsoluteIri
    actor: AbsoluteIri
    role: AbsoluteIri
    role_words: RoleWords | None = None


class StatusMark(DefinitionModel):
    """A statement's review status on its card: the term the data gives it by `property`, shown at
    the card's head unless it is one of `unmarked` (such as a project's candidate status). The view
    shows what the data holds; it derives no status."""

    property: AbsoluteIri
    unmarked: tuple[AbsoluteIri, ...] = Field(default=(), max_length=MAXIMUM_EVIDENCE_TERMS)


class StatementCard(DefinitionModel):
    """How one statement reads (Daniel's statement card): `content` names the properties by which
    a statement says what it is about, an event or a state, whose class is the statement's kind;
    `participation` reads its participants as "actor as role". `essentials` names the properties
    of what it is about that show at the Essentials level beside its participants and links; without
    it every row shows there. `clause` is the property by which what it is about names a clause
    that a passage of the text reads as a whole: that passage is marked as the clause of this
    statement, and the statements drawn from it link to it as their part (document-view.md).
    `status` marks its review status (`StatusMark`)."""

    content: tuple[AbsoluteIri, ...] = Field(min_length=1, max_length=MAXIMUM_EVIDENCE_TERMS)
    participation: Participation | None = None
    essentials: tuple[AbsoluteIri, ...] | None = Field(
        default=None, max_length=MAXIMUM_EVIDENCE_TERMS, exclude_if=is_unset
    )
    clause: AbsoluteIri | None = Field(default=None, exclude_if=is_unset)
    status: StatusMark | None = Field(default=None, exclude_if=is_unset)

    @model_validator(mode="after")
    def _names_each_content_property_once(self) -> Self:
        if len(set(self.content)) != len(self.content):
            message = "the statement card names a content property twice"
            raise ValueError(message)
        return self


Colour = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]
"""A colour a project gives a family of marks, as `#rrggbb`."""
NameNote = Annotated[str, StringConstraints(min_length=1, max_length=40, pattern=r"^[^()\r\n]+$")]
"""A word that marks a name's closing parenthesis as bookkeeping; plain words, no pattern."""


class Family(DefinitionModel):
    """A family of statement kinds that share one colour (Daniel's viewer: events in one, states
    in another): a statement about an individual of `classes`, or of a class under one, and a
    clause of one, are marked in `colour`. The first family that fits counts."""

    classes: tuple[AbsoluteIri, ...] = Field(min_length=1, max_length=MAXIMUM_EVIDENCE_TERMS)
    colour: Colour


class EntityGroup(DefinitionModel):
    """A group of the cards of persons, places and the like after the texts (Daniel's viewer):
    the individuals of `classes`, or of a class under one, under `title` in the reader's
    language."""

    classes: tuple[AbsoluteIri, ...] = Field(min_length=1, max_length=MAXIMUM_EVIDENCE_TERMS)
    title: tuple[GroupTitle, ...] = Field(default=(), max_length=MAXIMUM_TITLE_LANGUAGES)
    colour: Colour | None = Field(default=None, exclude_if=is_unset)
    """Its mentions' marks and its cards' edge; without, DMW's own."""

    @model_validator(mode="after")
    def _names_each_class_and_language_once(self) -> Self:
        if len(set(self.classes)) != len(self.classes):
            message = "an entity group names a class twice"
            raise ValueError(message)
        languages = [title.language for title in self.title]
        if len(set(languages)) != len(languages):
            message = "an entity group has two titles in one language"
            raise ValueError(message)
        return self


class Conclusions(DefinitionModel):
    """Statements concluded from others (Daniel's *erschlossen*): a row of `premises` names what
    another statement says."""

    premises: AbsoluteIri


class TextFacts(DefinitionModel):
    """What heads each text of a document (Daniel's viewer): an individual of `classes` described
    in a part's statements is that part's text; its `date` and `archive` rows are its date and
    its archive reference. An individual of `document` is the whole document, such as a vita: its
    name heads the page."""

    classes: tuple[AbsoluteIri, ...] = Field(min_length=1, max_length=MAXIMUM_EVIDENCE_TERMS)
    date: tuple[AbsoluteIri, ...] = Field(default=(), max_length=MAXIMUM_EVIDENCE_TERMS)
    archive: tuple[AbsoluteIri, ...] = Field(default=(), max_length=MAXIMUM_EVIDENCE_TERMS)
    document: tuple[AbsoluteIri, ...] | None = Field(
        default=None, max_length=MAXIMUM_EVIDENCE_TERMS, exclude_if=is_unset
    )
    archive_title: tuple[GroupTitle, ...] | None = Field(
        default=None, max_length=MAXIMUM_TITLE_LANGUAGES, exclude_if=is_unset
    )
    """The archive reference's key in the reader's language ("Archiv"); without, its property's
    label."""
    citation_path: tuple[AbsoluteIri, ...] | None = Field(
        default=None, min_length=1, max_length=MAXIMUM_ENTITY_GROUPS, exclude_if=is_unset
    )
    """The properties from a text to what it cites its content by, in order (a regest's source
    citation): that individual's `date` and `archive` rows head the text too, after its own;
    without, the text's own rows only."""


class DateReading(DefinitionModel):
    """A value of one of `classes` reads as one date from its year, month and day rows, with its
    calendar's name and its original words."""

    classes: tuple[AbsoluteIri, ...] = Field(min_length=1, max_length=MAXIMUM_EVIDENCE_TERMS)
    year: AbsoluteIri
    month: AbsoluteIri | None = None
    day: AbsoluteIri | None = None
    calendar: AbsoluteIri | None = None
    expression: AbsoluteIri | None = None


class AmountReading(DefinitionModel):
    """A value of one of `classes` reads as one amount: its `value` row and its `unit`'s name."""

    classes: tuple[AbsoluteIri, ...] = Field(min_length=1, max_length=MAXIMUM_EVIDENCE_TERMS)
    value: AbsoluteIri
    unit: AbsoluteIri


class AboxView(DefinitionModel):
    evidence: EvidenceLayer
    roles: (
        dict[
            Literal["statement", "part"],
            Annotated[
                tuple[AbsoluteIri, ...], Field(min_length=1, max_length=MAXIMUM_EVIDENCE_TERMS)
            ],
        ]
        | None
    ) = Field(default=None, exclude_if=is_unset)
    """Class-only statement/part selection; wording and anchors remain in the data model."""
    statements: StatementCard | None = None
    texts: TextFacts | None = None
    dates: DateReading | None = None
    amounts: AmountReading | None = None
    entities: tuple[EntityGroup, ...] = Field(default=(), max_length=MAXIMUM_ENTITY_GROUPS)
    entity_links: tuple[AbsoluteIri, ...] = Field(default=(), max_length=MAXIMUM_ENTITY_GROUPS)
    """The properties by which an evidence individual (an attestation, an evidence set) stands
    for one entity: how a mention, or a claim that names only its evidence, reaches the entity."""
    conclusions: Conclusions | None = None
    families: tuple[Family, ...] | None = Field(
        default=None, max_length=MAXIMUM_ENTITY_GROUPS, exclude_if=is_unset
    )
    mentions: tuple[AbsoluteIri, ...] | None = Field(
        default=None, max_length=MAXIMUM_EVIDENCE_TERMS, exclude_if=is_unset
    )
    """The classes of a mention: a record of one of them gives its words to the entity it stands
    for by `entity_links`, as that entity's mark; without, a record that says nothing else does."""
    mention_path: tuple[AbsoluteIri, ...] | None = Field(
        default=None, min_length=1, max_length=MAXIMUM_ENTITY_GROUPS, exclude_if=is_unset
    )
    """The properties from a mention a claim names to the entity it stands for, in order (a
    mention's attestation, then the attestation's entity): a claim's value with that path reads as
    the entity; without, a claim's values read as written."""
    mention_successor: AbsoluteIri | None = Field(default=None, exclude_if=is_unset)
    """The property by which a mention given to another entity names its successor: a claim's
    mention is read at its last successor; without, each mention is read as written."""
    word_links: tuple[AbsoluteIri, ...] | None = Field(
        default=None, max_length=MAXIMUM_ENTITY_GROUPS, exclude_if=is_unset
    )
    """Of `entity_links`, those that say whose words a record carries (an attestation's entity),
    as against those that only tie evidence to a claim (an evidence set's): a record of evidence
    alone gives its words through these only; without, such a record gives none."""
    kind_properties: tuple[AbsoluteIri, ...] | None = Field(
        default=None, max_length=MAXIMUM_ENTITY_GROUPS, exclude_if=is_unset
    )
    """The properties that state an individual's kind besides its classes (the kind a source
    claims for a record of an entity): where the data states one, the stated kinds are what the
    view reads as its classes (groups, colours, role words, evidence, its kind's name) in place of
    its types, and no rows; without, its classes alone."""
    entity_layer: tuple[GroupTitle, ...] | None = Field(
        default=None, max_length=MAXIMUM_TITLE_LANGUAGES, exclude_if=is_unset
    )
    """The project's name for the layer of entity marks, its switch's label in the reader's
    language ("Entitätsannotation"); without, DMW's own word."""
    name_notes: tuple[NameNote, ...] | None = Field(
        default=None, max_length=MAXIMUM_TITLE_LANGUAGES, exclude_if=is_unset
    )
    """Words that mark a closing parenthesis of a recorded name as the project's own bookkeeping,
    such as "(proxy, vita …)": the reader shows the name without it."""

    def classify(
        self, class_iris: Iterable[str], ontology: ModelGraph
    ) -> frozenset[Literal["statement", "part"]]:
        """Roles of these classes or their transitive superclasses; labels play no part."""
        parents: dict[str, tuple[str, ...]] = {}
        for triple in ontology.triples:
            if (
                triple.predicate == RDFS_SUBCLASS_OF
                and isinstance(triple.subject, Iri)
                and isinstance(triple.object, Iri)
            ):
                child = triple.subject.value
                parents[child] = (*parents.get(child, ()), triple.object.value)
        reached = set(class_iris)
        for iri in tuple(reached):
            reached.update(ancestors(iri, parents))
        return frozenset(
            role for role, classes in (self.roles or {}).items() if reached.intersection(classes)
        )

    def named_terms(self) -> tuple[NamedTerm, ...]:
        """Each term the view names, with its field and whether the field names a class or a
        property: what the data model the view is read with must declare (document-view.md)."""
        named: list[NamedTerm] = []

        def listed(field: str, role: TermRole, iris: Iterable[str], at: str = "") -> None:
            named.extend(
                NamedTerm(f"{field}.{index}{at}", f"{field}{at}", iri, role)
                for index, iri in enumerate(iris)
            )

        def single(field: str, role: TermRole, /, **iris: str | None) -> None:
            named.extend(
                NamedTerm(f"{field}.{name}", f"{field}.{name}", iri, role)
                for name, iri in iris.items()
                if iri is not None
            )

        listed("evidence.classes", "class", self.evidence.classes)
        listed("evidence.properties", "property", self.evidence.properties)
        for role, classes in (self.roles or {}).items():
            listed(f"roles.{role}", "class", classes)
        card = self.statements
        if card is not None:
            listed("statements.content", "property", card.content)
            taking = card.participation
            if taking is not None:
                single(
                    "statements.participation",
                    "property",
                    property=taking.property,
                    actor=taking.actor,
                    role=taking.role,
                )
                words = () if taking.role_words is None else taking.role_words.words
                field = "statements.participation.role_words.words"
                listed(field, "class", (word.event for word in words), ".event")
                listed(field, "class", (word.role_class for word in words), ".role_class")
            listed("statements.essentials", "property", card.essentials or ())
            single("statements", "property", clause=card.clause)
            if card.status is not None:
                # Its unmarked statuses are individuals, which this check does not resolve.
                single("statements.status", "property", property=card.status.property)
        for index, family in enumerate(self.families or ()):
            named.extend(
                NamedTerm(f"families.{index}.classes.{at}", "families.classes", iri, "class")
                for at, iri in enumerate(family.classes)
            )
        for index, group in enumerate(self.entities):
            named.extend(
                NamedTerm(f"entities.{index}.classes.{at}", "entities.classes", iri, "class")
                for at, iri in enumerate(group.classes)
            )
        listed("entity_links", "property", self.entity_links)
        listed("mentions", "class", self.mentions or ())
        listed("mention_path", "property", self.mention_path or ())
        successor = self.mention_successor
        listed("mention_successor", "property", () if successor is None else (successor,))
        listed("word_links", "property", self.word_links or ())
        listed("kind_properties", "property", self.kind_properties or ())
        if self.conclusions is not None:
            single("conclusions", "property", premises=self.conclusions.premises)
        if self.texts is not None:
            listed("texts.classes", "class", self.texts.classes)
            listed("texts.date", "property", self.texts.date)
            listed("texts.archive", "property", self.texts.archive)
            listed("texts.citation_path", "property", self.texts.citation_path or ())
            listed("texts.document", "class", self.texts.document or ())
        if (dates := self.dates) is not None:
            listed("dates.classes", "class", dates.classes)
            single(
                "dates",
                "property",
                year=dates.year,
                month=dates.month,
                day=dates.day,
                calendar=dates.calendar,
                expression=dates.expression,
            )
        if (amounts := self.amounts) is not None:
            listed("amounts.classes", "class", amounts.classes)
            single("amounts", "property", value=amounts.value, unit=amounts.unit)
        return tuple(named)

    @model_validator(mode="after")
    def _puts_each_class_in_one_group(self) -> Self:
        grouped = [iri for group in self.entities for iri in group.classes]
        if len(set(grouped)) != len(grouped):
            message = "a class belongs to two entity groups"
            raise ValueError(message)
        if len(set(self.entity_links)) != len(self.entity_links):
            message = "the entity links name a property twice"
            raise ValueError(message)
        if not set(self.word_links or ()) <= set(self.entity_links):
            message = "a word link is not one of the entity links"
            raise ValueError(message)
        return self
