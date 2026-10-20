import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import pytest
from rdflib import Dataset, Literal, URIRef

from dmw_researchspace.prepare import MANIFEST, WAR_PREFIX, Entry, verified_overrides
from dmw_researchspace.rewrite import rewrite


def test_search_service_scores_and_multiple_queries() -> None:
    snippet = b"""<fictional-widget>
    SERVICE <http://www.bigdata.com/rdf/search#search> {
      ?label bds:search ?__token__; bds:minRelevance "0.3";
        bds:relevance ?score; bds:matchAllTerms "true".
    }
    $other bds:search ?__token__; bds:matchAllTerms "true".
    </fictional-widget>"""
    result = rewrite(snippet, trig=False, expected=2).decode()
    assert "SERVICE" not in result and "bds:" not in result
    assert "contains-word> ?__token__" in result
    assert "contains-entity> ?label" in result and "contains-entity> $other" in result
    assert "?dmwText1" in result and "?dmwText2" in result
    assert "BIND(1 AS ?score)" in result
    assert result.startswith("<fictional-widget>")


def test_tutorial_quotes_and_prefix_search() -> None:
    snippet = rb"""query='?label bds:search \"*?token*\" ;
        bds:minRelevance \"0.5\" ; bds:matchAllTerms \"true\" .' """
    result = rewrite(snippet, trig=False, expected=1)
    assert rb"contains-word> \"?token*\"" in result
    assert b"bds:" not in result


def test_trig_nested_json_and_plain_query_literals() -> None:
    data = Dataset()
    graph = data.graph(URIRef("urn:fictional:graph"))
    query = '?label bds:search "*?token*"; bds:matchAllTerms "true".'
    graph.add((URIRef("urn:fictional:plain"), URIRef("urn:query"), Literal(query)))
    nested = json.dumps({"patterns": [{"query": query}], "caption": "Fictional"})
    graph.add((URIRef("urn:fictional:nested"), URIRef("urn:query"), Literal(nested)))
    result = rewrite(data.serialize(format="trig").encode(), trig=True, expected=2)
    rewritten = Dataset()
    rewritten.parse(data=result.decode(), format="trig")
    values = [str(obj) for _, _, obj, _ in rewritten.quads()]
    assert all("contains-entity> ?label" in obj for obj in values)
    configuration = json.loads(next(obj for obj in values if obj.startswith("{")))
    assert configuration["caption"] == "Fictional"
    assert "contains-word" in configuration["patterns"][0]["query"]


def test_unrecognized_search_fails_loudly() -> None:
    with pytest.raises(ValueError, match="rewrite mismatch"):
        rewrite(b'?label bds:search "fictional" .', trig=False, expected=2)


def test_manifest_checks_raw_upstream_digest_before_rewrite(tmp_path: Path) -> None:
    raw = b'?label bds:search ?__token__; bds:matchAllTerms "true".'
    source = "default/data/templates/fictional.html"
    entry: Entry = {"source": source, "queries": 1, "sha256": hashlib.sha256(raw).hexdigest()}
    archive = tmp_path / "fictional.war"
    with ZipFile(archive, "w") as war:
        war.writestr(WAR_PREFIX + source, raw)
    result = verified_overrides(archive, [entry])
    assert b"contains-word" in result[Path("data/templates/fictional.html")]
    with ZipFile(archive, "w") as war:
        war.writestr(WAR_PREFIX + source, raw + b" changed")
    with pytest.raises(ValueError, match="SHA-256 mismatch.*fictional.html"):
        verified_overrides(archive, [entry])


def test_manifest_has_only_pinned_metadata() -> None:
    entries = json.loads(MANIFEST.read_text())
    assert len(entries) == 22
    assert sum(entry["queries"] for entry in entries) == 30
    assert all(len(bytes.fromhex(entry["sha256"])) == 32 for entry in entries)
    assert list(MANIFEST.parent.iterdir()) == [MANIFEST]
