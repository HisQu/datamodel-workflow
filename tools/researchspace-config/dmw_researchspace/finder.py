"""A visible, model-label search using ResearchSpace's existing search components."""

import html
from urllib.parse import quote

from dmw_researchspace.labels import Labels
from dmw_researchspace.release_scope import ReleaseScope

APP_BASE = "http://www.researchspace.org/resource/dmw/"
"""Where generated pages, forms and configurations live; a project's are under
`projects/<key>/`, so several projects share one ResearchSpace (K-13)."""
FINDER = APP_BASE + "Finder"


def app_base(project_key: str | None) -> str:
    if project_key is None:
        return APP_BASE
    if not project_key or not all(c.isascii() and (c.isalnum() or c in "-_") for c in project_key):
        raise ValueError("A project key holds only ASCII letters, digits, '-' and '_'")
    return f"{APP_BASE}projects/{project_key}/"


def finder_link(base: str = APP_BASE) -> str:
    return f'<a href="/resource/?uri={quote(base + "Finder", safe="")}">Search resources</a>'


def finder_page(labels: Labels, scope: ReleaseScope) -> str:
    match = scope.pattern(
        f"?subject {labels.path} ?label . FILTER(isIRI(?subject) && isLiteral(?label))"
    )
    query = (
        f"SELECT DISTINCT ?subject WHERE {{ {match} "
        "?text <http://qlever.cs.uni-freiburg.de/builtin-functions/contains-word> ?__token__ ; "
        "<http://qlever.cs.uni-freiburg.de/builtin-functions/contains-entity> ?label . }"
    )
    results = f"SELECT DISTINCT ?subject ?label WHERE {{ {match} }} ORDER BY ?label ?subject"
    return f"""<div class="page__body">
<h1>Search resources</h1>
<p>Search data model labels and mention surface forms. Enter a word or word prefix.</p>
<semantic-search>
  <semantic-search-query-keyword query='{html.escape(query, quote=True)}'
    placeholder="Search resources" debounce=500></semantic-search-query-keyword>
  <semantic-search-result-holder>
    <semantic-search-result>
      <semantic-table id="dmw-finder-results" query='{html.escape(results, quote=True)}'
        tuple-template='{{{{> hit}}}}' options='{{"showFilter": false}}'>
        <template id="hit"><p>
          <semantic-link iri="{{{{subject.value}}}}">{{{{label.value}}}}</semantic-link>
          <code>{{{{subject.value}}}}</code></p></template>
      </semantic-table>
    </semantic-search-result>
  </semantic-search-result-holder>
</semantic-search>
</div>"""
