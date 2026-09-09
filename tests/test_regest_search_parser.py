import pytest

from src.datamodel_workflow.regest_search_parser import parse_regest_search_query


@pytest.mark.parametrize(
    "query, expected",
    [
        (
            "Henricus",
            {"type": "phrase", "value": "Henricus"},
        ),
        (
            "Andreas",
            {"type": "phrase", "value": "Andreas"},
        ),
        (
            "Ortenburg",
            {"type": "phrase", "value": "Ortenburg"},
        ),
        (
            "Henricus de Bocholdia",
            {
                "type": "and",
                "children": [
                    {"type": "phrase", "value": "Henricus"},
                    {"type": "phrase", "value": "de"},
                    {"type": "phrase", "value": "Bocholdia"},
                ],
            },
        ),
        (
            "Henricus AND Bocholdia",
            {
                "type": "and",
                "children": [
                    {"type": "phrase", "value": "Henricus"},
                    {"type": "phrase", "value": "Bocholdia"},
                ],
            },
        ),
        (
            "Henricus OR Friderich",
            {
                "type": "or",
                "children": [
                    {"type": "phrase", "value": "Henricus"},
                    {"type": "phrase", "value": "Friderich"},
                ],
            },
        ),
        (
            '"Henricus de Bocholdia"',
            {"type": "phrase", "value": "Henricus de Bocholdia"},
        ),
        (
            '"Henricus de Bocholdia"~3',
            {
                'type': 'and', 
                'children': [
                    {'type': 'fuzzy', 'value': 'Henricus', 'distance': 2}, 
                    {'type': 'fuzzy', 'value': 'de', 'distance': 2}, 
                    {'type': 'fuzzy', 'value': 'Bocholdia', 'distance': 2}
                ]
            }
        ),
        (
            'Friderich~2',
            {"type": "fuzzy", "value": "Friderich", "distance": 2},
        ),
        (
            '"Friedrich"~2',
            {"type": "fuzzy", "value": "Friedrich", "distance": 2},
        ),
        (
            'Friderich~1 AND "Henricus"',
            {
                "type": "and",
                "children": [
                    {"type": "fuzzy", "value": "Friderich", "distance": 1},
                    {"type": "phrase", "value": "Henricus"},
                ],
            },
        ),
        (
            "",
            None,
        ),
        (
            'Friderich~ and "Henrich',
            {
                "type": "and",
                "children": [
                    {"type": "fuzzy", "value": "Friderich", "distance": 2},
                    {"type": "phrase", "value": "Henrich"},
                ],
            },
        ),
    ],
)
def test_regest_search_parser(query, expected):
    assert parse_regest_search_query(query) == expected
