# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a158e4-8b47-72f1-84eb-f0010f55c401"
# name = "match_term_candidates"
# description = "Suggest terms from the data model and verified reference ontologies for alignment review, with definitions, trigger phrases and parent terms."
# runtime = "python"
# model_use = "none"
#
# [translations."de"]
# name = "match_term_candidates"
# description = "Schlägt Begriffe aus dem Datenmodell und geprüften Referenzontologien zum Abgleich vor, mit Definitionen, Auslöserphrasen und übergeordneten Begriffen."
# input_labels = {"annotations" = "Annotationen", "properties" = "Annotationseigenschaften", "references" = "Referenzvokabulare", "terms" = "Begriffe", "vocabularies" = "Vokabulartexte"}
# input_descriptions = {"annotations" = "Die geprüften Annotationen, jeweils mit Zitat, Label und Anmerkung.", "properties" = "Die Liste, die angibt, welche Eigenschaften eines Begriffs seine Auslöserphrasen, Beispiele und Anmerkungen enthalten.", "references" = "Die Liste der zu durchsuchenden Referenzvokabulare und welche ihrer Eigenschaften Auslöserphrasen enthalten.", "terms" = "Die Klassen und Eigenschaften des Datenmodells mit ihren Auslöserphrasen.", "vocabularies" = "Der Text jedes Referenzvokabulars, das das Projekt nutzt."}
# setting_labels = {"shortlist" = "Kurzliste"}
# setting_descriptions = {"shortlist" = "Ob nur Begriff, gefundene Wörter, Wert, Grund und Quelle aufgeführt werden; Definitionen und Oberbegriffe liest der Agent bei Bedarf."}
# output_labels = {"candidates" = "Begriffsvorschläge"}
# output_descriptions = {"candidates" = "Begriffe, deren Wörter zu den Annotationen passen, jeweils mit ihrer Herkunft; vollständig auch mit Auslöserphrasen, Definition und Oberbegriffen."}
#
# [inputs.annotations]
# label = "Annotations"
# accepts = ["annotations"]
# required = true
# description = "The reviewed annotations, each with its quote, label and note."
#
# [inputs.properties]
# label = "Annotation properties"
# accepts = ["item"]
# required = true
# description = "The list that says which properties of a term hold its trigger phrases, examples and notes."
#
# [inputs.references]
# label = "Reference vocabularies"
# accepts = ["item"]
# required = true
# description = "The list of reference vocabularies to search, and which of their properties hold trigger phrases."
#
# [inputs.terms]
# label = "Terms"
# accepts = ["term_cards"]
# required = true
# description = "The data model's classes and properties with their trigger phrases."
#
# [inputs.vocabularies]
# label = "Vocabulary texts"
# accepts = ["text_units"]
# required = true
# description = "The text of each reference vocabulary the project uses."
#
# [parameters.shortlist]
# label = "Short list"
# type = "boolean"
# default = false
# description = "Whether to list only each term, the matched words, score, reason and source; the agent reads definitions and parent terms when it needs them."
#
# [outputs.candidates]
# label = "Term suggestions"
# kind = "text"
# description = "Terms whose words match the annotations, each with where it comes from; in full also its trigger phrases, definition and parent terms."
#
# [limits]
# timeout_seconds = 120
# memory_megabytes = 512
# output_megabytes = 1
# ///
# /// script
# requires-python = "==3.12.*"
# dependencies = ["rapidfuzz==3.14.1", "rdflib==7.2.1"]
# [tool.uv]
# exclude-newer = "2026-10-20T00:00:00Z"
# ///

"""Rank labels and curated trigger forms; never infer semantic equivalence."""
import hashlib
import re
import unicodedata
from difflib import SequenceMatcher
from urllib.parse import quote as percent_encoded
from rapidfuzz.fuzz import WRatio
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF, RDFS, OWL, SKOS
from dmw_tool_sdk import read_request, write_result

MAX_TERMS = 20000
FUZZY_FLOOR = 80
"""The least WRatio a fuzzy match counts at."""
SUPPORTING_WORD = 4
"""The fewest letters a word needs to support a fuzzy match: a shared "de" or "la" supports none."""
ALIKE = 0.8
"""How alike two such words must be, as difflib's ratio: an inflected form ("scriptoris" for
"scriptor") is."""


def fail(message):
    raise ValueError(message)


def item_data(value):
    content = value["content"]
    if content.get("kind") != "artifact":
        fail("Expected an artifact item.")
    return content["content"]


def literal_text(value):
    if isinstance(value, str):
        return value
    if isinstance(value, dict) and isinstance(value.get("text"), str):
        return value["text"]
    fail("Expected a literal text value.")


def texts(value):
    if value is None:
        return []
    values = value if isinstance(value, list) else [value]
    return sorted({literal_text(v) for v in values if literal_text(v).strip()})


def normalise(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def cell(value, maximum=500):
    """Text that reads as itself in a GFM table cell. The colon is escaped too: a GFM renderer
    links a bare URL as written and shows any escape in it, so no URL may stay bare."""
    value = " ".join(str(value).split())
    if maximum is not None:
        value = value[:maximum] + ("…" if len(value) > maximum else "")
    for character in "&<>|\\" + chr(96) + "[]*_:":
        value = value.replace(character, "&#" + str(ord(character)) + ";")
    return value


def term_link(iri, label):
    """A term as its label, linked to its exact IRI: in a link destination the IRI needs no
    escapes but those that keep it one destination in one table cell."""
    destination = re.sub(r"[\\<>&|]", lambda match: "\\" + match.group(), iri)
    destination = re.sub(r"\s", lambda match: percent_encoded(match.group()), destination)
    return f"[{cell(label)}](<{destination}>)"


def roles_from(item):
    roles = item_data(item).get("roles", {})
    for name in ("trigger", "example", "note"):
        values = roles.get(name)
        if not isinstance(values, list) or not all(
            isinstance(v, str) and ":" in v for v in values
        ):
            fail("Term properties must supply trigger, example and note IRI lists.")
    if not roles["trigger"]:
        fail("At least one trigger property is required.")
    return roles


def core_records(cards, roles):
    if not isinstance(cards, list) or len(cards) > MAX_TERMS:
        fail("Core term cards exceed the supported limit.")
    records = []
    for card in cards:
        iri = card["iri"]
        if not isinstance(iri, str) or len(iri) > 2048:
            fail("Invalid core term IRI.")
        labels = texts(card.get("labels"))
        annotations = card.get("annotations", {})
        triggers = sorted({
            form for prop in roles["trigger"]
            for form in texts(annotations.get(prop))
        })
        forms = labels + triggers
        definitions = texts(card.get("definition"))
        records.append({
            "iri": iri, "label": labels[0] if labels else iri,
            "forms": sorted(set(forms)), "triggers": triggers,
            "parents": sorted(set(card.get("parents", []))),
            "definition": "\n\n".join(definitions),
        })
    return records


def read_references(request, roles):
    """The terms of each vocabulary the settings name, from its Turtle as DMW sent it by
    reference: units `<artifact version>#part-<n>`, whose digests the connector checked,
    joined in unit order."""
    vocabularies = item_data(request["inputs"]["references"]).get("vocabularies")
    if not isinstance(vocabularies, list) or not 1 <= len(vocabularies) <= 4:
        fail("Reference settings must contain one to four vocabularies.")
    parts = {}
    for unit in sorted(request["inputs"]["vocabularies"], key=lambda unit: unit["unit"]):
        version, mark, _ = unit["unit"].rpartition("#part-")
        if not mark:
            fail("A reference vocabulary unit names no part.")
        parts.setdefault(version.split("@", 1)[0], {}).setdefault(version, []).append(unit["text"])
    texts = {}
    for artifact, versions in parts.items():
        if len(versions) != 1:
            fail("Two versions of the same reference vocabulary were sent.")
        ((version, chunks),) = versions.items()
        turtle = "".join(chunks)
        digest = "sha256:" + hashlib.sha256(turtle.encode("utf-8")).hexdigest()
        texts[artifact] = {"unit": version, "text": turtle, "text_sha256": digest}
    records, provenance = [], []
    for vocabulary in vocabularies:
        if not isinstance(vocabulary, dict):
            fail("Invalid reference vocabulary settings.")
        for key in ("name", "artifact"):
            if not isinstance(vocabulary.get(key), str) or not vocabulary[key]:
                fail("Each reference needs name and artifact.")
        trigger_properties = vocabulary.get("trigger_properties", roles["trigger"])
        if not isinstance(trigger_properties, list) or not all(
            isinstance(prop, str)
            and re.fullmatch(r"[A-Za-z][A-Za-z0-9+.-]*:[^\s<>\"{}|^`\\\x00-\x20\x7f]+", prop)
            and not re.search(r"%(?![0-9A-Fa-f]{2})", prop)
            for prop in trigger_properties
        ):
            fail("Reference trigger_properties must be a list of absolute IRIs.")
        unit = texts.get(vocabulary["artifact"])
        if unit is None:
            fail(f"DMW sent no Turtle for the reference vocabulary {vocabulary['name']}.")
        graph = Graph()
        # Turtle does not dereference owl:imports.
        graph.parse(data=unit["text"], format="turtle", publicID="urn:reference:")
        if len(graph) > 100000:
            fail("Reference vocabulary exceeds the triple limit.")
        term_types = (OWL.Class, RDFS.Class, RDF.Property, OWL.ObjectProperty,
                      OWL.DatatypeProperty, OWL.AnnotationProperty, SKOS.Concept,
                      OWL.NamedIndividual)
        individuals = {
            subject for subject in graph.subjects(RDF.type, OWL.NamedIndividual)
            if not any((subject, RDF.type, kind) in graph for kind in term_types[:-1])
        }
        subjects = sorted({
            subject for kind in term_types
            for subject in graph.subjects(RDF.type, kind)
            if isinstance(subject, URIRef)
        }, key=str)
        if len(subjects) + len(records) > MAX_TERMS:
            fail("Reference terms exceed the supported limit.")
        for subject in subjects:
            labels = sorted({
                str(value) for prop in (RDFS.label, SKOS.prefLabel, SKOS.altLabel)
                for value in graph.objects(subject, prop)
                if isinstance(value, Literal) and str(value).strip()
            })
            triggers = sorted({
                str(value) for prop in trigger_properties
                for value in graph.objects(subject, URIRef(prop))
                if isinstance(value, Literal) and str(value).strip()
            })
            definitions = sorted({
                str(value) for value in graph.objects(subject, SKOS.definition)
                if isinstance(value, Literal) and str(value).strip()
            })
            if not definitions:
                definitions = sorted({
                    str(value) for value in graph.objects(subject, RDFS.comment)
                    if isinstance(value, Literal) and str(value).strip()
                })
            parents = sorted({
                str(value) for prop in (RDFS.subClassOf, RDFS.subPropertyOf, SKOS.broader)
                for value in graph.objects(subject, prop)
                if isinstance(value, URIRef)
            })
            records.append({
                "iri": str(subject), "label": labels[0] if labels else str(subject),
                "forms": sorted(set(labels + triggers)), "triggers": triggers,
                "parents": parents,
                "definition": "\n\n".join(definitions),
                "reference": vocabulary["name"],
                "individual": subject in individuals,
            })
        provenance.append((vocabulary, unit["unit"], unit["text_sha256"]))
    return records, provenance


def is_word(character):
    """A regex word character: alphanumeric as str.isalnum() says, or the underscore."""
    return character.isalnum() or character == "_"


def edge_match(text, form):
    """Whether `form` starts or ends `text` at a word boundary. Both are normalised, so a
    single line; string checks instead of a regex compiled for every pair."""
    if text == form:
        return True
    if text.startswith(form) and (len(text) == len(form) or not is_word(text[len(form)])):
        return True
    start = len(text) - len(form)
    return text.endswith(form) and (start == 0 or not is_word(text[start - 1]))


def supports(query, form):
    """Whether a word of the quote and one of the form, each of SUPPORTING_WORD letters or
    more, are alike: partial token sets score a lone shared "de" 100, which is no evidence."""
    words = [set(re.findall(rf"\w{{{SUPPORTING_WORD},}}", text)) for text in (query, form)]
    return any(
        mine == theirs or SequenceMatcher(None, mine, theirs).ratio() >= ALIKE
        for mine in words[0] for theirs in words[1]
    )


def rank(quote, records):
    query, ranked = normalise(quote), []
    priorities = {"trigger": 0, "trigger prefix": 1, "part of a trigger": 1, "fuzzy": 2}
    for record in records:
        if not record["forms"]:
            continue
        matches = []
        for form in record["triggers"]:
            trigger = normalise(form)
            # Only a quote that holds the whole trigger is full evidence; a quote that is one
            # edge word of a longer trigger ("dux" of "Bavarie dux") is partial (TR2-A-08).
            if edge_match(query, trigger):
                matches.append((100, form, "trigger"))
            elif query.rstrip(".") and trigger.startswith(query.rstrip(".")):
                matches.append((95, form, "trigger prefix"))
            elif edge_match(trigger, query):
                matches.append((90, form, "part of a trigger"))
        if not matches:
            matches = [
                (score, form, "fuzzy") for form in record["forms"]
                if supports(query, normalise(form))
                and (score := WRatio(query, normalise(form))) >= FUZZY_FLOOR
            ]
            if not matches:
                continue  # no candidate rather than a weak one (RT-1)
        score, form, reason = sorted(
            matches, key=lambda value: (priorities[value[2]], -value[0], value[1])
        )[0]
        ranked.append((score, record["iri"], form, record, reason))
    return sorted(ranked, key=lambda row: (priorities[row[4]], -row[0], row[1],
                                          row[2], row[3].get("reference", "")))[:3]


def render(value, core, references, provenance, shortlist=False):
    if not isinstance(value, dict) or not isinstance(value.get("annotations"), list):
        fail("Expected a reviewed annotations object with an annotations list.")
    annotations = value["annotations"]
    quotes = []
    for annotation in annotations:
        if not isinstance(annotation, dict) or not all(
            isinstance(annotation.get(key), str) for key in ("quote", "label", "note")
        ):
            fail("Every reviewed annotation needs quote, label and note strings.")
        quote = annotation["quote"]
        if not quote.strip() or len(quote) > 1024:
            fail("Quotes must be nonempty and at most 1024 characters.")
        if quote not in quotes:
            quotes.append(quote)
    if len(quotes) > 40:
        fail("At most forty distinct quotes are supported; split the reviewed batch.")
    # How to read these tables is the ontology-lookup skill's, which every step that reads
    # them loads; the output holds only what a person reviews.
    lines = ["# Term candidates", "", "## Reference vocabularies read", ""]
    for vocabulary, version, digest in provenance:
        lines.append(
            f'- {cell(vocabulary["name"])} — artifact version: {cell(version)}; '
            f'Turtle {digest}.'
        )
    labels = {record["iri"]: record["label"] for record in core + references}
    columns = (["Term", "Matched form", "Score", "Reason", "Source"] if shortlist
               else ["Term", "Matched form", "All trigger forms", "Score", "Reason",
                     "Superclass / superproperty / broader", "Whole definitions", "Source"])
    for quote in quotes:
        lines.extend(["", f"## Quote: {cell(quote, 1024)}", "", "| " + " | ".join(columns) + " |",
                      "|" + "|".join("---:" if name == "Score" else "---" for name in columns) + "|"])
        for source, records in (("data model", core), ("reference vocabularies", references)):
            rows = rank(quote, records)
            for score, iri, form, record, reason in rows:
                parents = "; ".join(term_link(parent, labels.get(parent, parent))
                                    for parent in record["parents"])
                kind = " (individual)" if record.get("individual") else ""
                values = {"Term": term_link(iri, record["label"]) + kind,
                          "Matched form": cell(form),
                          "All trigger forms": cell("; ".join(record["triggers"]) or "—", None),
                          "Score": f"{score:.2f}", "Reason": reason,
                          "Superclass / superproperty / broader": parents or "—",
                          "Whole definitions": cell(record["definition"] or "—", None),
                          "Source": cell(record.get("reference", source))}
                lines.append("| " + " | ".join(values[name] for name in columns) + " |")
            if not rows:
                empty = ["—"] * len(columns)
                empty[0], empty[-1] = "No labelled or triggered terms", source
                lines.append("| " + " | ".join(empty) + " |")
    result = "\n".join(lines) + "\n"
    if len(result.encode("utf-8")) > 192 * 1024:
        fail("Candidate output exceeds 192 KiB; split the reviewed annotation batch.")
    return result


def main():
    request = read_request()
    roles = roles_from(request["inputs"]["properties"])
    core = core_records(request["inputs"]["terms"], roles)
    references, provenance = read_references(request, roles)
    write_result({"candidates": render(
        request["inputs"]["annotations"], core, references, provenance,
        request["parameters"]["shortlist"])})


if __name__ == "__main__":
    main()
