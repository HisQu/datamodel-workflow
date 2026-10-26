"""Read-only ResearchSpace pages for release individuals and model terms.

Every value, label and provenance record is read from the selected release's graphs
(Q-137 (a)). Each predicate shows once, under one label in the UI language; linked
resources show their label and link to their page, with the IRI as a secondary detail.
"""

import html

from rdflib import DCTERMS, PROV, RDF, Literal

from dmw_researchspace.finder import APP_BASE, finder_link
from dmw_researchspace.forms import identifier
from dmw_researchspace.labels import Labels, local_name
from dmw_researchspace.release_scope import ReleaseScope

BASE = APP_BASE
LINK = 'rel="noopener noreferrer"'

TITLE = "{{#each bindings}}{{label.value}}{{/each}}"
VALUES = """<dl>{{#each bindings}}
{{#ifCond first.value "==" "true"}}<dt><semantic-link iri="{{property.value}}">\
{{propertyLabel.value}}</semantic-link></dt>{{/ifCond}}
<dd>{{#if (isIri value)}}<semantic-link iri="{{value.value}}">{{valueLabel.value}}</semantic-link>\
<small class="text-muted"> ({{value.value}})</small>{{else}}{{valueLabel.value}}{{/if}}</dd>
{{/each}}</dl>"""
PROVENANCE = (
    '{{#each bindings}}<p class="text-muted">Provenance: recorded by '
    f'<a href="{{{{who.value}}}}" {LINK}>{{{{whoName.value}}}}</a> from a '
    f'<a href="{{{{result.value}}}}" {LINK}>Thread result</a> on '
    '{{dateTimeFormat when.value "LLL"}}</p>{{/each}}'
)


def title_query(labels: Labels, scope: ReleaseScope) -> str:
    """The page resource's best label, or its local name."""
    names = scope.pattern(f"?? {labels.path} ?name", "?labelGraph")
    return (
        f"SELECT ?label WHERE {{ {{ SELECT (MIN(?candidate) AS ?key) WHERE {{ {names} "
        f"BIND({labels.key('?name')} AS ?candidate) }} }} "
        f"BIND(COALESCE({labels.text('?key')}, {local_name('??')}) AS ?label) }}"
    )


def values_query(labels: Labels, scope: ReleaseScope) -> str:
    """One row per distinct value, ordered by predicate; `?first` marks a predicate's
    first row, so the page shows each predicate's label once.

    Language-tagged values follow the UI languages like labels do: a predicate shows only
    its tagged values in the best language it has. Other values always show.
    """
    property_names = scope.pattern(f"?property {labels.path} ?propertyName", "?propertyGraph")
    value_names = scope.pattern(f"?value {labels.path} ?valueName", "?valueGraph")
    best_language = (
        "OPTIONAL { SELECT ?property (MIN(?tagRank) AS ?bestRank) WHERE { "
        + scope.pattern("?? ?property ?tagged", "?taggedGraph")
        + ' FILTER(isLiteral(?tagged) && LANG(?tagged) != "") '
        f"BIND({labels.rank('?tagged')} AS ?tagRank) }} GROUP BY ?property }} "
    )
    rows = (
        "{ SELECT ?property ?propertyLabel ?value ?valueLabel ?sortKey WHERE { "
        "{ SELECT ?property ?value (MIN(?propertyCandidate) AS ?propertyKey) "
        "(MIN(?valueCandidate) AS ?valueKey) WHERE { "
        + scope.pattern("?? ?property ?value", "?graph")
        + f" {best_language}"
        + ' FILTER(!isLiteral(?value) || LANG(?value) = "" || '
        + f"{labels.rank('?value')} = ?bestRank)"
        + f" OPTIONAL {{ {property_names} }} OPTIONAL {{ {value_names} }} "
        f"BIND({labels.key('?propertyName')} AS ?propertyCandidate) "
        f"BIND({labels.key('?valueName')} AS ?valueCandidate) "
        "} GROUP BY ?property ?value } "
        f"BIND(COALESCE({labels.text('?propertyKey')}, {local_name('?property')}) "
        "AS ?propertyLabel) "
        f"BIND(IF(isIRI(?value), COALESCE({labels.text('?valueKey')}, "
        f"{local_name('?value')}), STR(?value)) AS ?valueLabel) "
        # The full term keeps the key unique when two values read the same.
        'BIND(CONCAT(LCASE(?valueLabel), " ", STR(?value), " ", '
        'IF(isLiteral(?value), CONCAT(LANG(?value), STR(DATATYPE(?value))), "")) AS ?sortKey) '
        "} }"
    )
    first = (
        "{ SELECT ?property (MIN(?sortKey) AS ?firstKey) WHERE { "
        + rows
        + " } GROUP BY ?property }"
    )
    return (
        f"SELECT ?property ?propertyLabel ?value ?valueLabel ?first WHERE {{ {rows} {first} "
        "BIND(LCASE(?propertyLabel) AS ?propertySort) BIND(?sortKey = ?firstKey AS ?first) } "
        "ORDER BY ?propertySort ?property ?sortKey"
    )


def provenance_query(labels: Labels, scope: ReleaseScope) -> str:
    """Who, which Thread result and when, joined only from the release's provenance graphs.

    An agent shows its release label; an unlabelled person shows as "a DMW user".
    """
    assertion = scope.pattern("?? ?property ?value .", "?assertion")
    provenance = scope.pattern(
        f"?assertion <{PROV.has_provenance}> ?provenance ; "
        f"<{DCTERMS.source}> ?result ; <{PROV.generatedAtTime}> ?when ; "
        f"<{PROV.wasGeneratedBy}> ?activity . "
        f"?activity <{PROV.wasAssociatedWith}> ?who .",
        "?provenance",
    )
    names = scope.pattern(f"?who {labels.path} ?whoName", "?whoGraph")
    person = scope.pattern(f"?who <{RDF.type}> <{PROV.Person}>", "?personGraph")
    return (
        "SELECT ?who ?whoName ?result ?when WHERE { "
        "{ SELECT ?who ?result ?when (MIN(?candidate) AS ?key) (SAMPLE(?kind) AS ?agentKind) "
        f"WHERE {{ {assertion} {provenance} OPTIONAL {{ {names} }} "
        f"BIND({labels.key('?whoName')} AS ?candidate) "
        f'OPTIONAL {{ {person} BIND("person" AS ?kind) }} }} GROUP BY ?who ?result ?when }} '
        f"BIND(COALESCE({labels.text('?key')}, "
        'IF(BOUND(?agentKind), "a DMW user", "a DMW agent")) AS ?whoName) '
        # An empty grouped input must give no row (RDFLib yields one unbound group).
        "FILTER(BOUND(?who)) } "
        "ORDER BY ?when ?result ?who"
    )


def query(sparql: str, template: str) -> str:
    return (
        f"<semantic-query query='{html.escape(sparql, quote=True)}' "
        f"template='{html.escape(template, quote=True)}'></semantic-query>"
    )


def resource_page(
    labels: Labels,
    scope: ReleaseScope,
    type_iri: str | None = None,
    *,
    model_graphs: list[str] | None = None,
    dmw_origin: str | None = None,
    base: str = BASE,
) -> str:
    actions = [f'<a class="btn btn-default" href="[[this]]" {LINK}>Open in DMW</a>']
    if type_iri is not None:
        actions.append(
            f'<semantic-link class="btn btn-default" iri="{base}forms/{identifier(type_iri)}" '
            'urlqueryparam-subject="[[this]]">Open form</semantic-link>'
        )
    elif model_graphs is None:
        if dmw_origin is None:
            actions.append(f'<a href="[[this]]" {LINK}>Correct in DMW</a>')
        else:
            dmw = (
                "SELECT ?dmw WHERE { BIND(IRI(CONCAT("
                + Literal(dmw_origin).n3()
                + ', REPLACE(STR(??), "^https?://[^/]+", ""))) AS ?dmw) }'
            )
            actions.append(query(dmw, f'<a href="{{{{dmw.value}}}}" {LINK}>Correct in DMW</a>'))
    if model_graphs:
        # Model terms link to their containing release model graph (the DMW item version).
        actions = [
            f'<a class="btn btn-default" href="{html.escape(name, quote=True)}" {LINK}>'
            "Open in DMW</a> "
            f'<a class="btn btn-default" href="{html.escape(name, quote=True)}" {LINK}>'
            "Propose a data model change in DMW</a> "
            f'<small class="text-muted"> ({html.escape(name)})</small>'
            for name in model_graphs
        ]
    provenance = ""
    if model_graphs is None:
        provenance = query(provenance_query(labels, scope), PROVENANCE)
    return f"""<div class="page__body">
{finder_link(base)}
<h1>{query(title_query(labels, scope), TITLE)}</h1>
<p><small class="text-muted">[[this]]</small></p>
<p>{" ".join(actions)}</p>
{query(values_query(labels, scope), VALUES)}
{provenance}
</div>"""
