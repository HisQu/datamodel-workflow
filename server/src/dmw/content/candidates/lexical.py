"""The built-in lexical matcher: which terms a change set adds may duplicate existing ones
(curation-ui.md CU-6). Pure, no model.

As v1 (`ontology_merging/similarity/lexical.py`): the best Jaro-Winkler similarity over all
pairs of names, after normalising (NFKC, `_` and `-` to spaces, lower case, punctuation
removed, whitespace collapsed). v2 also compares local names (split at camel case) and
keeps every language. A shared parent, domain or range adds a structural bonus. Only
terms of the same kind are compared (a class with a class, an object property with an
object property): a merge across kinds is refused (CU-6, type compatibility).
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.candidates.model import CandidateScores, Evidence, EvidenceKind
from dmw.content.rdf.terms import SKOS_NAMESPACE, Iri, Literal

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.ontology.model_graph import ModelGraph, OntologyTerm

SKOS_ALT_LABEL: Final = Iri(f"{SKOS_NAMESPACE}altLabel")
_WINKLER_PREFIX: Final = 4
_WINKLER_SCALE: Final = 0.1
_PUNCTUATION: Final = re.compile(r"[^\w\s]", re.UNICODE)
_SPACES: Final = re.compile(r"\s+")
_CAMEL: Final = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


@dataclass(frozen=True, slots=True)
class MatcherSettings:
    proposal_threshold: float
    """The least total that becomes a proposal."""
    maximum_per_term: int
    structural_bonus: float
    """Added to the lexical score when the terms share a parent, domain or range."""


@dataclass(frozen=True, slots=True)
class TermName:
    text: str
    language: str | None
    kind: str
    """`label`, `altLabel` or `local name`, for the evidence."""

    def quoted(self) -> str:
        suffix = f"@{self.language}" if self.language else ""
        return f"{self.kind} '{self.text}'{suffix}"


@dataclass(frozen=True, slots=True)
class LexicalMatch:
    term: str
    target: str
    scores: CandidateScores
    evidence: tuple[Evidence, ...]


def lexical_matches(
    base: ModelGraph, head: ModelGraph, *, settings: MatcherSettings
) -> tuple[LexicalMatch, ...]:
    """For each term the head adds, its best-matching existing terms, best first."""
    alt_labels = _alt_labels(head)
    new_terms = [term for iri, term in head.terms.items() if iri not in base.terms]
    targets = [term for iri, term in head.terms.items() if iri in base.terms]
    names = {term.iri: _names(term, alt_labels) for term in (*new_terms, *targets)}
    matches: list[LexicalMatch] = []
    for term in new_terms:
        found = [
            match
            for target in targets
            if target.kind is term.kind
            and (match := _match(term, target, names, head, settings)) is not None
        ]
        found.sort(key=lambda match: (-match.scores.total, match.target))
        matches.extend(found[: settings.maximum_per_term])
    return tuple(matches)


def _match(
    term: OntologyTerm,
    target: OntologyTerm,
    names: Mapping[str, tuple[TermName, ...]],
    head: ModelGraph,
    settings: MatcherSettings,
) -> LexicalMatch | None:
    best = 0.0
    best_pair: tuple[TermName, TermName] | None = None
    for own in names[term.iri]:
        for other in names[target.iri]:
            score = jaro_winkler(normalised(own.text), normalised(other.text))
            if score > best:
                best, best_pair = score, (own, other)
    shared = _shared_structure(term, target)
    structural = 1.0 if shared else 0.0
    total = min(1.0, best + (settings.structural_bonus if shared else 0.0))
    if best_pair is None or total < settings.proposal_threshold:
        return None
    own, other = best_pair
    target_name = _display_name(target, head)
    verb = "equals" if best == 1.0 else "resembles"
    evidence = [
        Evidence(
            EvidenceKind.LEXICAL,
            f"{own.quoted()} {verb} {other.quoted()} of {target_name} ({best:.2f})",
        )
    ]
    evidence.extend(
        Evidence(EvidenceKind.STRUCTURAL, f"same {aspect}: {_display_name_of(iri, head)}")
        for aspect, iri in shared
    )
    return LexicalMatch(
        term=term.iri,
        target=target.iri,
        scores=CandidateScores(
            total=round(total, 4), lexical=round(best, 4), structural=structural
        ),
        evidence=tuple(evidence),
    )


def _shared_structure(term: OntologyTerm, target: OntologyTerm) -> list[tuple[str, str]]:
    shared: list[tuple[str, str]] = []
    for aspect, own, other in (
        ("parent", term.parents, target.parents),
        ("domain", term.domain, target.domain),
        ("range", term.range, target.range),
    ):
        shared.extend((aspect, iri) for iri in sorted(set(own) & set(other)))
    return shared


def _alt_labels(model: ModelGraph) -> dict[str, list[Literal]]:
    labels: defaultdict[str, list[Literal]] = defaultdict(list)
    for triple in model.triples:
        if (
            triple.predicate == SKOS_ALT_LABEL
            and isinstance(triple.subject, Iri)
            and isinstance(triple.object, Literal)
        ):
            labels[triple.subject.value].append(triple.object)
    return labels


def _names(term: OntologyTerm, alt_labels: Mapping[str, list[Literal]]) -> tuple[TermName, ...]:
    names = [TermName(label.text, label.language, "label") for label in term.labels]
    names.extend(
        TermName(label.lexical_form, label.language, "altLabel")
        for label in sorted(alt_labels.get(term.iri, ()), key=lambda label: label.lexical_form)
    )
    local = local_name(term.iri)
    if local:
        names.append(TermName(_CAMEL.sub(" ", local), None, "local name"))
    return tuple(names)


def local_name(iri: str) -> str:
    """The part after the last `#`, `/` or `:`."""
    return re.split(r"[#/:]", iri)[-1]


def _display_name(term: OntologyTerm, head: ModelGraph) -> str:
    return _display_name_of(term.iri, head)


def _display_name_of(iri: str, head: ModelGraph) -> str:
    term = head.terms.get(iri)
    if term is not None:
        english = [label.text for label in term.labels if label.language in {None, "en"}]
        if english or term.labels:
            return (english or [term.labels[0].text])[0]
    return local_name(iri) or iri


def normalised(text: str) -> str:
    """v1's normalisation: NFKC, `_` and `-` to spaces, lower case, no punctuation."""
    text = unicodedata.normalize("NFKC", text).replace("_", " ").replace("-", " ").casefold()
    return _SPACES.sub(" ", _PUNCTUATION.sub("", text)).strip()


def jaro_winkler(left: str, right: str) -> float:
    """Jaro-Winkler similarity (prefix scale 0.1, at most 4 characters), 0 to 1."""
    if left == right:
        return 1.0 if left else 0.0
    if not left or not right:
        return 0.0
    window = max(len(left), len(right)) // 2 - 1
    left_matched = [False] * len(left)
    right_matched = [False] * len(right)
    matches = 0
    for index, character in enumerate(left):
        start, end = max(0, index - window), min(len(right), index + window + 1)
        for other in range(start, end):
            if not right_matched[other] and right[other] == character:
                left_matched[index] = right_matched[other] = True
                matches += 1
                break
    if matches == 0:
        return 0.0
    left_order = [character for character, hit in zip(left, left_matched, strict=True) if hit]
    right_order = [character for character, hit in zip(right, right_matched, strict=True) if hit]
    transpositions = sum(a != b for a, b in zip(left_order, right_order, strict=True)) / 2
    jaro = (matches / len(left) + matches / len(right) + (matches - transpositions) / matches) / 3
    prefix = 0
    for a, b in zip(left[:_WINKLER_PREFIX], right[:_WINKLER_PREFIX], strict=False):
        if a != b:
            break
        prefix += 1
    return jaro + prefix * _WINKLER_SCALE * (1 - jaro)
