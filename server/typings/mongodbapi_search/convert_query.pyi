# The colleague's search language ships no types; DMW states the entry point it calls.
from collections.abc import Sequence

def query_to_mongodb(
    ast: dict[str, object],
    path: Sequence[str],
    exact_analyzer: str,
    partial_words: bool = False,
    scoring_option: str | None = None,
) -> dict[str, object]: ...
