"""Compile reviewed SHACL property shapes into DMW's small proposal forms."""

from __future__ import annotations

import hashlib
import html
import json
from dataclasses import dataclass
from typing import Literal as KindLiteral
from urllib.parse import urlsplit

from rdflib import RDF, RDFS, SH, XSD, Graph, Literal, URIRef
from rdflib.term import Node

from dmw_researchspace.finder import APP_BASE, finder_link
from dmw_researchspace.labels import Labels
from dmw_researchspace.release_scope import ReleaseScope

FieldKind = KindLiteral["text", "link", "choice"]


def iri(value: str) -> str:
    parsed = urlsplit(value)
    if (
        not parsed.scheme
        or (parsed.scheme in {"http", "https"} and not parsed.netloc)
        or any(c.isspace() or ord(c) < 32 or c in '<>"{}|^`\\' for c in value)
    ):
        raise ValueError(f"Invalid absolute IRI: {value!r}")
    return value


def identifier(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()[:16]


def text(graph: Graph, subject: Node, predicates: tuple[URIRef, ...], fallback: str) -> str:
    for predicate in predicates:
        values = sorted(graph.objects(subject, predicate), key=lambda value: value.n3())
        if values:
            return str(values[0])
    return fallback


def rdf_list(graph: Graph, head: Node) -> list[Node]:
    values: list[Node] = []
    seen: set[Node] = set()
    while head != RDF.nil:
        if head in seen:
            raise ValueError("Cyclic RDF list in reviewed shape")
        seen.add(head)
        first, rest = list(graph.objects(head, RDF.first)), list(graph.objects(head, RDF.rest))
        if len(first) != 1 or len(rest) != 1:
            raise ValueError("Malformed RDF list in reviewed shape")
        values.append(first[0])
        head = rest[0]
    return values


def path_text(graph: Graph, path: Node, seen: frozenset[Node] = frozenset()) -> str:
    if isinstance(path, URIRef):
        return iri(str(path))
    if path in seen:
        raise ValueError("Cyclic SHACL path")
    seen = seen | {path}
    if (path, RDF.first, None) in graph:
        return "(" + " / ".join(path_text(graph, p, seen) for p in rdf_list(graph, path)) + ")"
    for predicate in (
        SH.inversePath,
        SH.alternativePath,
        SH.zeroOrMorePath,
        SH.oneOrMorePath,
        SH.zeroOrOnePath,
    ):
        value = graph.value(path, predicate)
        if value is not None:
            if predicate == SH.alternativePath:
                body = " | ".join(path_text(graph, p, seen) for p in rdf_list(graph, value))
            else:
                body = path_text(graph, value, seen)
            return f"sh:{str(predicate).rsplit('#', 1)[-1]}({body})"
    return "unsupported complex path"


@dataclass(frozen=True)
class Field:
    path: str
    label: str
    help: str
    kind: FieldKind
    datatype: str | None
    value_class: str | None
    values: tuple[str, ...] | None
    minimum: int
    maximum: int | None

    def coverage(self) -> dict[str, object]:
        result: dict[str, object] = {
            "path": self.path,
            "kind": self.kind,
            "min": self.minimum,
            "max": self.maximum,
            "label": self.label,
        }
        if self.datatype is not None:
            result["datatype"] = self.datatype
        if self.value_class is not None:
            result["class"] = self.value_class
        if self.values is not None:
            result["values"] = list(self.values)
        return result

    def definition(self, release: ReleaseScope, labels: Labels) -> dict[str, object]:
        # One row per value: a link with labels in two languages must load once.
        result: dict[str, object] = {
            "id": identifier(self.path),
            "label": self.label,
            "description": self.help,
            "minOccurs": self.minimum,
            "maxOccurs": self.maximum if self.maximum is not None else "unbound",
            "selectPattern": (
                "SELECT ?value ?label WHERE { "
                + labels.best(release, release.pattern(f"$subject <{self.path}> ?value"))
                + " }"
            ),
            "insertPattern": f"INSERT {{ $subject <{self.path}> $value }} WHERE {{}}",
            "deletePattern": f"DELETE {{ $subject <{self.path}> $value }} WHERE {{}}",
        }
        if self.datatype:
            result["xsdDatatype"] = self.datatype
            if not self.datatype.startswith(str(XSD)):
                # The control accepts XSD only. Edit lexical text, then reconstruct
                # the RDF term identically for both sides of a replacement.
                result["xsdDatatype"] = str(XSD.string)
                result["selectPattern"] = (
                    "SELECT DISTINCT ?value WHERE { "
                    + release.pattern(f"$subject <{self.path}> ?raw . ")
                    + " "
                    f"FILTER(DATATYPE(?raw) = <{self.datatype}>) BIND(STR(?raw) AS ?value) }}"
                )
                binding = f"BIND(STRDT(STR($value), <{self.datatype}>) AS ?typed)"
                for operation in ("insert", "delete"):
                    result[operation + "Pattern"] = (
                        f"{operation.upper()} {{ $subject <{self.path}> ?typed }} "
                        f"WHERE {{ {binding} }}"
                    )
        if self.kind == "link":
            result["xsdDatatype"] = str(XSD.anyURI)
            if self.value_class:
                result["range"] = [self.value_class]
            scope = f"?value a <{self.value_class}> ." if self.value_class else "?value ?p ?o ."
            # Any label may match the token; the best matching one is shown.
            match = (
                "FILTER(CONTAINS(LCASE(COALESCE(STR(?valueName), STR(?value))), "
                "LCASE(STR($token))))"
            )
            candidates = labels.best(
                release, release.pattern(scope) + " FILTER(isIRI(?value))", condition=match
            )
            result["autosuggestionPattern"] = (
                f"SELECT ?value ?label WHERE {{ {candidates} }} ORDER BY ?label ?value LIMIT 100"
            )
        if self.values is not None:
            if self.values and all(value.startswith("<") for value in self.values):
                result["xsdDatatype"] = str(XSD.anyURI)
            # A subquery also preserves unlabelled choices in RDFLib's
            # VALUES/OPTIONAL evaluation (used by the offline assertions).
            choices = "{ SELECT ?value WHERE { VALUES ?value { " + " ".join(self.values) + " } } }"
            result["valueSetPattern"] = (
                "SELECT ?value ?label WHERE { "
                + labels.best(release, choices)
                + " } ORDER BY ?value"
            )
        return result


@dataclass(frozen=True)
class ClassShape:
    shape: str
    graph: str
    editable: tuple[Field, ...]
    read_only: tuple[dict[str, str], ...]


def count(graph: Graph, prop: Node, predicate: URIRef, default: int | None) -> int | None:
    value = graph.value(prop, predicate, any=False)
    if value is None:
        return default
    if not isinstance(value, Literal) or not isinstance(value.toPython(), int) or int(value) < 0:
        raise ValueError(f"Invalid cardinality {predicate}: {value}")
    return int(value)


def compile_shape(graph: Graph, shape: URIRef, graph_name: str, model: Graph) -> ClassShape:
    editable: list[Field] = []
    read_only: list[dict[str, str]] = []
    paths: set[str] = set()
    for prop in graph.objects(shape, SH.property):
        path = graph.value(prop, SH.path, any=False)
        label = path_text(graph, path) if path is not None else "(missing sh:path)"
        reasons = []
        if not isinstance(path, URIRef):
            reasons.append("complex path" if path is not None else "missing sh:path")
        for predicate in (
            SH.node,
            SH.qualifiedValueShape,
            SH["or"],
            SH["and"],
            SH.xone,
            SH["not"],
            SH.sparql,
        ):
            if (prop, predicate, None) in graph or (shape, predicate, None) in graph:
                reasons.append(f"unsupported sh:{str(predicate).rsplit('#', 1)[-1]}")
        if reasons:
            read_only.append({"path": label, "reason": "; ".join(reasons)})
            continue
        if label in paths:
            raise ValueError(f"Several property shapes for path {label} on {shape}")
        paths.add(label)
        datatype = graph.value(prop, SH.datatype, any=False)
        value_class = graph.value(prop, SH["class"], any=False)
        if any(
            value is not None and not isinstance(value, URIRef) for value in (datatype, value_class)
        ):
            raise ValueError(f"Datatype and class must be IRIs for {label}")
        values_head = graph.value(prop, SH["in"], any=False)
        unsafe_datatypes = {
            RDF.langString: "the text control cannot preserve language tags",
            XSD.anyURI: "ResearchSpace treats xsd:anyURI as an IRI, not a literal",
        }
        if isinstance(datatype, URIRef) and datatype in unsafe_datatypes:
            read_only.append(
                {"path": label, "reason": f"read-only {datatype}: {unsafe_datatypes[datatype]}"}
            )
            continue
        if datatype is not None and not str(datatype).startswith(str(XSD)) and values_head:
            read_only.append(
                {
                    "path": label,
                    "reason": (
                        f"read-only {datatype}: custom datatype choices require typed selection"
                    ),
                }
            )
            continue
        values = None
        kind: FieldKind
        if values_head is not None:
            members = rdf_list(graph, values_head)
            if any(not isinstance(v, (URIRef, Literal)) for v in members):
                read_only.append({"path": label, "reason": "sh:in contains blank nodes"})
                continue
            for member in members:
                if isinstance(member, URIRef):
                    iri(str(member))
                elif isinstance(member, Literal) and member.datatype:
                    iri(str(member.datatype))
            values = tuple(sorted({member.n3() for member in members}))
            kind = "choice"
        elif datatype is not None:
            kind = "text"
        elif value_class is not None or graph.value(prop, SH.nodeKind) == SH.IRI:
            kind = "link"
        else:
            read_only.append(
                {"path": label, "reason": "no supported datatype, class, IRI or choices"}
            )
            continue
        minimum, maximum = count(graph, prop, SH.minCount, 0), count(graph, prop, SH.maxCount, None)
        if minimum is None:
            raise ValueError(f"Missing minimum cardinality for {label}")
        if maximum is not None and minimum > maximum:
            raise ValueError(f"Inconsistent cardinality for {label}")
        if maximum == 0:
            read_only.append({"path": label, "reason": "sh:maxCount 0 forbids values"})
            continue
        editable.append(
            Field(
                label,
                text(
                    graph,
                    prop,
                    (SH.name, RDFS.label),
                    text(model, URIRef(label), (RDFS.label,), label),
                ),
                text(
                    graph, prop, (SH.description,), text(model, URIRef(label), (RDFS.comment,), "")
                ),
                kind,
                iri(str(datatype)) if datatype is not None else None,
                iri(str(value_class)) if value_class is not None else None,
                values,
                minimum,
                maximum,
            )
        )
    return ClassShape(
        iri(str(shape)),
        graph_name,
        tuple(sorted(editable, key=lambda field: field.path)),
        tuple(sorted(read_only, key=lambda field: (field["path"], field["reason"]))),
    )


def form_page(
    shape: ClassShape,
    publication: str,
    scope: ReleaseScope,
    labels: Labels,
    base: str = APP_BASE,
) -> str:
    fields = [field.definition(scope, labels) for field in shape.editable]
    controls = []
    for field in shape.editable:
        component = {"text": "text", "link": "autocomplete", "choice": "select"}[field.kind]
        tag = f"semantic-form-{component}-input"
        controls.append(f'<{tag} for="{identifier(field.path)}"></{tag}>')
    read_only = "\n".join(
        f"<li>{html.escape(field['path'])}: {html.escape(field['reason'])}</li>"
        for field in shape.read_only
    )
    persistence = {"type": "sparql", "targetGraphIri": publication}
    return f"""{finder_link(base)}
<h1>Propose a correction</h1>
<p>Changes are submitted to DMW for review.</p>
<semantic-form subject='[[urlParam "subject"]]'
 fields='{html.escape(json.dumps(fields, sort_keys=True), quote=True)}'
 persistence='{html.escape(json.dumps(persistence, sort_keys=True), quote=True)}'>
{chr(10).join(controls)}
<button name="submit" class="btn btn-primary">Submit proposal</button>
</semantic-form>
<ul>{read_only}</ul>"""
