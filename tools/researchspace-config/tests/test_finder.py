"""M3-9-C13: one generated Finder searches every configured label predicate."""

import html
import re
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

from rdflib import Dataset, URIRef

from dmw_researchspace.generate import BASE, generate


def test_finder_uses_model_labels_and_links_from_resource_pages(tmp_path: Path) -> None:
    # Spec: M3-9-C13 includes mention surface forms in model-driven resource search.
    release = tmp_path / "release.trig"
    release.write_text("""@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
<urn:fictional:publication> { <urn:fictional:publication>
 <http://purl.org/dc/terms/hasPart> <urn:fictional:model>, <urn:fictional:data> . }
<urn:fictional:model> {
 <urn:fictional:Mention> a <http://www.w3.org/2002/07/owl#Class> .
 <urn:fictional:surface> rdfs:subPropertyOf rdfs:label .
}
<urn:fictional:data> { <urn:fictional:mention> a <urn:fictional:Mention> ;
 <urn:fictional:surface> "Abeken fictional mention" . }
""")
    config = tmp_path / "labels.toml"
    config.write_text('label_predicates = ["http://www.w3.org/2000/01/rdf-schema#label"]')
    generate(
        release, config, tmp_path / "out", ["urn:fictional:model"], "urn:fictional:publication"
    )
    templates = tmp_path / "out/data/templates"
    finder = (templates / (quote(BASE + "Finder", safe="") + ".html")).read_text()
    assert "Search resources" in finder
    queries = [html.unescape(query) for query in re.findall("query='([^']*)'", finder)]
    search = next(query for query in queries if "?__token__" in query)
    assert "<urn:fictional:surface>" in search
    # The QLever text match is verified live; execute the same label join offline.
    join = re.sub(r"\?text <[^>]+contains-word>.*?contains-entity> \?label \.", "", search)
    data = Dataset(default_union=True)
    data.parse(release, format="trig")
    rows = list(data.query(join))
    assert rows and rows[0][0] == URIRef("urn:fictional:mention")  # type: ignore[index]
    resource = (
        templates / (quote("Template:urn:fictional:Mention", safe="") + ".html")
    ).read_text()
    links = re.findall('href="([^"]*)"', resource)
    assert any(parse_qs(urlsplit(link).query).get("uri") == [BASE + "Finder"] for link in links)
