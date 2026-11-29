"""How people cite one segment of a document (D-6; Johannes, 26 Nov 13:28 and 13:40).

A corpus declares its citation forms in its configuration
(`SegmentationConfiguration.citation_forms`), so no code knows one edition's numbering. A
form is a template `{document}<separator>{segment}`: the document as any written key (in
full or in one of the corpus's key forms, `document_keys.py`), a separator, and the
number of one of the document's parts. `first` is the number of the document's first
part: an edition that numbers its head 0 and its subentries from 1 says `0`. Which part a
number names is the segmentation's to say (`SegmentationConfiguration.cited_segments`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated, Final, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

if TYPE_CHECKING:
    from dmw.kernel.refs import SegmentPath

MAXIMUM_CITATION_FORMS: Final = 10
_TEMPLATE: Final = re.compile(r"\{document\}(?P<separator>[^\d\s{}]+)\{segment\}")
_NUMBER: Final = re.compile(r"\d{1,9}")


class CitationForm(BaseModel):
    """One way people cite a segment: a written document key, a separator, a number."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    short: Annotated[str, StringConstraints(min_length=1, max_length=40)] = Field(
        description="`{document}`, a separator of characters that are no digit, space or "
        "brace, then `{segment}`, such as `{document}/{segment}` for `3/58/1`."
    )
    first: int = Field(
        ge=0,
        le=9,
        description="The number of the document's first part: `0` if the leading part, such "
        "as the head, is 0 and the repeated parts count from 1.",
    )

    @model_validator(mode="after")
    def _template_reads_one_way(self) -> Self:
        if _TEMPLATE.fullmatch(self.short) is None:
            message = (
                "a citation form is {document}, a separator that is no digit, space or brace, "
                "then {segment}, such as {document}/{segment}"
            )
            raise ValueError(message)
        return self

    def split(self, written: str) -> tuple[str, int] | None:
        """The written document and the part's number, or `None` if `written` is not in this
        form. The separator's last occurrence parts them; whitespace may stand around it."""
        template = _TEMPLATE.fullmatch(self.short)
        if template is None:  # never: the validator refuses such a form
            return None
        document, found, number = written.strip().rpartition(template["separator"])
        if not found or not document.strip() or _NUMBER.fullmatch(number.strip()) is None:
            return None
        return document.strip(), int(number.strip())


@dataclass(frozen=True, slots=True)
class SegmentCitation:
    """A citation read: the document as written, and the segment it names in it."""

    document: str
    segment_path: SegmentPath
