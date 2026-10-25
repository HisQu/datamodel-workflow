"""A visible, model-label search using ResearchSpace's existing search components."""

import html
from urllib.parse import quote

from dmw_researchspace.labels import label_path
from dmw_researchspace.release_scope import ReleaseScope

FINDER = "http://www.researchspace.org/resource/dmw/Finder"
FINDER_LINK = f'<a href="/resource/?uri={quote(FINDER, safe="")}">Search resources</a>'


def finder_page(labels: list[str], scope: ReleaseScope) -> str:
    match = scope.pattern(
        f"?subject {label_path(labels)} ?label . FILTER(isIRI(?subject) && isLiteral(?label))"
    )
    query = (
        f"SELECT DISTINCT ?subject WHERE {{ {match} "
        "?text <http://qlever.cs.uni-freiburg.de/builtin-functions/contains-word> ?__token__ ; "
        "<http://qlever.cs.uni-freiburg.de/builtin-functions/contains-entity> ?label . }"
    )
    results = f"SELECT DISTINCT ?subject ?label WHERE {{ {match} }} ORDER BY ?label ?subject"
    return f"""<div class="page__body">
<h1>Search resources</h1>
<p>Search model labels and mention surface forms. Enter a word or word prefix.</p>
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
