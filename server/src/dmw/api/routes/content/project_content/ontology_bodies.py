"""Response bodies of the ontology reads: term listings, term search, term details and the
bound reference vocabularies.

Every body names the model version it was read at (NFR-16); references are in their
canonical text forms.
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Literal, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.content.public.process import OntologyTermKind
from dmw.content.public.project import (
    CheckedGraph,
    ClassAxiom,
    MatchedField,
    ProjectItemKind,
    RestrictionConstraint,
)
from dmw.content.public.reviews import is_commit, may_share_changed, pinned_repositories
from dmw.kernel.remote_addresses import file_at_commit, public_remote

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.public.project import (
        OntologyHeader,
        OntologyTerm,
        TermRestriction,
        TermStatement,
    )
    from dmw.content.public.reviews import (
        ItemUsage,
        LicencePermission,
        RequestedVersion,
        UpstreamModule,
        UpstreamModules,
    )
    from dmw.content.public.services import (
        BoundVocabularies,
        ItemTerms,
        OntologyTermDetails,
        OntologyTermListing,
        TermSearchResult,
    )


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class TermLabelBody(_Body):
    text: str
    language: str | None


class TermCardBody(_Body):
    iri: str
    kind: OntologyTermKind
    labels: list[TermLabelBody]
    definition: str | None = Field(description="Untagged or English first, for agents.")
    definitions: list[TermLabelBody] = Field(
        description="The definition in every language its modules give."
    )
    parents: list[str] = Field(description="Named superclasses or superproperties.")
    domain: list[str]
    range: list[str]
    module: str = Field(description="The first module declaring the term (VersionRef).")
    deprecated: bool = Field(description="owl:deprecated true in some module: retired.")
    replaced_by: list[str] = Field(description="The terms that replace a retired one.")

    @classmethod
    def of(cls, term: OntologyTerm) -> Self:
        return cls(
            iri=term.iri,
            kind=term.kind,
            labels=[
                TermLabelBody(text=label.text, language=label.language) for label in term.labels
            ],
            definition=term.definition,
            definitions=[
                TermLabelBody(text=value.text, language=value.language)
                for value in term.definitions
            ],
            parents=list(term.parents),
            domain=list(term.domain),
            range=list(term.range),
            module=str(term.module),
            deprecated=term.deprecated,
            replaced_by=list(term.replaced_by),
        )


class ModuleLibraryBody(_Body):
    project_id: str
    version: str = Field(description="The pinned library version: <collection id>@<commit>.")


class LicencePermissionBody(_Body):
    """The licensor's permission for a use beyond the licence."""

    granted_by: str
    granted_on: date
    scope: str = Field(description="What it covers, and where it is recorded.")
    allows_publishing_changes: bool = Field(
        description="Whether it covers publishing versions changed in DMW."
    )

    @classmethod
    def of(cls, permission: LicencePermission) -> Self:
        return cls(
            granted_by=permission.granted_by,
            granted_on=permission.granted_on,
            scope=permission.scope,
            allows_publishing_changes=permission.allows_publishing_changes,
        )


class UpstreamPinBody(_Body):
    repository: str
    commit: str
    path: str
    licence: str | None
    modified: bool = Field(
        description="Whether the item was changed in DMW since its import from the file."
    )
    shareable: bool = Field(
        description="Whether a publication may carry it changed: its licence allows "
        "derivatives, or the licensor gave permission."
    )
    permission: LicencePermissionBody | None
    file_link: str | None = Field(
        default=None,
        description="A link to the original file at the pinned commit, as its host shows it; "
        "null for a host whose file pages DMW doesn't know.",
    )

    @classmethod
    def of(cls, pin: UpstreamModule, *, modified: bool) -> Self:
        return cls(
            repository=public_remote(pin.repository),
            commit=pin.commit,
            path=pin.path,
            file_link=file_at_commit(pin.repository, pin.commit, pin.path),
            licence=pin.licence,
            modified=modified,
            shareable=may_share_changed(pin),
            permission=None if pin.permission is None else LicencePermissionBody.of(pin.permission),
        )


class UpstreamFileBody(UpstreamPinBody):
    """The pin that names an item, and the release its file states (`owl:versionInfo`): a
    module's name says none, so its page says it beside the name, as the module list does."""

    release: str | None = Field(
        default=None, description="The release the item's file names for itself; null for none."
    )


class OntologyHeaderBody(_Body):
    """What a module's one owl:Ontology says of itself."""

    iri: str
    version_iri: str | None
    titles: list[TermLabelBody] = Field(description="dcterms:title, dc:title, else rdfs:label.")
    descriptions: list[TermLabelBody] = Field(
        description="dcterms:description, dc:description, else rdfs:comment."
    )
    imports: list[str] = Field(description="Its owl:imports targets, by IRI.")
    licence: str | None = Field(description="The licence it declares, by name; null for none.")

    @classmethod
    def of(cls, header: OntologyHeader, licence: str | None) -> Self:
        return cls(
            iri=header.iri,
            version_iri=header.version_iri,
            titles=[
                TermLabelBody(text=value.text, language=value.language) for value in header.titles
            ],
            descriptions=[
                TermLabelBody(text=value.text, language=value.language)
                for value in header.descriptions
            ],
            imports=list(header.imports),
            licence=licence,
        )


class OntologyModuleBody(_Body):
    reference: str
    item_id: str
    name: str
    graph: CheckedGraph = Field(
        description="What it extends: the domain model, or the DMW process ontology."
    )
    library: ModuleLibraryBody | None = Field(
        description="The pinned library it comes from; null for the project's own."
    )
    core: bool = Field(
        description="Whether it is the version's DMW process ontology, which its process "
        "checks read; its library is the project's DMW basis."
    )
    release: str | None = Field(
        description="The release the module names for itself (owl:versionInfo); null for none."
    )
    upstream: UpstreamPinBody | None = Field(
        description="The upstream file the project pins it to (TA-2); null for an unpinned module."
    )
    missing_imports: list[str] = Field(
        description="The ontologies it imports (owl:imports) that no module of the version "
        "holds, by IRI: DMW fetches no import, so their terms and axioms are not in the data model."
    )
    header: OntologyHeaderBody | None = Field(
        description="Its ontology header; null where it declares no single owl:Ontology."
    )


class NamespaceBody(_Body):
    prefix: str
    namespace: str

    @classmethod
    def listed(cls, namespaces: Mapping[str, str]) -> list[Self]:
        """Each prefix → namespace, by prefix."""
        return [cls(prefix=prefix, namespace=found) for prefix, found in sorted(namespaces.items())]


class UpstreamVersionLineBody(_Body):
    """A person's line naming the version to import, in the body: a pasted address may hold a
    credential, which a request line would carry into access logs."""

    named: str = Field(default="", max_length=2000)


class UpstreamVersionBody(_Body):
    """What a line names, as the import reads it."""

    repository: str
    ref: str
    ref_kind: Literal["commit", "branch_or_tag"] = Field(
        description="`commit` for a full commit ID, by module B's one rule (`is_commit`); "
        "else a branch or tag, which the pins then follow."
    )

    @classmethod
    def of(cls, version: RequestedVersion) -> Self:
        return cls(
            repository=public_remote(version.repository),
            ref=version.ref,
            ref_kind="commit" if is_commit(version.ref) else "branch_or_tag",
        )


class UpstreamRepositoryBody(_Body):
    repository: str
    ref: str | None = Field(
        description="The branch or tag its pins follow, or the branch, tag or commit a line "
        "names; none for none."
    )


class ItemTermsBody(_Body):
    reference: str = Field(description="The exact item version read.")
    terms: list[TermCardBody] = Field(description="The terms that one graph declares.")
    namespaces: list[NamespaceBody] = Field(description="The graph's own namespaces, by prefix.")

    @classmethod
    def of(cls, read: ItemTerms) -> Self:
        return cls(
            reference=str(read.reference),
            terms=[TermCardBody.of(term) for term in read.terms],
            namespaces=NamespaceBody.listed(read.namespaces),
        )


class OntologyTermListingBody(_Body):
    version: str = Field(description="Model version reference: <collection id>@<commit>.")
    modules: list[OntologyModuleBody] = Field(description="The modules read, in listing order.")
    terms: list[TermCardBody] = Field(description="By kind, then IRI.")
    namespaces: list[NamespaceBody] = Field(
        description="The namespaces the modules read declare (their @prefix declarations), "
        "a namespace with no term yet too; each prefix once, the first module's; by prefix."
    )
    upstream_repositories: list[UpstreamRepositoryBody] = Field(
        description="Each repository the version's pins name, however they write it, with the "
        "branch or tag the check for newer versions reads."
    )

    @classmethod
    def of(
        cls,
        listing: OntologyTermListing,
        pins: UpstreamModules | None,
        modified: frozenset[str] = frozenset(),
    ) -> Self:
        """`modified`: the pinned items changed in DMW since their import."""
        return cls(
            version=str(listing.content_version),
            modules=[
                OntologyModuleBody(
                    reference=str(module.reference),
                    item_id=str(module.reference.item_id),
                    name=module.name,
                    graph=module.origin.graph,
                    core=module.origin.core,
                    library=None
                    if module.origin.library is None
                    else ModuleLibraryBody(
                        project_id=str(module.origin.library.project_id),
                        version=str(module.origin.library.version),
                    ),
                    release=module.release,
                    upstream=None
                    if pins is None or (pin := pins.pin_of(str(module.reference.item_id))) is None
                    else UpstreamPinBody.of(pin, modified=pin.module in modified),
                    missing_imports=list(module.missing_imports),
                    header=None
                    if module.header is None
                    else OntologyHeaderBody.of(module.header, module.licence),
                )
                for module in listing.modules
            ],
            terms=[TermCardBody.of(term) for term in listing.terms],
            namespaces=NamespaceBody.listed(listing.namespaces),
            upstream_repositories=[]
            if pins is None
            else [
                UpstreamRepositoryBody(
                    repository=public_remote(found.repository), ref=found.follows
                )
                for found in pinned_repositories(pins)
            ],
        )


class TermMatchBody(_Body):
    field: MatchedField
    text: str = Field(description="The matched form; a long definition only around the query.")
    language: str | None


class TermSearchHitBody(_Body):
    term: TermCardBody
    matched: TermMatchBody = Field(description="Why the term matched.")


class TermSearchResultBody(_Body):
    version: str
    hits: list[TermSearchHitBody] = Field(description="Best matches first.")

    @classmethod
    def of(cls, result: TermSearchResult) -> Self:
        return cls(
            version=str(result.content_version),
            hits=[
                TermSearchHitBody(
                    term=TermCardBody.of(hit.term),
                    matched=TermMatchBody(
                        field=hit.field, text=hit.matched.text, language=hit.matched.language
                    ),
                )
                for hit in result.hits
            ],
        )


class TermStatementBody(_Body):
    """One label or definition triple, exactly as stored: what an edit replaces."""

    predicate: str
    text: str
    language: str | None
    datatype: str | None = Field(description="Null for plain and language strings.")
    modules: list[str] = Field(description="The modules holding the triple (VersionRefs).")

    @classmethod
    def of(cls, statement: TermStatement) -> Self:
        return cls(
            predicate=statement.predicate,
            text=statement.text,
            language=statement.language,
            datatype=statement.datatype,
            modules=[str(module) for module in statement.modules],
        )


class TermRestrictionBody(_Body):
    axiom: ClassAxiom
    on_property: str
    constraint: RestrictionConstraint
    filler: str | None = Field(
        description="Class, individual or literal text; null for a nested class expression."
    )
    filler_is_iri: bool
    cardinality: int | None

    @classmethod
    def of(cls, restriction: TermRestriction) -> Self:
        return cls(
            axiom=restriction.axiom,
            on_property=restriction.on_property,
            constraint=restriction.constraint,
            filler=restriction.filler,
            filler_is_iri=restriction.filler_is_iri,
            cardinality=restriction.cardinality,
        )


class TermUsageBody(_Body):
    kind: ProjectItemKind
    item_id: str
    name: str
    reference: str
    via: str | None = Field(
        description="For steps and Workflows: the pinned version that uses the term."
    )

    @classmethod
    def of(cls, usage: ItemUsage, iri: str) -> Self:
        via = usage.via.get(iri)
        return cls(
            kind=usage.item.kind,
            item_id=str(usage.item.item_id),
            name=usage.item.name,
            reference=str(usage.item.reference),
            via=str(via) if via is not None else None,
        )


class TermDetailsBody(_Body):
    version: str
    term: TermCardBody
    declared_in: list[str] = Field(description="The modules declaring the term (VersionRefs).")
    labels: list[TermStatementBody]
    definitions: list[TermStatementBody]
    children: list[str] = Field(description="Named direct subclasses or subproperties.")
    restrictions: list[TermRestrictionBody]
    turtle: str = Field(description="The term's own triples with the axioms they reach.")
    triple_count: int
    usage: list[TermUsageBody] = Field(
        description="Items at this version that use the term, except its declaring modules."
    )

    @classmethod
    def of(cls, read: OntologyTermDetails) -> Self:
        details = read.details
        return cls(
            version=str(read.content_version),
            term=TermCardBody.of(details.term),
            declared_in=[str(module) for module in details.declared_in],
            labels=[TermStatementBody.of(statement) for statement in details.labels],
            definitions=[TermStatementBody.of(statement) for statement in details.definitions],
            children=list(details.children),
            restrictions=[TermRestrictionBody.of(r) for r in details.restrictions],
            turtle=details.turtle,
            triple_count=details.triple_count,
            usage=[TermUsageBody.of(usage, details.term.iri) for usage in read.usage],
        )


class BoundVocabularyBody(_Body):
    name: str
    version: str | None = Field(
        description="The artifact version holding the vocabulary; null if it could not be read."
    )
    terms: int
    triples: int
    problem: str | None = Field(description="Why the vocabulary could not be read, if so.")


class BoundVocabulariesBody(_Body):
    """The vocabularies bound to the role `reference_vocabularies` (checks.md TA-1), as the
    MCP tool `search_reference_vocabularies` reads them."""

    content_version: str
    vocabularies: list[BoundVocabularyBody]

    @classmethod
    def of(cls, bound: BoundVocabularies) -> Self:
        return cls(
            content_version=str(bound.content_version),
            vocabularies=[
                BoundVocabularyBody(
                    name=summary.name,
                    version=summary.reference,
                    terms=summary.terms,
                    triples=summary.triples,
                    problem=summary.problem,
                )
                for summary in bound.summaries
            ],
        )
