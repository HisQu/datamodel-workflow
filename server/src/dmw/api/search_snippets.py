"""A search snippet as the API serves it, for the corpus search and the library search alike
(#218): its text and its matches' spans. Outside both route packages, so neither imports the
other's routes."""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.content.public.corpus import SearchSnippet


class SearchSnippetBody(BaseModel):
    """An excerpt, and where the query matches in it, as character spans: the text's own
    brackets stay text."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    text: str
    matches: list[tuple[int, int]] = Field(
        description="`[start, end)` offsets into `text` in Unicode code points, in order, "
        "never overlapping."
    )

    @classmethod
    def of(cls, snippet: SearchSnippet) -> Self:
        return cls(text=snippet.text, matches=[*snippet.matches])
