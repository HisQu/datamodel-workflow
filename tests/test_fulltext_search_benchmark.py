from scripts.benchmark_fulltext_search import _build_url, _percentile_95


def test_build_url_matches_frontend_initial_search_request():
    url = _build_url(
        "http://localhost:8000/",
        "Henricus AND Bocholdia",
        page=1,
        page_size=20,
        branch="main",
        regest_type="all",
        known_total=None,
    )

    assert url == (
        "http://localhost:8000/api/regests/fulltext/"
        "Henricus%20AND%20Bocholdia?page=1&page_size=20&branch=main"
    )


def test_build_url_includes_type_and_known_total_for_later_page():
    url = _build_url(
        "http://localhost:8000",
        '"Henricus" AND Bocholdia',
        page=2,
        page_size=20,
        branch="review branch",
        regest_type="ontology",
        known_total=42,
    )

    assert url == (
        "http://localhost:8000/api/regests/fulltext/"
        "%22Henricus%22%20AND%20Bocholdia?page=2&page_size=20"
        "&branch=review+branch&regest_type=ontology&known_total=42"
    )


def test_percentile_95_uses_nearest_rank():
    assert _percentile_95([float(value) for value in range(1, 21)]) == 19
