"""Label lookups shared by generated pages, forms and search."""


def label_path(predicates: list[str]) -> str:
    """The SPARQL alternative path over the configured and discovered label predicates."""
    return "|".join(f"<{predicate}>" for predicate in predicates)
