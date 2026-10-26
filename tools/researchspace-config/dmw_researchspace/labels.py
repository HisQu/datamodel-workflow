"""Label lookups shared by generated pages, forms and search.

Generated queries pick one label per resource themselves: ResearchSpace's label service
reads every graph, and generated reads must stay inside the release (Q-137 (a)).
"""

import re
from dataclasses import dataclass

from dmw_researchspace.release_scope import ReleaseScope

LANGUAGE_TAG = re.compile(r"[a-z]{2,3}(-[a-z0-9]{1,8})*")
# ResearchSpace's UI language when ui.prop names none (pinned v4.1.0, api/services/language.ts).
DEFAULT_UI_LANGUAGES = ("en",)


def label_path(predicates: list[str]) -> str:
    """The SPARQL alternative path over the configured and discovered label predicates."""
    return "|".join(f"<{predicate}>" for predicate in predicates)


def local_name(term: str) -> str:
    """ResearchSpace's own fallback for an unlabelled IRI: its last path segment."""
    return f'REPLACE(STR({term}), "^.*[/#]", "")'


@dataclass(frozen=True)
class Labels:
    """Label predicates and the UI languages, most preferred first."""

    predicates: tuple[str, ...]
    languages: tuple[str, ...] = DEFAULT_UI_LANGUAGES

    def __post_init__(self) -> None:
        if not self.predicates:
            raise ValueError("At least one label predicate is required")
        if not self.languages or any(not LANGUAGE_TAG.fullmatch(tag) for tag in self.languages):
            raise ValueError("UI languages must be lower-case BCP 47 tags such as en or de-at")

    @property
    def path(self) -> str:
        return label_path(list(self.predicates))

    @property
    def _width(self) -> int:
        return len(str(len(self.languages) + 1))

    def rank(self, literal: str) -> str:
        """A literal's language preference as a fixed-width string; lower is better.

        Ranks follow the UI languages (a tag also matches its subtags), then untagged
        literals, then any other language. Unbound or non-literal terms give no rank.
        """
        tag = f"LCASE(LANG({literal}))"
        rank = f'IF({tag} = "", "{len(self.languages):0{self._width}}", '
        rank += f'"{len(self.languages) + 1:0{self._width}}")'
        for index, language in reversed(list(enumerate(self.languages))):
            matches = f'{tag} = "{language}" || STRSTARTS({tag}, "{language}-")'
            rank = f'IF({matches}, "{index:0{self._width}}", {rank})'
        return rank

    def key(self, name: str) -> str:
        """A sortable key: the label's language rank, then its text. MIN picks the best."""
        return f"CONCAT({self.rank(name)}, STR({name}))"

    def text(self, key: str) -> str:
        """The label text of a key built by `key`."""
        return f"SUBSTR({key}, {self._width + 1})"

    def best(
        self,
        scope: ReleaseScope,
        values: str,
        *,
        variable: str = "?value",
        output: str = "?label",
        fallback: str | None = None,
        condition: str = "",
    ) -> str:
        """One row per `variable` bound by `values`, with its best release label in `output`.

        `condition` filters candidate rows (it may use `{variable}Name`, the candidate
        label). Unlabelled resources fall back to `fallback`, by default their string form.
        """
        name, candidate, key = variable + "Name", variable + "Candidate", variable + "Key"
        lookup = scope.pattern(f"{variable} {self.path} {name}", variable + "LabelGraph")
        return (
            f"{{ SELECT {variable} (MIN({candidate}) AS {key}) WHERE {{ {values} "
            f"OPTIONAL {{ {lookup} }} BIND({self.key(name)} AS {candidate}) {condition} }} "
            f"GROUP BY {variable} }} "
            f"BIND(COALESCE({self.text(key)}, {fallback or f'STR({variable})'}) AS {output})"
        )
