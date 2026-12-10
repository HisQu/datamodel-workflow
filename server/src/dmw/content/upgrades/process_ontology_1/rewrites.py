"""One item file rewritten from release 2's terms to the DMW process ontology 1.0.0's, by
how each term is used (AR-05). Pure and synchronous.

Only meaning-preserving rewrites are made:

- a declared type reference (`type`), and prose, take the replacement, literal types
  included;
- an item class (`types`, `holds`) or any other field holding one IRI, an RDF term, and a
  query's term take a renamed class or property;
- a query's terms are the IRIs and prefixed names its own and its graph's prefixes resolve,
  never its strings or comments (`rewritten_sparql_terms`); a replacement keeps the term's
  prefix, else takes another the query declares, else is written in full.

Everything else is a `Judgement` for the item's curators, and the item is not rewritten:
release 2's value classes anywhere but a type reference (a class extending one stays an
entity class, AR-05), `derivedFrom` and `defaultValue` (`NOT_MECHANICAL`), a term the
ontology never declared, tool code, a `dmwp:` name a query does not declare, and
`p-plan:hasInputVar`/`hasOutputVar` in a shape or query whose subject may be a definition
(VR-4). Turtle is parsed and rewritten term by term,
never searched as text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.content.process.graph.vocabulary import (
    DMWP,
    PROCESS_NAMESPACE,
    PROCESS_VOCABULARY_PREFIX,
)
from dmw.content.project.item_contents import (
    CheckedGraph,
    CompetencyQuestionContent,
    FewShotExampleContent,
    OntologyModuleContent,
    ShapesContent,
)
from dmw.content.project.item_files import read_item_file
from dmw.content.rdf.canonical_graphs import canonical_graph
from dmw.content.rdf.sparql_terms import rewritten_sparql_terms, sparql_term_tokens
from dmw.content.rdf.terms import SHACL_NAMESPACE, Iri, Literal, RdfTriple
from dmw.content.rdf.turtle_writer import turtle_text
from dmw.content.upgrades.process_ontology_1.term_map import (
    LITERAL_TYPES,
    NOT_MECHANICAL,
    RELEASE_2_TERMS,
    STEP_DEFINITION_CLASSES,
    WORKFLOW_STEP_CLASSES,
    old_terms,
    process_iri,
)
from dmw.content.upgrades.undeclared_process_terms import (
    SPARQL_FIELD,
    SPARQL_PREDICATES,
    is_process_term,
    item_terms,
    shacl_declared_prefixes,
    terms_in_text,
)
from dmw.kernel.checks import InferenceMode
from dmw.kernel.rdf_vocabularies import OWL, P_PLAN, PROV, RDFS, SCHEMA, XSD

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.rdf.ports import RdfSyntax
    from dmw.content.rdf.terms import Term


class TermUse(StrEnum):
    """How an item uses a term: what decides whether its rewrite keeps the meaning."""

    TYPE_REFERENCE = "type_reference"
    ITEM_CLASS = "item_class"
    CLASS_EXTENSION = "class_extension"
    PROPERTY_ASSERTION = "property_assertion"
    TYPED_LITERAL = "typed_literal"
    QUERY = "query"
    TEXT = "text"
    TOOL_CODE = "tool_code"
    PIN = "pin"
    """A pin of an exact version, or of a library version, that the change cannot move."""


@dataclass(frozen=True, slots=True)
class Judgement:
    """A use the upgrade cannot rewrite without changing what it means."""

    use: TermUse
    term: str
    """The full IRI it names."""
    reason: str


@dataclass(frozen=True, slots=True)
class ItemRewrite:
    """`content` is the item's next version, or `None` if it names no old term; an item
    with a judgement is never rewritten."""

    content: AnyItemContent | None
    judgements: tuple[Judgement, ...] = ()


_TYPE_FIELD: Final = "type"
_CODE_FIELD: Final = "code"
_LITERAL_TYPE_USES: Final = frozenset({TermUse.TYPE_REFERENCE, TermUse.TEXT})
"""Where release 2's value classes take their datatype: a declared type reference, and prose,
which names the type a reference declares."""
_INPUT_VARIABLES: Final = frozenset({P_PLAN["hasInputVar"].value, P_PLAN["hasOutputVar"].value})
_CLASS_AXIOMS: Final = frozenset(
    {RDFS["subClassOf"].value, OWL["equivalentClass"].value, RDFS["range"].value}
)
_SH_PATH: Final = f"{SHACL_NAMESPACE}path"
_SH_PROPERTY: Final = f"{SHACL_NAMESPACE}property"
_SH_TARGET_CLASS: Final = f"{SHACL_NAMESPACE}targetClass"
_SH_TARGETS_OF: Final = frozenset(
    {f"{SHACL_NAMESPACE}targetSubjectsOf", f"{SHACL_NAMESPACE}targetObjectsOf"}
)
_PROSE_PREFIXES: Final[Mapping[str, str]] = {
    XSD[""].value: "xsd",
    SCHEMA[""].value: "schema",
    PROV[""].value: "prov",
}
"""How prose writes a replacement outside the process namespace."""
_UNKNOWN_TERM: Final = (
    "The DMW process ontology 1.0.0 does not declare it and names no replacement; say what "
    "it should name."
)
_LITERAL_USE: Final = (
    "Release 2's value classes became XML Schema datatypes; only a declared type reference "
    "keeps its meaning. Decide what this use should say."
)
_NOT_MECHANICAL_USE: Final = (
    "Its replacement changes more than the name; decide whether it still says what you mean."
)
_UNDECLARED_PREFIX: Final = (
    "The query writes dmwp: without declaring it, so what it names depends on where it runs. "
    "Declare the prefix, then name 1.0.0's term."
)
_INPUT_VARIABLE_USE: Final = (
    "p-plan:hasInputVar and hasOutputVar belong to Workflow steps in 1.0.0; definitions "
    "declare parameters with dmwp:hasSlot. Say which one this means."
)


@dataclass(slots=True)
class _Rewriting:
    replacements: Mapping[str, str] = field(default_factory=old_terms)
    """Each old IRI → its replacement (`term_map.old_terms`)."""
    release_2: bool = False
    """Whether the item names a release 2 term: only then can its `p-plan:hasInputVar` or
    `hasOutputVar` mean release 2's, on definitions (VR-4); a later item means 1.0.0's."""
    judgements: list[Judgement] = field(default_factory=list)
    changed: bool = False

    def judge(self, use: TermUse, term: str, reason: str) -> None:
        self.judgements.append(Judgement(use=use, term=term, reason=reason))


def rewrite_item(content: bytes, codec: ItemFileCodec) -> ItemRewrite:
    """The item file's next version in 1.0.0's terms, or the judgements it needs."""
    item = read_item_file(content).content
    rewriting = _Rewriting(
        release_2=any(
            process_iri(name) in RELEASE_2_TERMS for name in item_terms(content, codec).undeclared
        )
    )
    rewritten: AnyItemContent
    if isinstance(item, OntologyModuleContent | ShapesContent):
        parsed = codec.rdf.parse(content)
        turtle = _rewritten_turtle(
            parsed.graph.sorted_triples(), parsed.prefixes, codec.rdf.syntax, rewriting
        )
        rewritten = item.model_copy(update={"turtle": turtle})
    elif isinstance(item, FewShotExampleContent):
        parsed_output = codec.rdf.syntax.parse_turtle(
            item.output_turtle.encode(), maximum_triples=codec.rdf.limits.maximum_item_triples
        )
        output = _rewritten_turtle(
            list(parsed_output.triples), parsed_output.prefixes, codec.rdf.syntax, rewriting
        )
        example: dict[str, JsonValue] = item.model_dump(mode="json", by_alias=True)
        example["output_turtle"] = output
        rewritten = FewShotExampleContent.model_validate(_rewritten_json(example, "", rewriting))
    else:
        fields = _rewritten_json(item.model_dump(mode="json", by_alias=True), "", rewriting)
        rewritten = type(item).model_validate(fields)
    if has_leftover_inference(rewritten):
        rewritten = rewritten.model_copy(update={"inference": InferenceMode.OWL_2_RL})
        rewriting.changed = True
    if rewriting.judgements:
        return ItemRewrite(content=None, judgements=tuple(rewriting.judgements))
    return ItemRewrite(content=rewritten if rewriting.changed else None)


def has_leftover_inference(item: AnyItemContent) -> bool:
    """A process shapes item or question that says `inference: none`: process checks run on
    the OWL 2 RL closure whatever the item says (F72, `check_requests._inference`), so the
    field is a leftover its next version drops (V15)."""
    return (
        isinstance(item, ShapesContent | CompetencyQuestionContent)
        and item.graph is CheckedGraph.PROCESS
        and item.inference is InferenceMode.NONE
    )


def _rewritten_json(value: JsonValue, key: str, rewriting: _Rewriting) -> JsonValue:
    if isinstance(value, dict):
        return {child: _rewritten_json(item, child, rewriting) for child, item in value.items()}
    if isinstance(value, list):
        return [_rewritten_json(item, key, rewriting) for item in value]
    if not isinstance(value, str):
        return value
    return _rewritten_string(value, key, rewriting)


def _rewritten_string(value: str, key: str, rewriting: _Rewriting) -> str:
    """One field's text: an IRI by itself, tool code, a query, or prose."""
    if value in rewriting.replacements:
        use = TermUse.TYPE_REFERENCE if key == _TYPE_FIELD else TermUse.ITEM_CLASS
        return _rewritten_iri(value, use, rewriting)
    if key == _CODE_FIELD:
        for name in sorted(terms_in_text(value) - DMWP.declared):
            rewriting.judge(
                TermUse.TOOL_CODE,
                process_iri(name),
                "Tool code is reviewed as code; change it in the tool.",
            )
        return value
    if key == SPARQL_FIELD:
        return _rewritten_query(value, {}, rewriting)
    return _rewritten_text(value, rewriting)


def _rewritten_iri(iri: str, use: TermUse, rewriting: _Rewriting) -> str:
    """One IRI in a field or a triple; the IRI itself where it needs judgement."""
    if not is_process_term(iri) or iri.removeprefix(PROCESS_NAMESPACE) in DMWP.declared:
        return iri
    replacement = rewriting.replacements.get(iri)
    if replacement is None:
        rewriting.judge(use, iri, _UNKNOWN_TERM)
        return iri
    if iri in NOT_MECHANICAL:
        rewriting.judge(use, iri, _NOT_MECHANICAL_USE)
        return iri
    if iri in LITERAL_TYPES and use not in _LITERAL_TYPE_USES:
        rewriting.judge(use, iri, _LITERAL_USE)
        return iri
    rewriting.changed = True
    return replacement


def _rewritten_text(text: str, rewriting: _Rewriting) -> str:
    """Prose: `dmwp:<old>` tokens and full old IRIs; a replacement outside the namespace
    is written with its usual prefix."""

    def replace(match: re.Match[str]) -> str:
        iri = process_iri(match.group("name"))
        replacement = _rewritten_iri(iri, TermUse.TEXT, rewriting)
        if replacement == iri:
            return match.group(0)
        if match.group("prefix") is None:
            return replacement
        prefixes = {"dmwp": PROCESS_NAMESPACE, **_prose_prefixes()}
        return _prefixed(replacement, prefixes) or replacement

    return _TEXT_TOKEN.sub(replace, text)


def _rewritten_query(query: str, declared: Mapping[str, str], rewriting: _Rewriting) -> str:
    """A SPARQL query: the terms it writes, as its prefixes resolve them, never its strings
    or comments (`rewritten_sparql_terms`). A `dmwp:` name it does not declare needs
    judgement, since no scan can tell what it names."""
    scanned = sparql_term_tokens(query, declared)
    named = {term.iri for term in scanned.terms if term.iri is not None}
    if (
        rewriting.release_2
        and named & _INPUT_VARIABLES
        and (named & STEP_DEFINITION_CLASSES or not named & WORKFLOW_STEP_CLASSES)
    ):
        rewriting.judge(TermUse.QUERY, P_PLAN["hasInputVar"].value, _INPUT_VARIABLE_USE)
    for term in scanned.terms:
        if (
            term.iri is None
            and term.prefix == PROCESS_VOCABULARY_PREFIX
            and term.local not in DMWP.declared
        ):
            rewriting.judge(TermUse.QUERY, process_iri(term.local), _UNDECLARED_PREFIX)

    def replacement_of(iri: str) -> str | None:
        return _rewritten_iri(iri, TermUse.QUERY, rewriting) if is_process_term(iri) else None

    return rewritten_sparql_terms(query, replacement_of, declared)[0]


def _rewritten_turtle(
    triples: list[RdfTriple],
    prefixes: Mapping[str, str],
    syntax: RdfSyntax,
    rewriting: _Rewriting,
) -> str:
    if rewriting.release_2 and _shapes_input_variables_of_definitions(triples):
        rewriting.judge(TermUse.QUERY, P_PLAN["hasInputVar"].value, _INPUT_VARIABLE_USE)
    declared = shacl_declared_prefixes(triples)
    rewritten = [_rewritten_triple(triple, declared, rewriting) for triple in triples]
    return turtle_text(canonical_graph(rewritten, syntax), header_lines=(), prefixes=prefixes)


def _rewritten_triple(
    triple: RdfTriple, declared: Mapping[str, str], rewriting: _Rewriting
) -> RdfTriple:
    subject = triple.subject
    if isinstance(subject, Iri):
        subject = Iri(_rewritten_iri(subject.value, TermUse.PROPERTY_ASSERTION, rewriting))
    predicate = Iri(_rewritten_iri(triple.predicate.value, TermUse.PROPERTY_ASSERTION, rewriting))
    object_: Term = triple.object
    if isinstance(object_, Iri):
        use = (
            TermUse.CLASS_EXTENSION
            if triple.predicate.value in _CLASS_AXIOMS
            else TermUse.PROPERTY_ASSERTION
        )
        object_ = Iri(_rewritten_iri(object_.value, use, rewriting))
    elif isinstance(object_, Literal):
        if triple.predicate.value in SPARQL_PREDICATES:
            text = _rewritten_query(object_.lexical_form, declared, rewriting)
        else:
            text = _rewritten_text(object_.lexical_form, rewriting)
        datatype = Iri(_rewritten_iri(object_.datatype.value, TermUse.TYPED_LITERAL, rewriting))
        object_ = Literal(lexical_form=text, datatype=datatype, language=object_.language)
    return RdfTriple(subject=subject, predicate=predicate, object=object_)


def _shapes_input_variables_of_definitions(triples: list[RdfTriple]) -> bool:
    """Whether a shape checks `p-plan:hasInputVar` or `hasOutputVar` on anything but
    Workflow steps: a property shape on either path keeps its meaning only if each node
    shape holding it (or the property shape itself, if none does) targets Workflow step
    classes alone; a target of everything that has either property never does."""
    paths = {
        triple.subject
        for triple in triples
        if triple.predicate.value == _SH_PATH
        and isinstance(triple.object, Iri)
        and triple.object.value in _INPUT_VARIABLES
    }
    if any(
        triple.predicate.value in _SH_TARGETS_OF
        and isinstance(triple.object, Iri)
        and triple.object.value in _INPUT_VARIABLES
        for triple in triples
    ):
        return True
    for path in paths:
        holders = {
            triple.subject
            for triple in triples
            if triple.predicate.value == _SH_PROPERTY and triple.object == path
        } or {path}
        for holder in holders:
            targets = {
                triple.object.value
                for triple in triples
                if triple.subject == holder
                and triple.predicate.value == _SH_TARGET_CLASS
                and isinstance(triple.object, Iri)
            }
            if not targets or not targets <= WORKFLOW_STEP_CLASSES:
                return True
    return False


def _prefixed(iri: str, prefixes: Mapping[str, str]) -> str | None:
    for prefix, namespace in sorted(prefixes.items()):
        local = iri.removeprefix(namespace)
        if namespace and iri.startswith(namespace) and re.fullmatch(r"[A-Za-z][\w-]*", local):
            return f"{prefix}:{local}"
    return None


def _prose_prefixes() -> dict[str, str]:
    return {prefix: namespace for namespace, prefix in _PROSE_PREFIXES.items()}


_TEXT_TOKEN: Final = re.compile(
    rf"(?:(?<![\w.:-])(?P<prefix>dmwp):|{re.escape(PROCESS_NAMESPACE)})"
    r"(?P<name>[A-Za-z][A-Za-z0-9]*)(?![\w-])"
)
